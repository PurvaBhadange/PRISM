"""
PRISM GraphSAGE Training and Evaluation Pipeline.
Implements leak-isolated model fitting on train_snapshot,
validation-based model selection and optimal threshold tuning,
and quarantined final evaluation on test_snapshot.
"""

from __future__ import annotations

import copy
import json
import logging
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import average_precision_score

from ml.evaluation.metrics import ModelMetrics, compute_classification_metrics
from ml.evaluation.threshold import find_optimal_fbeta_threshold
from ml.models.gnn.dataset import GraphSnapshot
from ml.models.gnn.models import DirectionalGraphSAGE

logger = logging.getLogger(__name__)


class GraphSAGETrainer:
    """
    Trainer for Direction-Preserving Inductive GraphSAGE.
    """

    def __init__(
        self,
        model: DirectionalGraphSAGE,
        lr: float = 0.001,
        weight_decay: float = 1e-4,
        pos_weight: Optional[float] = None,
        device: str = "cpu",
    ):
        self.device = torch.device(device)
        self.model = model.to(self.device)
        self.lr = lr
        self.weight_decay = weight_decay

        if pos_weight is not None:
            self.pos_weight_tensor = torch.tensor([pos_weight], dtype=torch.float32, device=self.device)
            self.criterion = nn.BCEWithLogitsLoss(pos_weight=self.pos_weight_tensor)
        else:
            self.pos_weight_tensor = None
            self.criterion = nn.BCEWithLogitsLoss()

        self.optimizer = torch.optim.AdamW(
            self.model.parameters(),
            lr=self.lr,
            weight_decay=self.weight_decay,
        )

        self.best_model_state: Optional[Dict] = None
        self.best_val_auprc: float = -1.0
        self.best_epoch: int = -1
        self.best_val_threshold: float = 0.5
        self.training_history: list[Dict] = []

    def fit(
        self,
        train_snapshot: GraphSnapshot,
        val_snapshot: GraphSnapshot,
        epochs: int = 25,
        patience: int = 8,
        eval_every: int = 1,
    ) -> Dict:
        """
        Train the model using train_snapshot with periodic evaluation on val_snapshot.
        Tracks best validation AUPRC and optimizes the decision threshold on validation set.
        """
        train_snap = train_snapshot.to(self.device)
        val_snap = val_snapshot.to(self.device)

        y_train = train_snap.y.to(self.device)
        y_val_np = val_snap.y.cpu().numpy().astype(int)

        logger.info(
            f"Starting GraphSAGE training for {epochs} epochs (Train edges: {train_snap.num_edges}, "
            f"Val edges: {val_snap.num_edges}, pos_weight={self.pos_weight_tensor.item() if self.pos_weight_tensor is not None else 1.0:.2f})"
        )

        epochs_no_improve = 0

        for epoch in range(1, epochs + 1):
            # 1. Training step
            self.model.train()
            self.optimizer.zero_grad()

            logits = self.model(train_snap)
            loss = self.criterion(logits, y_train)
            loss.backward()

            # Gradient clipping to stabilize deep message passing
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=2.0)
            self.optimizer.step()

            train_loss = float(loss.item())

            # 2. Validation evaluation step
            if epoch % eval_every == 0:
                self.model.eval()
                with torch.no_grad():
                    val_logits = self.model(val_snap)
                    val_loss = float(self.criterion(val_logits, val_snap.y).item())
                    val_probs = torch.sigmoid(val_logits).cpu().numpy()

                try:
                    val_auprc = float(average_precision_score(y_val_np, val_probs))
                except Exception:
                    val_auprc = 0.0

                opt_thresh, opt_f2 = find_optimal_fbeta_threshold(y_val_np, val_probs, beta=2.0)

                record = {
                    "epoch": epoch,
                    "train_loss": round(train_loss, 4),
                    "val_loss": round(val_loss, 4),
                    "val_auprc": round(val_auprc, 4),
                    "val_optimal_threshold": round(opt_thresh, 4),
                    "val_best_f2": round(opt_f2, 4),
                }
                self.training_history.append(record)

                logger.info(
                    f"Epoch {epoch:02d}/{epochs:02d} | Train Loss: {train_loss:.4f} | "
                    f"Val Loss: {val_loss:.4f} | Val AUPRC: {val_auprc:.4f} | Val F2: {opt_f2:.4f} (Thresh: {opt_thresh:.4f})"
                )

                if val_auprc > self.best_val_auprc:
                    self.best_val_auprc = val_auprc
                    self.best_epoch = epoch
                    self.best_val_threshold = opt_thresh
                    self.best_model_state = copy.deepcopy(self.model.state_dict())
                    epochs_no_improve = 0
                else:
                    epochs_no_improve += 1
                    if epochs_no_improve >= patience:
                        logger.info(f"Early stopping triggered at epoch {epoch} (best epoch: {self.best_epoch} with Val AUPRC: {self.best_val_auprc:.4f})")
                        break

        # Load best weights
        if self.best_model_state is not None:
            self.model.load_state_dict(self.best_model_state)
            logger.info(f"Loaded best checkpoint from epoch {self.best_epoch} with Val AUPRC {self.best_val_auprc:.4f}")

        return {
            "best_epoch": self.best_epoch,
            "best_val_auprc": self.best_val_auprc,
            "best_val_threshold": self.best_val_threshold,
            "history": self.training_history,
        }

    def evaluate(
        self,
        snapshot: GraphSnapshot,
        threshold: Optional[float] = None,
        split_name: str = "eval",
    ) -> Tuple[ModelMetrics, np.ndarray]:
        """
        Evaluate model on a GraphSnapshot.
        If threshold is None, uses self.best_val_threshold.
        """
        thresh = threshold if threshold is not None else self.best_val_threshold
        snap = snapshot.to(self.device)

        self.model.eval()
        with torch.no_grad():
            logits = self.model(snap)
            probs = torch.sigmoid(logits).cpu().numpy()

        y_true = snap.y.cpu().numpy().astype(int)

        metrics = compute_classification_metrics(
            y_true=y_true,
            y_prob=probs,
            threshold=thresh,
            model_name=f"GraphSAGE_{split_name}",
        )
        return metrics, probs

    def save_checkpoint(
        self,
        model_path: Path | str,
        metrics_path: Optional[Path | str] = None,
        val_metrics: Optional[ModelMetrics] = None,
        test_metrics: Optional[ModelMetrics] = None,
        extra_metadata: Optional[Dict] = None,
    ) -> None:
        """
        Save the trained GraphSAGE checkpoint and its metrics dictionary.
        """
        m_path = Path(model_path)
        m_path.parent.mkdir(parents=True, exist_ok=True)

        payload = {
            "model_state_dict": self.model.state_dict(),
            "node_in_dim": self.model.node_in_dim,
            "edge_in_dim": self.model.edge_in_dim,
            "hidden_dim": self.model.hidden_dim,
            "num_layers": self.model.num_layers,
            "dropout": self.model.dropout_rate,
            "best_epoch": self.best_epoch,
            "best_val_threshold": self.best_val_threshold,
            "best_val_auprc": self.best_val_auprc,
        }
        torch.save(payload, m_path)
        logger.info(f"Saved GraphSAGE model state to {m_path}")

        if metrics_path is not None:
            met_path = Path(metrics_path)
            met_path.parent.mkdir(parents=True, exist_ok=True)
            out_data = {
                "model_name": "DirectionalGraphSAGE",
                "best_epoch": self.best_epoch,
                "best_val_threshold": self.best_val_threshold,
                "best_val_auprc": self.best_val_auprc,
                "val_metrics": val_metrics.to_dict() if val_metrics else None,
                "test_metrics": test_metrics.to_dict() if test_metrics else None,
                "metadata": extra_metadata or {},
            }
            with open(met_path, "w", encoding="utf-8") as f:
                json.dump(out_data, f, indent=2)
            logger.info(f"Saved GraphSAGE metrics to {met_path}")

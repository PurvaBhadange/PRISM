"""
PRISM GNN Feature Scaler Subsystem.
Fits standardization parameters strictly on training partition features,
preserving binary indicators unchanged, and applies identical transformations
to validation and test GraphSnapshots without future leakage.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import torch
from torch_geometric.data import Data

from ml.models.gnn.dataset import GraphSnapshot

logger = logging.getLogger(__name__)

# Exact indices for 14-dimensional node features
NODE_BINARY_INDICES: List[int] = [0, 1, 2, 3, 4]  # is_ind, is_biz, is_shl, is_unk, has_br
NODE_CONTINUOUS_INDICES: List[int] = [5, 6, 7, 8, 9, 10, 11, 12, 13]  # log branch freq, 4 hist priors, 4 win metrics

# Exact indices for 30-dimensional baseline edge features
EDGE_BINARY_INDICES: List[int] = [17, 18, 19, 20, 21, 22, 23, 24]
# ["sender_is_individual", "sender_is_business", "sender_is_shell",
#  "receiver_is_individual", "receiver_is_business", "receiver_is_shell",
#  "same_branch", "in_scc_3plus"]

EDGE_CONTINUOUS_INDICES: List[int] = [
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 25, 26, 27, 28, 29
]


class GraphFeatureScaler:
    """
    Leak-free feature scaler for GNN graph snapshots.
    Fits mean and standard deviation strictly on the training partition
    for continuous features while leaving binary indicators untouched.
    """

    def __init__(self):
        self.is_fitted: bool = False
        self.node_means: Optional[np.ndarray] = None
        self.node_stds: Optional[np.ndarray] = None
        self.edge_means: Optional[np.ndarray] = None
        self.edge_stds: Optional[np.ndarray] = None
        self.zero_variance_node_cols: List[int] = []
        self.zero_variance_edge_cols: List[int] = []

    def fit(self, train_x: torch.Tensor, train_edge_attr: torch.Tensor) -> GraphFeatureScaler:
        """
        Fit scaling parameters exclusively on training tensors.
        
        Args:
            train_x: Training node feature tensor [V_train, 14]
            train_edge_attr: Training edge attribute tensor [E_train, 30]
        """
        x_np = train_x.detach().cpu().numpy()
        e_np = train_edge_attr.detach().cpu().numpy()

        # 1. Node continuous feature scaling parameters
        node_cont = x_np[:, NODE_CONTINUOUS_INDICES]
        self.node_means = np.mean(node_cont, axis=0)
        self.node_stds = np.std(node_cont, axis=0)

        # Zero-variance handling
        self.zero_variance_node_cols = []
        for i, std in enumerate(self.node_stds):
            if std < 1e-7:
                self.zero_variance_node_cols.append(NODE_CONTINUOUS_INDICES[i])
                self.node_stds[i] = 1.0  # safe division

        # 2. Edge continuous feature scaling parameters
        edge_cont = e_np[:, EDGE_CONTINUOUS_INDICES]
        self.edge_means = np.mean(edge_cont, axis=0)
        self.edge_stds = np.std(edge_cont, axis=0)

        # Zero-variance handling
        self.zero_variance_edge_cols = []
        for i, std in enumerate(self.edge_stds):
            if std < 1e-7:
                self.zero_variance_edge_cols.append(EDGE_CONTINUOUS_INDICES[i])
                self.edge_stds[i] = 1.0  # safe division

        self.is_fitted = True
        logger.info(
            f"Fitted GraphFeatureScaler on {len(x_np):,} train nodes and {len(e_np):,} train edges. "
            f"Zero-variance node cols: {self.zero_variance_node_cols}, edge cols: {self.zero_variance_edge_cols}"
        )
        return self

    def transform_snapshot(self, snapshot: GraphSnapshot) -> GraphSnapshot:
        """
        Apply the fitted training transformations to a GraphSnapshot.
        Returns a new GraphSnapshot with normalized continuous features,
        leaving binary indicators, indices, labels, and metadata intact.
        """
        if not self.is_fitted:
            raise RuntimeError("GraphFeatureScaler must be fitted before transforming snapshots.")

        # Transform node features
        x_np = snapshot.x.detach().cpu().numpy().copy()
        node_cont = x_np[:, NODE_CONTINUOUS_INDICES]
        x_np[:, NODE_CONTINUOUS_INDICES] = (node_cont - self.node_means) / self.node_stds

        # Transform edge features
        e_np = snapshot.edge_attr.detach().cpu().numpy().copy()
        edge_cont = e_np[:, EDGE_CONTINUOUS_INDICES]
        e_np[:, EDGE_CONTINUOUS_INDICES] = (edge_cont - self.edge_means) / self.edge_stds

        x_scaled = torch.tensor(x_np, dtype=torch.float32)
        edge_attr_scaled = torch.tensor(e_np, dtype=torch.float32)

        return GraphSnapshot(
            x=x_scaled,
            edge_index=snapshot.edge_index.clone(),
            edge_index_rev=snapshot.edge_index_rev.clone(),
            edge_attr=edge_attr_scaled,
            edge_pairs=snapshot.edge_pairs.clone(),
            y=snapshot.y.clone(),
            edge_keys=list(snapshot.edge_keys),
            node_ids=list(snapshot.node_ids),
            split_name=f"{snapshot.split_name}_scaled",
        )

    def save(self, file_path: Path | str) -> None:
        """Serialize scaler parameters to JSON."""
        if not self.is_fitted:
            raise RuntimeError("Cannot save an unfitted GraphFeatureScaler.")
        p = Path(file_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "node_continuous_indices": NODE_CONTINUOUS_INDICES,
            "node_binary_indices": NODE_BINARY_INDICES,
            "edge_continuous_indices": EDGE_CONTINUOUS_INDICES,
            "edge_binary_indices": EDGE_BINARY_INDICES,
            "node_means": self.node_means.tolist(),
            "node_stds": self.node_stds.tolist(),
            "edge_means": self.edge_means.tolist(),
            "edge_stds": self.edge_stds.tolist(),
            "zero_variance_node_cols": self.zero_variance_node_cols,
            "zero_variance_edge_cols": self.zero_variance_edge_cols,
        }
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        logger.info(f"Saved GraphFeatureScaler configuration to {p}")

    @classmethod
    def load(cls, file_path: Path | str) -> GraphFeatureScaler:
        """Load scaler parameters from JSON."""
        p = Path(file_path)
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
        scaler = cls()
        scaler.node_means = np.array(data["node_means"], dtype=np.float32)
        scaler.node_stds = np.array(data["node_stds"], dtype=np.float32)
        scaler.edge_means = np.array(data["edge_means"], dtype=np.float32)
        scaler.edge_stds = np.array(data["edge_stds"], dtype=np.float32)
        scaler.zero_variance_node_cols = data.get("zero_variance_node_cols", [])
        scaler.zero_variance_edge_cols = data.get("zero_variance_edge_cols", [])
        scaler.is_fitted = True
        return scaler

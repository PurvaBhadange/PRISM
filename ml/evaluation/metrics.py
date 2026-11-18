"""
PRISM Model Evaluation Metrics
Computes Precision, Recall, F1, F2, AUPRC, ROC-AUC, and Confusion Matrix.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, List, Tuple
import numpy as np
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


@dataclass
class ModelMetrics:
    model_name: str
    threshold: float
    precision: float
    recall: float
    f1: float
    f2: float
    auprc: float
    roc_auc: float
    true_positives: int
    false_positives: int
    true_negatives: int
    false_negatives: int
    total_samples: int
    fraud_prevalence: float

    def to_dict(self) -> Dict:
        return asdict(self)


def calculate_fbeta(precision: float, recall: float, beta: float = 2.0) -> float:
    """Calculate F-beta score from precision and recall."""
    if precision + recall == 0.0:
        return 0.0
    b2 = beta * beta
    denom = b2 * precision + recall
    if denom == 0.0:
        return 0.0
    return float((1 + b2) * (precision * recall) / denom)


def compute_classification_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float = 0.5,
    model_name: str = "model",
) -> ModelMetrics:
    """
    Compute comprehensive binary classification evaluation metrics.
    """
    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob).astype(float)
    y_pred = (y_prob >= threshold).astype(int)

    # Confusion matrix
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()

    # Metrics
    prec = float(precision_score(y_true, y_pred, zero_division=0))
    rec = float(recall_score(y_true, y_pred, zero_division=0))
    f1 = float(f1_score(y_true, y_pred, zero_division=0))
    f2 = calculate_fbeta(prec, rec, beta=2.0)

    # Ranking metrics (independent of threshold)
    try:
        auprc = float(average_precision_score(y_true, y_prob))
    except Exception:
        auprc = 0.0

    try:
        roc_auc = float(roc_auc_score(y_true, y_prob))
    except Exception:
        roc_auc = 0.5

    n = len(y_true)
    prev = float(y_true.sum() / n) if n > 0 else 0.0

    return ModelMetrics(
        model_name=model_name,
        threshold=round(float(threshold), 4),
        precision=round(prec, 4),
        recall=round(rec, 4),
        f1=round(f1, 4),
        f2=round(f2, 4),
        auprc=round(auprc, 4),
        roc_auc=round(roc_auc, 4),
        true_positives=int(tp),
        false_positives=int(fp),
        true_negatives=int(tn),
        false_negatives=int(fn),
        total_samples=n,
        fraud_prevalence=round(prev, 4),
    )

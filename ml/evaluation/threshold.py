"""
PRISM Threshold Optimization Subsystem
Finds the decision threshold on the Precision-Recall curve that maximizes F2 score.
"""

from __future__ import annotations

from typing import Tuple
import numpy as np
from sklearn.metrics import precision_recall_curve


def find_optimal_fbeta_threshold(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    beta: float = 2.0,
    default_threshold: float = 0.5,
) -> Tuple[float, float]:
    """
    Scan the Precision-Recall curve to find the decision threshold that maximizes F-beta.
    For financial crime surveillance, beta=2.0 prioritizes recall over precision.

    Returns: (optimal_threshold, best_fbeta_score)
    """
    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob).astype(float)

    if y_true.sum() == 0 or len(np.unique(y_true)) < 2:
        return default_threshold, 0.0

    precisions, recalls, thresholds = precision_recall_curve(y_true, y_prob)
    if len(thresholds) == 0:
        return default_threshold, 0.0

    p = precisions[:-1]
    r = recalls[:-1]
    b2 = beta * beta
    denom = b2 * p + r

    # Safe divide
    fbeta = np.divide(
        (1 + b2) * p * r,
        denom,
        out=np.zeros_like(denom, dtype=float),
        where=denom > 0,
    )

    best_idx = int(np.argmax(fbeta))
    return float(thresholds[best_idx]), float(fbeta[best_idx])

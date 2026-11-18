"""
PRISM XGBoost Classifier Subsystem
Implements unweighted and cost-sensitive XGBoost edge classifiers.
Supports model bundle serialization with SHAP background samples.
"""

from __future__ import annotations

import json
import os
import pickle
from typing import Any, Dict, Optional, Tuple
import numpy as np
from xgboost import XGBClassifier


def train_xgboost(
    X_train: np.ndarray,
    y_train: np.ndarray,
    use_scale_pos_weight: bool = False,
    n_estimators: int = 200,
    max_depth: int = 4,
    learning_rate: float = 0.1,
    random_state: int = 42,
    n_jobs: int = -1,
) -> Tuple[XGBClassifier, float]:
    """
    Train an XGBoost edge classifier.
    If use_scale_pos_weight is True, calculates scale_pos_weight strictly from y_train:
      scale_pos_weight = N_train_neg / N_train_pos

    Returns: (trained_model, applied_scale_pos_weight)
    """
    pos_count = max(int(np.sum(y_train == 1)), 1)
    neg_count = max(int(np.sum(y_train == 0)), 1)

    if use_scale_pos_weight:
        spw = float(neg_count / pos_count)
    else:
        spw = 1.0

    model = XGBClassifier(
        n_estimators=n_estimators,
        max_depth=max_depth,
        learning_rate=learning_rate,
        scale_pos_weight=spw,
        eval_metric="logloss",
        random_state=random_state,
        n_jobs=n_jobs,
        tree_method="hist",
    )
    model.fit(X_train, y_train)
    return model, spw


def save_model_bundle(
    model: Any,
    metrics: Dict,
    output_dir: str,
    feature_names: list,
    background_sample: Optional[np.ndarray] = None,
    bundle_name: str = "xgboost_model",
) -> str:
    """
    Persist model, metrics, feature names, and a SHAP background sample.
    """
    os.makedirs(output_dir, exist_ok=True)
    bundle_path = os.path.join(output_dir, f"{bundle_name}.pkl")
    metrics_path = os.path.join(output_dir, f"{bundle_name}_metrics.json")

    bundle = {
        "model": model,
        "feature_names": feature_names,
        "background_sample": background_sample,
        "metrics": metrics,
    }

    with open(bundle_path, "wb") as f:
        pickle.dump(bundle, f)

    with open(metrics_path, "w") as f:
        json.dump(metrics, f, indent=2)

    return bundle_path


def load_model_bundle(bundle_path: str) -> Dict[str, Any]:
    """Load a persisted model bundle."""
    with open(bundle_path, "rb") as f:
        return pickle.load(f)

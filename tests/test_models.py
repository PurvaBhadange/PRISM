"""
PRISM Models Unit Tests
Verifies evaluation metrics, F2 score calculation, threshold optimization, and bundle serialization.
"""

import pytest
import numpy as np
import tempfile
import os
from ml.evaluation.metrics import calculate_fbeta, compute_classification_metrics
from ml.evaluation.threshold import find_optimal_fbeta_threshold
from ml.models.xgboost_model import train_xgboost, save_model_bundle, load_model_bundle


def test_metrics_and_f2():
    # Synthetic ground truth and predictions
    y_true = np.array([1, 1, 1, 0, 0, 0, 0, 0, 0, 0])
    y_prob = np.array([0.9, 0.8, 0.3, 0.1, 0.2, 0.7, 0.05, 0.01, 0.15, 0.2])

    # F2 with beta=2.0 weights recall higher than precision
    f2 = calculate_fbeta(precision=0.8, recall=0.5, beta=2.0)
    assert 0.0 <= f2 <= 1.0

    metrics = compute_classification_metrics(y_true, y_prob, threshold=0.5, model_name="test_model")
    assert metrics.auprc >= 0.0
    assert metrics.roc_auc >= 0.0
    assert metrics.f2 >= 0.0
    assert metrics.true_positives == 2
    assert metrics.false_negatives == 1


def test_optimal_threshold_search():
    y_true = np.array([1, 1, 1, 1, 0, 0, 0, 0, 0, 0])
    y_prob = np.array([0.95, 0.85, 0.75, 0.65, 0.45, 0.35, 0.25, 0.15, 0.05, 0.01])

    best_thresh, best_f2 = find_optimal_fbeta_threshold(y_true, y_prob, beta=2.0)
    assert 0.0 < best_thresh < 1.0
    assert best_f2 >= 0.90


def test_xgboost_bundle_serialization():
    X_train = np.array([
        [1.0, 2.0], [1.5, 1.8], [5.0, 8.0], [6.0, 9.0],
        [1.1, 2.1], [1.2, 1.9], [5.5, 8.5], [6.2, 9.2],
    ])
    y_train = np.array([0, 0, 1, 1, 0, 0, 1, 1])

    model, spw = train_xgboost(
        X_train, y_train,
        n_estimators=10,
        max_depth=2,
        use_scale_pos_weight=True,
    )
    assert model is not None
    assert spw > 0.0

    with tempfile.TemporaryDirectory() as tmpdir:
        bundle_path = save_model_bundle(
            model=model,
            metrics={"test_metric": 0.95},
            output_dir=tmpdir,
            feature_names=["f1", "f2"],
            bundle_name="test_xgb_bundle",
        )
        assert os.path.exists(bundle_path)

        loaded = load_model_bundle(bundle_path)
        assert "model" in loaded
        assert loaded["feature_names"] == ["f1", "f2"]
        preds = loaded["model"].predict_proba(X_train)[:, 1]
        assert len(preds) == len(y_train)

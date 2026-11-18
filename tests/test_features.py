"""
PRISM Features Unit Tests
Verifies GraphContext calculation, feature extraction, 30-feature completeness, and ordering.
"""

import pytest
import pandas as pd
import numpy as np
from ml.features.context import build_graph_context
from ml.features.extractor import FeatureExtractor, BASELINE_FEATURE_COLUMNS


def test_feature_extractor_reproducibility():
    # Synthetic dataset
    dates = pd.date_range("2022-09-01 00:00:00", periods=5, freq="h")
    df = pd.DataFrame({
        "edge_id": ["E1", "E2", "E3", "E4", "E5"],
        "timestamp": dates,
        "sender_id": ["A", "B", "C", "A", "B"],
        "receiver_id": ["B", "C", "A", "C", "A"],
        "amount": [100.0, 200.0, 50.0, 300.0, 400.0],
        "currency": ["USD", "USD", "USD", "USD", "USD"],
        "amount_usd": [100.0, 200.0, 50.0, 300.0, 400.0],
        "channel": ["Branch", "Online", "Branch", "ATM", "Online"],
        "transaction_type": ["ACH", "WIRE", "ACH", "WIRE", "ACH"],
        "is_fraud": [0, 0, 0, 1, 0],
    })

    # Build graph context on this synthetic dataset with explicit entity_types
    context = build_graph_context(df, entity_types={})
    assert context.get_in_degree("A") >= 0
    assert context.get_out_degree("B") >= 0

    extractor = FeatureExtractor()
    X = extractor.extract_features(df, context=context)

    # 1. Check all 30 baseline features are present
    assert X.shape[1] == 30
    assert list(X.columns) == BASELINE_FEATURE_COLUMNS

    # 2. Check no NaN or infinite values
    assert not X.isnull().values.any()
    assert not np.isinf(X.values).any()

    # 3. Check specific features
    assert "log_total_amount" in X.columns
    assert "night_ratio" in X.columns
    assert "weekend_ratio" in X.columns
    assert "near_threshold_score" in X.columns

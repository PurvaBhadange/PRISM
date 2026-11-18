"""
PRISM Preprocessing Unit Tests
Verifies currency conversion, zero-variance column drops, leakage quarantine, and chronological splitting.
"""

import pytest
import logging
import pandas as pd
import numpy as np
from ml.preprocessing.currency import convert_to_usd, FX_USD
from ml.preprocessing.cleaner import clean_and_sort_transactions, get_feature_candidate_columns
from ml.preprocessing.splitter import chronological_split


def test_currency_conversion(caplog):
    # 1. Mapped currencies
    df = pd.DataFrame({
        "amount": [100.0, 100.0, 1.0],
        "currency": ["USD", "EUR", "BTC"],
    })
    converted = convert_to_usd(df, amount_col="amount", currency_col="currency")
    assert "amount_usd" in converted.columns
    assert np.isclose(converted.loc[0, "amount_usd"], 100.0)
    assert np.isclose(converted.loc[1, "amount_usd"], 100.0 * FX_USD["EUR"])
    assert np.isclose(converted.loc[2, "amount_usd"], 1.0 * FX_USD["BTC"])

    # 2. Unmapped currency fallback and warning log
    df_unmapped = pd.DataFrame({
        "amount": [50.0],
        "currency": ["XYZ_UNKNOWN"],
    })
    with caplog.at_level(logging.WARNING):
        conv_unmapped = convert_to_usd(df_unmapped, amount_col="amount", currency_col="currency")
    assert conv_unmapped.loc[0, "amount_usd"] == 50.0
    assert "Unsupported currencies detected" in caplog.text


def test_cleaner_and_leakage_quarantine():
    # Sample synthetic dataframe with target leakage and zero-variance columns
    df = pd.DataFrame({
        "edge_id": ["E1", "E2", "E3"],
        "timestamp": ["2022-09-02 10:00:00", "2022-09-01 08:00:00", "2022-09-03 12:00:00"],
        "sender_id": ["A", "B", "C"],
        "receiver_id": ["B", "C", "D"],
        "amount": [100.0, 200.0, 300.0],
        "currency": ["USD", "USD", "EUR"],
        "purpose_code": ["000", "000", "000"],          # Zero variance
        "sender_product": ["CHECKING", "CHECKING", "CHECKING"],  # Zero variance
        "receiver_product": ["CHECKING", "CHECKING", "CHECKING"], # Zero variance
        "fraud_pattern": ["cycle", "", ""],            # Strict target leakage!
        "fraud_case_id": ["CASE_1", "", ""],           # Strict target leakage!
        "is_fraud": [1, 0, 0],
    })

    cleaned = clean_and_sort_transactions(df)

    # Verify chronological sorting
    assert list(cleaned["edge_id"]) == ["E2", "E1", "E3"]
    assert "amount_usd" in cleaned.columns

    # Verify feature candidate extraction excludes zero-variance and leakage columns
    candidates = get_feature_candidate_columns(cleaned)
    assert "fraud_pattern" not in candidates
    assert "fraud_case_id" not in candidates
    assert "is_fraud" not in candidates
    assert "purpose_code" not in candidates
    assert "sender_product" not in candidates
    assert "receiver_product" not in candidates


def test_chronological_split():
    # 10 rows with ascending dates
    dates = pd.date_range("2022-09-01", periods=10, freq="D")
    df = pd.DataFrame({
        "edge_id": [f"E{i}" for i in range(10)],
        "timestamp": dates,
        "is_fraud": [0, 0, 1, 0, 0, 1, 0, 0, 1, 0],
    })

    train_df, val_df, test_df, summaries = chronological_split(df, train_frac=0.6, val_frac=0.2)
    assert len(train_df) == 6
    assert len(val_df) == 2
    assert len(test_df) == 2

    # Verify strictly monotonic partition boundaries
    assert train_df["timestamp"].max() <= val_df["timestamp"].min()
    assert val_df["timestamp"].max() <= test_df["timestamp"].min()

    # Verify metadata tracking
    assert summaries["train"].total_records == 6
    assert summaries["val"].total_records == 2
    assert summaries["test"].total_records == 2
    assert summaries["train"].fraud_count == 2

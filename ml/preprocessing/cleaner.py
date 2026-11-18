"""
PRISM Data Cleaning and Preprocessing Subsystem
Handles missing values, chronological sorting, zero-variance column exclusion,
and strict quarantine of target leakage columns.
"""

from __future__ import annotations

import logging
from typing import List, Tuple
import pandas as pd

from .currency import convert_to_usd

logger = logging.getLogger(__name__)

# Verified Target Leakage Columns (100% correlated with is_fraud)
LEAKAGE_COLUMNS: List[str] = ["fraud_pattern", "fraud_case_id"]

# Verified Zero-Variance / Non-Predictive Columns in the 100k Benchmark
ZERO_VARIANCE_COLUMNS: List[str] = [
    "purpose_code",      # 100% "Business Payment"
    "sender_product",    # 100% "CurrentAccount"
    "receiver_product",  # 100% "CurrentAccount"
]

# Identity Redundant Columns (Exact duplicates of ID columns)
IDENTITY_REDUNDANT_COLUMNS: List[str] = [
    "sender_name",       # Exact copy of sender_id
    "receiver_name",     # Exact copy of receiver_id
]


def clean_and_sort_transactions(
    df: pd.DataFrame,
    timestamp_col: str = "timestamp",
    sort_chronological: bool = True,
    apply_fx: bool = True,
) -> pd.DataFrame:
    """
    Clean, validate, convert currency to USD, and sort transactions chronologically.

    1. Preserves raw columns.
    2. Validates and parses datetime timestamps.
    3. Sorts chronologically ascending by timestamp.
    4. Applies USD currency normalization.
    5. Normalizes target label 'is_fraud' to boolean.
    """
    if df.empty:
        return df.copy()

    df_clean = df.copy()

    # 1. Timestamp validation & parsing
    if timestamp_col in df_clean.columns:
        parsed_ts = pd.to_datetime(df_clean[timestamp_col], errors="coerce")
        null_ts_count = parsed_ts.isnull().sum()
        if null_ts_count > 0:
            logger.warning(
                f"Found {null_ts_count} unparseable timestamps. Imputing with earliest valid timestamp."
            )
            min_valid = parsed_ts.min() or pd.Timestamp("2022-09-01 00:00:00")
            parsed_ts = parsed_ts.fillna(min_valid)

        df_clean["parsed_timestamp"] = parsed_ts

        # 2. Chronological sorting
        if sort_chronological:
            df_clean = df_clean.sort_values("parsed_timestamp", ascending=True).reset_index(drop=True)
            df_clean[timestamp_col] = df_clean["parsed_timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")

        df_clean = df_clean.drop(columns=["parsed_timestamp"])

    # 3. Currency normalization
    if apply_fx:
        df_clean = convert_to_usd(df_clean)

    # 4. Target label normalization
    if "is_fraud" in df_clean.columns:
        df_clean["is_fraud"] = df_clean["is_fraud"].fillna(False).astype(bool)

    # 5. Missing value cleanup for optional string fields
    if "fraud_case_id" in df_clean.columns:
        df_clean["fraud_case_id"] = df_clean["fraud_case_id"].fillna("")

    return df_clean


def get_feature_candidate_columns(df: pd.DataFrame) -> List[str]:
    """
    Return all columns safe for feature extraction, explicitly excluding
    target leakage, zero-variance, and identity-redundant columns.
    """
    excluded = set(LEAKAGE_COLUMNS + ZERO_VARIANCE_COLUMNS + IDENTITY_REDUNDANT_COLUMNS + ["is_fraud"])
    return [c for c in df.columns if c not in excluded]

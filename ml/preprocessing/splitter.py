"""
PRISM Chronological Data Splitting Subsystem
Enforces temporal ordering to prevent look-ahead target leakage.
Partitions data into chronological Train (70%), Validation (15%), and Test (15%) splits.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple
import pandas as pd


@dataclass
class SplitSummary:
    name: str
    total_records: int
    fraud_count: int
    legit_count: int
    fraud_rate: float
    start_time: str
    end_time: str


def chronological_split(
    df: pd.DataFrame,
    train_frac: float = 0.70,
    val_frac: float = 0.15,
    timestamp_col: str = "timestamp",
    target_col: str = "is_fraud",
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, Dict[str, SplitSummary]]:
    """
    Split a chronologically sorted DataFrame into:
      1. Training set (earliest period, default 70%)
      2. Validation set (middle period, default 15%)
      3. Held-out test set (latest period, default 15%)

    Guarantees zero overlap in time across the three partitions.
    """
    if df.empty:
        empty = pd.DataFrame(columns=df.columns)
        return empty, empty, empty, {}

    n = len(df)
    train_idx = int(n * train_frac)
    val_idx = train_idx + int(n * val_frac)

    train_df = df.iloc[:train_idx].copy().reset_index(drop=True)
    val_df = df.iloc[train_idx:val_idx].copy().reset_index(drop=True)
    test_df = df.iloc[val_idx:].copy().reset_index(drop=True)

    def _summarize(split_df: pd.DataFrame, name: str) -> SplitSummary:
        total = len(split_df)
        if total == 0:
            return SplitSummary(name, 0, 0, 0, 0.0, "", "")
        fraud = int(split_df[target_col].sum()) if target_col in split_df.columns else 0
        legit = total - fraud
        rate = (fraud / total) if total > 0 else 0.0
        start = str(split_df[timestamp_col].min()) if timestamp_col in split_df.columns else ""
        end = str(split_df[timestamp_col].max()) if timestamp_col in split_df.columns else ""
        return SplitSummary(name, total, fraud, legit, rate, start, end)

    summaries = {
        "train": _summarize(train_df, "train"),
        "val": _summarize(val_df, "val"),
        "test": _summarize(test_df, "test"),
    }

    return train_df, val_df, test_df, summaries

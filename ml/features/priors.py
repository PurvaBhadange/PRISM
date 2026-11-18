"""
PRISM Historical Node Priors Module
Precomputes training-only historical graph statistics and activity-derived entity types.
Completely torch-free and torch_geometric-free to maintain modular separation between
classical feature engineering and deep learning modules.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class HistoricalNodePriors:
    """
    Immutable historical priors derived strictly from the Training partition.
    Used to supply topological and behavioral priors for nodes without look-ahead contamination.
    """
    in_degrees: Dict[str, int]
    out_degrees: Dict[str, int]
    in_strengths: Dict[str, float]
    out_strengths: Dict[str, float]
    node_types: Dict[str, str]
    node_branches: Dict[str, str]
    branch_frequencies: Dict[str, int]


def build_historical_priors(train_df: pd.DataFrame, amount_col: str = "amount_usd") -> HistoricalNodePriors:
    """
    Precompute historical node activity statistics and entity types strictly on training transactions.

    Entity-Type Provenance Resolution:
    IBM AML contains no ground-truth KYC labels. Entity types are activity-derived strictly from
    the training graph interactions (fan-out ratio for shell companies, volume threshold for business,
    individual for baseline). Unseen accounts have no training activity and are assigned 'unknown'.
    """
    amt_col = amount_col if amount_col in train_df.columns else "amount"

    # 1. Grouped sums and unique counterparties strictly on training data
    in_stats = train_df.groupby("receiver_id").agg(
        in_deg=("sender_id", "nunique"),
        in_str=(amt_col, "sum"),
    )
    out_stats = train_df.groupby("sender_id").agg(
        out_deg=("receiver_id", "nunique"),
        out_str=(amt_col, "sum"),
    )

    in_degrees = in_stats["in_deg"].to_dict()
    in_strengths = in_stats["in_str"].to_dict()
    out_degrees = out_stats["out_deg"].to_dict()
    out_strengths = out_stats["out_str"].to_dict()

    # 2. Activity-derived entity classification computed strictly on train_df
    sender_unique_recv = train_df.groupby("sender_id")["receiver_id"].nunique().to_dict()
    recv_unique_send = train_df.groupby("receiver_id")["sender_id"].nunique().to_dict()
    all_accounts = pd.concat([train_df["sender_id"], train_df["receiver_id"]])
    account_activity = all_accounts.value_counts().to_dict()

    act_values = list(account_activity.values())
    activity_75th = float(np.percentile(act_values, 75)) if act_values else 5.0

    node_types: Dict[str, str] = {}
    for acct_id, act in account_activity.items():
        out_fan = int(sender_unique_recv.get(acct_id, 0))
        in_fan = int(recv_unique_send.get(acct_id, 0))
        if out_fan >= 5 and out_fan >= 3 * max(in_fan, 1):
            node_types[acct_id] = "shell_company"
        elif act >= activity_75th and act >= 5:
            node_types[acct_id] = "business"
        else:
            node_types[acct_id] = "individual"

    # 3. Node branches and training branch frequencies
    node_branches: Dict[str, str] = {}
    if "sender_branch" in train_df.columns:
        s_br = train_df.set_index("sender_id")["sender_branch"].dropna().to_dict()
        node_branches.update(s_br)
    if "receiver_branch" in train_df.columns:
        r_br = train_df.set_index("receiver_id")["receiver_branch"].dropna().to_dict()
        node_branches.update(r_br)

    all_branches = list(train_df["sender_branch"].dropna()) + list(train_df["receiver_branch"].dropna())
    branch_freq = pd.Series(all_branches).value_counts().to_dict()

    return HistoricalNodePriors(
        in_degrees=in_degrees,
        out_degrees=out_degrees,
        in_strengths=in_strengths,
        out_strengths=out_strengths,
        node_types=node_types,
        node_branches=node_branches,
        branch_frequencies=branch_freq,
    )

"""
PRISM Feature Extractor
Extracts the 30 baseline edge features organized by analytical categories.
Ensures zero look-ahead target leakage by querying the fitted GraphContext.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from .context import GraphContext

# 30 Baseline Features in Guaranteed Order
BASELINE_FEATURE_COLUMNS: List[str] = [
    # 1. Transaction Amount Features
    "log_total_amount",
    "log_avg_amount",
    "log_max_amount",
    "log_min_amount",
    "amount_cv",
    # 2. Temporal and Velocity Features
    "time_span_hours",
    "night_ratio",
    "weekend_ratio",
    # 3. Account Activity Features
    "txn_count",
    "sender_in_degree",
    "sender_out_degree",
    "sender_log_in_strength",
    "sender_log_out_strength",
    "receiver_in_degree",
    "receiver_out_degree",
    "receiver_log_in_strength",
    "receiver_log_out_strength",
    # 4. Sender and Receiver Relationship Features
    "sender_is_individual",
    "sender_is_business",
    "sender_is_shell",
    "receiver_is_individual",
    "receiver_is_business",
    "receiver_is_shell",
    "same_branch",
    # 5. Graph-Derived Features
    "in_scc_3plus",
    # 6. Transaction Behaviour Features
    "channel_diversity",
    "rail_diversity",
    "high_value_rail_share",
    "upi_share",
    "near_threshold_score",
]


class FeatureExtractor:
    """
    Extracts the 30-feature baseline for counterparty relationship edges (u -> v).
    """

    def __init__(
        self,
        struct_threshold: float = 9500.0,
        struct_cap: float = 11000.0,
    ):
        self.struct_threshold = struct_threshold
        self.struct_cap = struct_cap

    def extract_features(
        self,
        transactions_df: pd.DataFrame,
        context: GraphContext,
        amount_col: str = "amount_usd",
        sender_col: str = "sender_id",
        receiver_col: str = "receiver_id",
        timestamp_col: str = "timestamp",
    ) -> pd.DataFrame:
        """
        Extract the 30 baseline features for each (sender, receiver) edge.
        Returns a DataFrame indexed by '__edge__' ('u->v') with columns matching BASELINE_FEATURE_COLUMNS.
        """
        if transactions_df.empty:
            return pd.DataFrame(columns=BASELINE_FEATURE_COLUMNS)

        amt_col = amount_col if amount_col in transactions_df.columns else "amount"

        # 1. Vectorized temporal metrics
        ts = pd.to_datetime(transactions_df[timestamp_col], errors="coerce")
        temp_df = pd.DataFrame({
            "sender_id": transactions_df[sender_col].to_numpy(),
            "receiver_id": transactions_df[receiver_col].to_numpy(),
            "amount": pd.to_numeric(transactions_df[amt_col], errors="coerce").fillna(0.0).to_numpy(),
            "is_night": ((ts.dt.hour < 6) | (ts.dt.hour >= 22)).to_numpy(dtype=float),
            "is_weekend": (ts.dt.weekday >= 5).to_numpy(dtype=float),
            "ts": ts.to_numpy(),
            "channel": transactions_df["channel"].to_numpy() if "channel" in transactions_df.columns else np.full(len(transactions_df), "Branch"),
            "rail": transactions_df["transaction_type"].to_numpy() if "transaction_type" in transactions_df.columns else np.full(len(transactions_df), "NEFT"),
            "sender_branch": transactions_df["sender_branch"].to_numpy() if "sender_branch" in transactions_df.columns else np.full(len(transactions_df), ""),
            "receiver_branch": transactions_df["receiver_branch"].to_numpy() if "receiver_branch" in transactions_df.columns else np.full(len(transactions_df), ""),
        })

        # 2. Vectorized aggregation per edge
        edge_groups = temp_df.groupby(["sender_id", "receiver_id"])
        
        agg_stats = edge_groups.agg(
            total_amt=("amount", "sum"),
            avg_amt=("amount", "mean"),
            min_amt=("amount", "min"),
            max_amt=("amount", "max"),
            std_amt=("amount", "std"),
            txn_cnt=("amount", "count"),
            night_ratio=("is_night", "mean"),
            weekend_ratio=("is_weekend", "mean"),
            first_ts=("ts", "min"),
            last_ts=("ts", "max"),
            chan_div=("channel", "nunique"),
            rail_div=("rail", "nunique"),
            rtgs_wire_cnt=("rail", lambda s: ((s == "RTGS") | (s == "Wire Transfer")).sum()),
            upi_cnt=("rail", lambda s: (s == "UPI").sum()),
            s_branch=("sender_branch", "first"),
            r_branch=("receiver_branch", "first"),
        ).reset_index()

        agg_stats["std_amt"] = agg_stats["std_amt"].fillna(0.0)
        time_span_h = (agg_stats["last_ts"] - agg_stats["first_ts"]).dt.total_seconds() / 3600.0
        agg_stats["time_span_h"] = time_span_h.fillna(0.0)

        # 3. Construct feature rows
        rows = []
        for _, row in agg_stats.iterrows():
            u = str(row["sender_id"])
            v = str(row["receiver_id"])
            total = float(row["total_amt"])
            avg = float(row["avg_amt"])
            mn = float(row["min_amt"])
            mx = float(row["max_amt"])
            std = float(row["std_amt"])
            cnt = int(row["txn_cnt"])

            # Near-threshold structuring indicator
            if avg < self.struct_cap:
                near_threshold = max(0.0, 1.0 - abs(avg - self.struct_threshold) / self.struct_threshold)
            else:
                near_threshold = 0.0

            # Branch match
            s_br = str(row["s_branch"])
            r_br = str(row["r_branch"])
            same_branch = int(s_br == r_br and s_br != "" and s_br != "nan")

            # Entity types from context
            u_type = context.get_node_type(u)
            v_type = context.get_node_type(v)

            # High value & UPI shares
            high_val_share = float(row["rtgs_wire_cnt"]) / max(cnt, 1)
            upi_share = float(row["upi_cnt"]) / max(cnt, 1)

            feat = {
                # 1. Transaction Amount Features
                "log_total_amount": float(np.log1p(max(total, 0.0))),
                "log_avg_amount": float(np.log1p(max(avg, 0.0))),
                "log_max_amount": float(np.log1p(max(mx, 0.0))),
                "log_min_amount": float(np.log1p(max(mn, 0.0))),
                "amount_cv": float(std / max(avg, 1.0)),
                # 2. Temporal and Velocity Features
                "time_span_hours": float(row["time_span_h"]),
                "night_ratio": float(row["night_ratio"]),
                "weekend_ratio": float(row["weekend_ratio"]),
                # 3. Account Activity Features
                "txn_count": cnt,
                "sender_in_degree": context.get_in_degree(u),
                "sender_out_degree": context.get_out_degree(u),
                "sender_log_in_strength": float(np.log1p(context.get_in_strength(u))),
                "sender_log_out_strength": float(np.log1p(context.get_out_strength(u))),
                "receiver_in_degree": context.get_in_degree(v),
                "receiver_out_degree": context.get_out_degree(v),
                "receiver_log_in_strength": float(np.log1p(context.get_in_strength(v))),
                "receiver_log_out_strength": float(np.log1p(context.get_out_strength(v))),
                # 4. Sender and Receiver Relationship Features
                "sender_is_individual": int(u_type == "individual"),
                "sender_is_business": int(u_type == "business"),
                "sender_is_shell": int(u_type == "shell_company"),
                "receiver_is_individual": int(v_type == "individual"),
                "receiver_is_business": int(v_type == "business"),
                "receiver_is_shell": int(v_type == "shell_company"),
                "same_branch": same_branch,
                # 5. Graph-Derived Features
                "in_scc_3plus": context.is_in_scc3(u, v),
                # 6. Transaction Behaviour Features
                "channel_diversity": int(row["chan_div"]),
                "rail_diversity": int(row["rail_div"]),
                "high_value_rail_share": high_val_share,
                "upi_share": upi_share,
                "near_threshold_score": near_threshold,
                # Metadata key
                "__edge__": f"{u}->{v}",
            }
            rows.append(feat)

        feat_df = pd.DataFrame(rows).set_index("__edge__")
        return feat_df[BASELINE_FEATURE_COLUMNS]

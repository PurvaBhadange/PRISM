"""
PRISM Startup Snapshot & Equality Verifier
1. Captures baseline snapshot using the unoptimized per-row .loc and iterrows baseline logic,
   confirming sent_df/recv_df index uniqueness and account ID type matching.
2. Compares against the optimized backend.app.data_store implementation for 100% exact parity.
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
import time
from pathlib import Path

# Ensure PRISM root is in sys.path
PRISM_ROOT = Path(__file__).resolve().parent.parent
if str(PRISM_ROOT) not in sys.path:
    sys.path.insert(0, str(PRISM_ROOT))

import networkx as nx
import pandas as pd
from ml.preprocessing.cleaner import clean_and_sort_transactions

SNAPSHOT_PATH = PRISM_ROOT / "data" / "processed" / "startup_snapshot_before.pkl"


def build_baseline_snapshot() -> dict:
    """Builds account_stats and graph edges using the exact unoptimized baseline logic."""
    print("=" * 80)
    print("STEP 1: Executing Baseline Startup Logic (.loc & iterrows)")
    print("=" * 80)
    t0 = time.perf_counter()

    outputs_dir = PRISM_ROOT / "data" / "processed" / "pipeline_outputs_v2"
    txns_path = PRISM_ROOT / "data" / "processed" / "ibm_aml" / "transactions.parquet"

    # Load alerts and incidents for mapping
    alerts_file = outputs_dir / "prism_alerts.json"
    with open(alerts_file, "r", encoding="utf-8") as f:
        alerts_list = json.load(f)
    account_to_alerts = {}
    for a in alerts_list:
        for ent in a.get("entities", []):
            account_to_alerts.setdefault(ent, []).append(a["alert_id"])

    incidents_file = outputs_dir / "prism_incidents.json"
    with open(incidents_file, "r", encoding="utf-8") as f:
        incidents_list = json.load(f)
    account_to_incidents = {}
    for inc in incidents_list:
        for ent in inc.get("entities", []):
            account_to_incidents.setdefault(ent, []).append(inc["incident_id"])

    # Load cleaned transactions
    df_raw = pd.read_parquet(txns_path)
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)
    amt_col = "amount_usd" if "amount_usd" in df_clean.columns else "amount"

    # Baseline Graph Construction using iterrows()
    print("Building baseline graph using iterrows()...")
    graph = nx.DiGraph()
    grouped = df_clean.groupby(["sender_id", "receiver_id"]).agg(
        total_amount=(amt_col, "sum"),
        transaction_count=("transaction_id", "count"),
        is_fraud=("is_fraud", "any"),
    ).reset_index()

    for _, row in grouped.iterrows():
        u = str(row["sender_id"])
        v = str(row["receiver_id"])
        graph.add_edge(
            u,
            v,
            total_amount=float(row["total_amount"]),
            transaction_count=int(row["transaction_count"]),
            is_fraud=bool(row["is_fraud"]),
        )

    # Baseline Account Stats using .loc[acct] inside loop
    print("Building baseline account stats using per-row .loc[acct] loop...")
    sent_df = df_clean.groupby("sender_id").agg(
        total_sent=(amt_col, "sum"),
        out_txns=("transaction_id", "count"),
        out_cparties=("receiver_id", "nunique"),
        first_seen=("timestamp", "min"),
        last_seen=("timestamp", "max"),
    )
    recv_df = df_clean.groupby("receiver_id").agg(
        total_recv=(amt_col, "sum"),
        in_txns=("transaction_id", "count"),
        in_cparties=("sender_id", "nunique"),
    )

    all_accounts = set(df_clean["sender_id"]).union(set(df_clean["receiver_id"]))

    # Index Uniqueness and Type Parity Confirmations
    print("\n--- Confirming Index Uniqueness & ID Types ---")
    assert sent_df.index.is_unique, "FAIL: sent_df index is not unique!"
    assert recv_df.index.is_unique, "FAIL: recv_df index is not unique!"
    print(f"CONFIRMED: sent_df.index.is_unique = True ({len(sent_df):,} unique senders)")
    print(f"CONFIRMED: recv_df.index.is_unique = True ({len(recv_df):,} unique receivers)")

    sample_acct = next(iter(all_accounts))
    sample_sent = next(iter(sent_df.index))
    sample_recv = next(iter(recv_df.index))
    assert type(sample_acct) is str, f"Expected str for all_accounts, got {type(sample_acct)}"
    assert type(sample_sent) is str, f"Expected str for sent_df index, got {type(sample_sent)}"
    assert type(sample_recv) is str, f"Expected str for recv_df index, got {type(sample_recv)}"
    print(f"CONFIRMED: Account ID types match perfectly: all_accounts={type(sample_acct).__name__}, "
          f"sent_df.index={type(sample_sent).__name__}, recv_df.index={type(sample_recv).__name__}")
    print(f"Total unique transacting accounts: {len(all_accounts):,}\n")

    account_stats = {}
    for acct in all_accounts:
        sent_info = sent_df.loc[acct] if acct in sent_df.index else None
        recv_info = recv_df.loc[acct] if acct in recv_df.index else None

        tot_sent = float(sent_info["total_sent"]) if sent_info is not None else 0.0
        tot_recv = float(recv_info["total_recv"]) if recv_info is not None else 0.0
        out_deg = int(sent_info["out_cparties"]) if sent_info is not None else 0
        in_deg = int(recv_info["in_cparties"]) if recv_info is not None else 0
        n_txns = (int(sent_info["out_txns"]) if sent_info is not None else 0) + (int(recv_info["in_txns"]) if recv_info is not None else 0)

        account_stats[acct] = {
            "account_id": acct,
            "in_degree": in_deg,
            "out_degree": out_deg,
            "total_sent_usd": tot_sent,
            "total_received_usd": tot_recv,
            "net_flow_usd": tot_recv - tot_sent,
            "transaction_count": n_txns,
            "associated_alert_ids": account_to_alerts.get(acct, []),
            "associated_incident_ids": account_to_incidents.get(acct, []),
            "is_flagged": len(account_to_alerts.get(acct, [])) > 0,
        }

    edges_sorted = sorted(
        [
            (u, v, dict(data))
            for u, v, data in graph.edges(data=True)
        ],
        key=lambda x: (x[0], x[1]),
    )

    t_baseline = time.perf_counter() - t0
    print(f"Baseline startup completed in {t_baseline:.2f} seconds.")

    snapshot_data = {
        "account_stats": account_stats,
        "edges": edges_sorted,
        "edge_count": len(edges_sorted),
        "node_count": len(account_stats),
        "baseline_time_seconds": t_baseline,
    }

    SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(SNAPSHOT_PATH, "wb") as f:
        pickle.dump(snapshot_data, f, protocol=pickle.HIGHEST_PROTOCOL)

    print(f"Saved baseline snapshot to: {SNAPSHOT_PATH}")
    return snapshot_data


def run_compare(before_data: dict | None = None):
    print("\n" + "=" * 80)
    print("STEP 2: Executing Optimized Startup & Parity Verification")
    print("=" * 80)

    if before_data is None:
        if not SNAPSHOT_PATH.exists():
            print(f"ERROR: Baseline snapshot file not found at {SNAPSHOT_PATH}. Building baseline first...")
            before_data = build_baseline_snapshot()
        else:
            with open(SNAPSHOT_PATH, "rb") as f:
                before_data = pickle.load(f)

    # Import and run optimized data_store
    from backend.app.data_store import PRISMDataStore
    optimized_store = PRISMDataStore()

    t0 = time.perf_counter()
    optimized_store.load()
    t_optimized = time.perf_counter() - t0
    print(f"Optimized DataStore loaded in {t_optimized:.2f} seconds.")
    if "baseline_time_seconds" in before_data:
        speedup = before_data["baseline_time_seconds"] / max(t_optimized, 0.001)
        print(f"Speedup: {speedup:.1f}x faster ({before_data['baseline_time_seconds']:.2f}s -> {t_optimized:.2f}s)")

    # 1. Compare Account Stats
    print("\nVerifying account_stats exact equality...")
    after_stats = optimized_store.account_stats
    before_stats = before_data["account_stats"]

    if set(after_stats.keys()) != set(before_stats.keys()):
        diff = set(after_stats.keys()).symmetric_difference(set(before_stats.keys()))
        print(f"FAIL: Account keys mismatch! Symmetric difference count: {len(diff)}")
        sys.exit(1)

    mismatches = 0
    for acct, b_val in before_stats.items():
        a_val = after_stats.get(acct)
        if a_val != b_val:
            mismatches += 1
            if mismatches <= 5:
                print(f"Mismatch in account {acct}:")
                print(f"  Before: {b_val}")
                print(f"  After : {a_val}")

    if mismatches > 0:
        print(f"FAIL: {mismatches} account_stats records mismatched!")
        sys.exit(1)
    else:
        print(f"PASS: Exact equality confirmed for all {len(after_stats):,} account_stats dictionaries.")

    # 2. Compare Graph Edges & Attributes
    print("\nVerifying graph edges and attributes...")
    after_edges_sorted = sorted(
        [
            (u, v, dict(data))
            for u, v, data in optimized_store.graph.edges(data=True)
        ],
        key=lambda x: (x[0], x[1]),
    )
    before_edges_sorted = before_data["edges"]

    if len(after_edges_sorted) != len(before_edges_sorted):
        print(f"FAIL: Edge count mismatch! Before={len(before_edges_sorted)}, After={len(after_edges_sorted)}")
        sys.exit(1)

    edge_mismatches = 0
    for i in range(len(before_edges_sorted)):
        if after_edges_sorted[i] != before_edges_sorted[i]:
            edge_mismatches += 1
            if edge_mismatches <= 5:
                print(f"Edge mismatch at index {i}:")
                print(f"  Before: {before_edges_sorted[i]}")
                print(f"  After : {after_edges_sorted[i]}")

    if edge_mismatches > 0:
        print(f"FAIL: {edge_mismatches} graph edges or attributes mismatched!")
        sys.exit(1)
    else:
        print(f"PASS: Exact equality confirmed for all {len(after_edges_sorted):,} graph edges and attributes.")

    print("\n" + "=" * 80)
    print("ALL CHECKS PASSED: 100% Structural, Key, and Value Parity Confirmed.")
    print("=" * 80)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PRISM Startup Snapshot & Equality Verifier")
    parser.add_argument("--save", action="store_true", help="Capture baseline snapshot only")
    parser.add_argument("--compare", action="store_true", help="Compare current store against existing baseline snapshot")
    args = parser.parse_args()

    if args.save:
        build_baseline_snapshot()
    elif args.compare:
        run_compare()
    else:
        # Default behavior: reuse existing baseline snapshot if present, otherwise build once
        if SNAPSHOT_PATH.exists():
            print(f"Reusing existing baseline snapshot: {SNAPSHOT_PATH}")
            with open(SNAPSHOT_PATH, "rb") as f:
                data = pickle.load(f)
            run_compare(data)
        else:
            data = build_baseline_snapshot()
            run_compare(data)

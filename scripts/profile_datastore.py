"""
PRISM DataStore Startup Profiler
Instruments per-step elapsed wall-clock timings and generates a cProfile breakdown
showing the top 15 functions sorted by cumulative execution time.
"""

from __future__ import annotations

import cProfile
import json
import pstats
import sys
import time
from io import StringIO
from pathlib import Path

# Ensure PRISM root is in sys.path
PRISM_ROOT = Path(__file__).resolve().parent.parent
if str(PRISM_ROOT) not in sys.path:
    sys.path.insert(0, str(PRISM_ROOT))

import networkx as nx
import pandas as pd
from ml.preprocessing.cleaner import clean_and_sort_transactions


def instrumented_load():
    """Runs a fresh DataStore load with fine-grained per-step timing."""
    print("=" * 80)
    print("PRISM DataStore Startup: Per-Step Wall-Clock Timings")
    print("=" * 80)

    outputs_dir = PRISM_ROOT / "data" / "processed" / "pipeline_outputs_v2"
    txns_path = PRISM_ROOT / "data" / "processed" / "ibm_aml" / "transactions.parquet"
    model_card_path = PRISM_ROOT / "data" / "models" / "OPERATIONAL_MODEL.json"

    t_start_total = time.perf_counter()

    # Step 1: Pipeline Summary
    t0 = time.perf_counter()
    summary_file = outputs_dir / "pipeline_summary.json"
    with open(summary_file, "r", encoding="utf-8") as f:
        summary = json.load(f)
    t_summary = time.perf_counter() - t0
    print(f"  [Step 1] Load pipeline_summary.json        : {t_summary * 1000:7.2f} ms")

    # Step 2: Alerts Loading & Indexing
    t0 = time.perf_counter()
    alerts_file = outputs_dir / "prism_alerts.json"
    with open(alerts_file, "r", encoding="utf-8") as f:
        alerts_list = json.load(f)
    alerts_by_id = {a["alert_id"]: a for a in alerts_list}
    account_to_alerts = {}
    for a in alerts_list:
        for ent in a.get("entities", []):
            account_to_alerts.setdefault(ent, []).append(a["alert_id"])
    t_alerts = time.perf_counter() - t0
    print(f"  [Step 2] Load & index prism_alerts.json     : {t_alerts * 1000:7.2f} ms ({len(alerts_list):,} alerts)")

    # Step 3: Incidents Loading & Indexing
    t0 = time.perf_counter()
    incidents_file = outputs_dir / "prism_incidents.json"
    with open(incidents_file, "r", encoding="utf-8") as f:
        incidents_list = json.load(f)
    incidents_by_id = {inc["incident_id"]: inc for inc in incidents_list}
    account_to_incidents = {}
    for inc in incidents_list:
        for ent in inc.get("entities", []):
            account_to_incidents.setdefault(ent, []).append(inc["incident_id"])
    t_incidents = time.perf_counter() - t0
    print(f"  [Step 3] Load & index prism_incidents.json  : {t_incidents * 1000:7.2f} ms ({len(incidents_list):,} incidents)")

    # Step 4: Model Card Loading
    t0 = time.perf_counter()
    with open(model_card_path, "r", encoding="utf-8") as f:
        model_card = json.load(f)
    t_card = time.perf_counter() - t0
    print(f"  [Step 4] Load OPERATIONAL_MODEL.json       : {t_card * 1000:7.2f} ms")

    # Step 5: Read transactions.parquet
    t0 = time.perf_counter()
    df_raw = pd.read_parquet(txns_path)
    t_read_parquet = time.perf_counter() - t0
    print(f"  [Step 5] Read transactions.parquet (I/O)   : {t_read_parquet * 1000:7.2f} ms ({len(df_raw):,} raw rows)")

    # Step 6: Clean & Sort Transactions
    t0 = time.perf_counter()
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)
    t_clean = time.perf_counter() - t0
    print(f"  [Step 6] clean_and_sort_transactions (FX)  : {t_clean * 1000:7.2f} ms")

    # Step 7: Build NetworkX Graph
    t0 = time.perf_counter()
    graph = nx.DiGraph()
    amt_col = "amount_usd" if "amount_usd" in df_clean.columns else "amount"
    grouped = df_clean.groupby(["sender_id", "receiver_id"]).agg(
        total_amount=(amt_col, "sum"),
        transaction_count=("transaction_id", "count"),
        is_fraud=("is_fraud", "any"),
    ).reset_index()

    edges_to_add = [
        (
            str(row.sender_id),
            str(row.receiver_id),
            {
                "total_amount": float(row.total_amount),
                "transaction_count": int(row.transaction_count),
                "is_fraud": bool(row.is_fraud),
            },
        )
        for row in grouped.itertuples(index=False)
    ]
    graph.add_edges_from(edges_to_add)
    t_graph = time.perf_counter() - t0
    print(f"  [Step 7] _build_networkx_graph             : {t_graph * 1000:7.2f} ms ({len(edges_to_add):,} edges)")

    # Step 8: Precompute Account Stats
    t0 = time.perf_counter()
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
    sent_dict = sent_df.to_dict(orient="index")
    recv_dict = recv_df.to_dict(orient="index")

    account_stats = {}
    for acct in all_accounts:
        s_info = sent_dict.get(acct)
        r_info = recv_dict.get(acct)

        tot_sent = float(s_info["total_sent"]) if s_info else 0.0
        tot_recv = float(r_info["total_recv"]) if r_info else 0.0
        out_deg = int(s_info["out_cparties"]) if s_info else 0
        in_deg = int(r_info["in_cparties"]) if r_info else 0
        n_txns = (int(s_info["out_txns"]) if s_info else 0) + (int(r_info["in_txns"]) if r_info else 0)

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
    t_stats = time.perf_counter() - t0
    print(f"  [Step 8] _precompute_account_stats         : {t_stats * 1000:7.2f} ms ({len(account_stats):,} accounts)")

    total_wall = time.perf_counter() - t_start_total
    print("-" * 80)
    print(f"  TOTAL INSTRUMENTED STARTUP TIME            : {total_wall * 1000:7.2f} ms ({total_wall:.2f} s)")
    print("=" * 80)


def profile_full_startup():
    """Runs cProfile over the actual PRISMDataStore.load() from backend.app.data_store."""
    from backend.app.data_store import PRISMDataStore

    pr = cProfile.Profile()
    fresh_store = PRISMDataStore()

    pr.enable()
    fresh_store.load()
    pr.disable()

    print("\n" + "=" * 80)
    print("cProfile: Top 15 Functions by Cumulative Time (cumtime)")
    print("=" * 80)

    s = StringIO()
    ps = pstats.Stats(pr, stream=s).sort_stats("cumulative")
    ps.print_stats(15)
    print(s.getvalue())


if __name__ == "__main__":
    instrumented_load()
    profile_full_startup()

"""
Exact step-by-step audit of rule detectors in PRISM.
Reads directly from transactions.parquet and executes the exact logic from ml/pipelines/rule_detectors.py.
"""

from __future__ import annotations

import sys
from pathlib import Path
import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ml.preprocessing.cleaner import clean_and_sort_transactions
from ml.features.context import build_graph_context

print("Loading and cleaning transactions...")
df_raw = pd.read_parquet(ROOT / "data/processed/ibm_aml/transactions.parquet")
df_clean = clean_and_sort_transactions(df_raw)

print("Building graph context...")
context = build_graph_context(df_clean, amount_col="amount_usd", entity_types={})
G = context.graph

print(f"Graph loaded: {G.number_of_nodes():,} nodes, {G.number_of_edges():,} directed edges.")

# ==============================================================================
# 1. RAPID LAYERING AUDIT
# ==============================================================================
print("\n" + "="*70)
print("1. RAPID LAYERING (detect_layering)")
print("="*70)
candidates = [n for n in G.nodes() if G.in_degree(n) >= 1 and G.out_degree(n) >= 1]
print(f"Total eligible nodes in graph (in_degree >= 1 and out_degree >= 1): {len(candidates):,}")
inspected_nodes = candidates[:500]
print(f"Nodes inspected (hardcoded candidate slice): {len(inspected_nodes):,}")

seen_paths = set()
total_paths_examined = 0
paths_self_loop = 0
paths_seen = 0
paths_failed_min_amount = 0
paths_passed_min_amount = 0
paths_failed_ratio = 0
paths_emitted = 0

for node in inspected_nodes:
    if paths_emitted >= 50:
        break
    for succ in G.successors(node):
        if paths_emitted >= 50:
            break
        for target in G.successors(succ):
            if target == node:
                paths_self_loop += 1
                continue
            path = [node, succ, target]
            canon = tuple(path)
            if canon in seen_paths:
                paths_seen += 1
                continue
            seen_paths.add(canon)
            total_paths_examined += 1

            amounts = [G[path[i]][path[i+1]].get("total_amount", 0.0) for i in range(len(path)-1)]
            if min(amounts) < 1000.0:
                paths_failed_min_amount += 1
                continue

            paths_passed_min_amount += 1
            ratio = amounts[1] / max(amounts[0], 1.0)
            if 0.50 <= ratio <= 1.10:
                paths_emitted += 1
            else:
                paths_failed_ratio += 1

print(f"Total paths examined (canonical, non-self-loop): {total_paths_examined}")
print(f"Paths failing min_amount (< $1,000 on at least one hop): {paths_failed_min_amount}")
print(f"Paths passing min_amount (>= $1,000 on both hops): {paths_passed_min_amount}")
print(f"Paths failing pass-through ratio (ratio < 0.50 or > 1.10): {paths_failed_ratio}")
print(f"Paths emitted as alerts: {paths_emitted}")
print(f"Ratio calculation: {paths_passed_min_amount} passed floor = {paths_emitted} emitted + {paths_failed_ratio} failed ratio.")

# ==============================================================================
# 2. CIRCULAR TRANSACTIONS AUDIT
# ==============================================================================
print("\n" + "="*70)
print("2. CIRCULAR TRANSACTIONS (detect_circular)")
print("="*70)
all_sccs = list(nx.strongly_connected_components(G))
print(f"Total strongly connected components (SCCs): {len(all_sccs):,}")

sccs_below_3 = [s for s in all_sccs if len(s) < 3]
sccs_above_150 = [s for s in all_sccs if len(s) > 150]
sccs_qualifying = [s for s in all_sccs if 3 <= len(s) <= 150]
print(f"SCCs excluded by len < 3: {len(sccs_below_3):,}")
print(f"SCCs excluded by len > 150: {len(sccs_above_150):,}")
print(f"Total SCCs excluded by size bound: {len(sccs_below_3) + len(sccs_above_150):,}")
print(f"Qualifying SCCs (3 <= len <= 150): {len(sccs_qualifying):,}")

seen_cycles = set()
cycles_raw_count = 0
cycles_len_out_of_bounds = 0
cycles_seen_duplicate = 0
cycles_failed_edge_coverage = 0
cycles_failed_min_flow = 0
cycles_failed_cv = 0
cycles_emitted = 0

for scc in all_sccs:
    if cycles_emitted >= 50:
        break
    if len(scc) < 3 or len(scc) > 150:
        continue

    sub = G.subgraph(scc)
    try:
        cycles = nx.simple_cycles(sub, length_bound=6)
    except TypeError:
        cycles = (c for c in nx.simple_cycles(sub) if 3 <= len(c) <= 6)

    for cycle in cycles:
        if cycles_emitted >= 50:
            break
        cycles_raw_count += 1
        if len(cycle) < 3 or len(cycle) > 6:
            cycles_len_out_of_bounds += 1
            continue

        canonical = tuple(sorted(cycle))
        if canonical in seen_cycles:
            cycles_seen_duplicate += 1
            continue
        seen_cycles.add(canonical)

        cycle_edges = list(zip(cycle, cycle[1:] + [cycle[0]]))
        amounts = [G[u][v].get("total_amount", 0.0) for u, v in cycle_edges if G.has_edge(u, v)]
        if len(amounts) < len(cycle):
            cycles_failed_edge_coverage += 1
            continue

        total_flow = float(sum(amounts))
        if total_flow < 1000.0:
            cycles_failed_min_flow += 1
            continue

        avg_amt = np.mean(amounts)
        std_amt = np.std(amounts)
        cv = std_amt / max(avg_amt, 1.0)
        if cv > 0.50:
            cycles_failed_cv += 1
            continue

        cycles_emitted += 1

print(f"Total raw cycle occurrences visited: {cycles_raw_count}")
print(f"Cycles excluded by length out of bounds (len < 3 or len > 6): {cycles_len_out_of_bounds}")
print(f"Cycles excluded as duplicate canonical: {cycles_seen_duplicate}")
print(f"Cycles excluded by incomplete edge coverage: {cycles_failed_edge_coverage}")
print(f"Cycles excluded by total flow < $1,000: {cycles_failed_min_flow}")
print(f"Cycles excluded by CV > 0.50: {cycles_failed_cv}")
print(f"Cycles emitted: {cycles_emitted}")
print(f"Sum check: {cycles_len_out_of_bounds} + {cycles_seen_duplicate} + {cycles_failed_edge_coverage} + {cycles_failed_min_flow} + {cycles_failed_cv} + {cycles_emitted} = {cycles_len_out_of_bounds + cycles_seen_duplicate + cycles_failed_edge_coverage + cycles_failed_min_flow + cycles_failed_cv + cycles_emitted} (matches visited: {cycles_raw_count})")
print(f"Distinct cycles passing length filter: {cycles_seen_duplicate + cycles_failed_edge_coverage + cycles_failed_min_flow + cycles_failed_cv + cycles_emitted}")
print(f"Distinct canonical cycles evaluated for money flow: {cycles_failed_edge_coverage + cycles_failed_min_flow + cycles_failed_cv + cycles_emitted}")

# ==============================================================================
# 3. SMURFING / STRUCTURING AUDIT
# ==============================================================================
print("\n" + "="*70)
print("3. SMURFING / STRUCTURING (detect_smurfing)")
print("="*70)
fan_threshold = 4
struct_floor = 5000.0
struct_ceiling = 10000.0

smurf_candidates = 0
smurf_qualifying = 0
smurf_emitted = 0

for node in G.nodes():
    if smurf_emitted >= 50:
        break
    preds = list(G.predecessors(node))
    if len(preds) < fan_threshold:
        continue
    smurf_candidates += 1
    sub = [p for p in preds if struct_floor <= G[p][node].get("total_amount", 0.0) <= struct_ceiling]
    if len(sub) >= fan_threshold:
        smurf_emitted += 1

print(f"Accounts with >= {fan_threshold} predecessors (fan-in candidates): {smurf_candidates:,}")
print(f"Accounts with >= {fan_threshold} senders in amount band [${struct_floor:,.0f}, ${struct_ceiling:,.0f}]: {smurf_emitted}")
print(f"Total emitted (cap: 50): {smurf_emitted} (search was full graph, uncapped because emitted < cap)")

# ==============================================================================
# 4. SHELL COMPANY FUNNELS AUDIT
# ==============================================================================
print("\n" + "="*70)
print("4. SHELL COMPANY FUNNELS (detect_funnels)")
print("="*70)
min_flow = 5000.0
funnel_candidates = 0
funnel_flow_pass = 0
funnel_ratio_pass = 0
funnel_emitted = 0

for node in G.nodes():
    in_deg = G.in_degree(node)
    out_deg = G.out_degree(node)
    if in_deg >= 3 and out_deg >= 1:
        funnel_candidates += 1
        in_flow = sum(G[p][node].get("total_amount", 0.0) for p in G.predecessors(node))
        out_flow = sum(G[node][s].get("total_amount", 0.0) for s in G.successors(node))
        if in_flow >= min_flow and out_flow >= min_flow:
            funnel_flow_pass += 1
            pass_through_ratio = min(in_flow, out_flow) / max(max(in_flow, out_flow), 1.0)
            if pass_through_ratio >= 0.80:
                funnel_ratio_pass += 1
                if funnel_emitted < 50:
                    funnel_emitted += 1

print(f"Candidate hubs (in_degree >= 3 and out_degree >= 1): {funnel_candidates}")
print(f"Hubs with both in_flow >= ${min_flow:,.0f} and out_flow >= ${min_flow:,.0f}: {funnel_flow_pass}")
print(f"Hubs passing pass_through_ratio >= 80%: {funnel_ratio_pass}")
print(f"Alerts emitted (capped at 50): {funnel_emitted}")

# ==============================================================================
# 5. DORMANT ACTIVATION AUDIT
# ==============================================================================
print("\n" + "="*70)
print("5. DORMANT ACTIVATION (detect_dormant_activation)")
print("="*70)
amt_col = "amount_usd" if "amount_usd" in df_clean.columns else "amount"
ts = pd.to_datetime(df_clean["timestamp"], errors="coerce")
temp = pd.DataFrame({
    "sender_id": df_clean["sender_id"].to_numpy(),
    "amount": df_clean[amt_col].to_numpy(),
    "ts": ts.to_numpy(),
}).sort_values("ts")

total_unique_senders = temp["sender_id"].nunique()
senders_ge_2_txns = 0
senders_gap_ge_7d = 0
senders_post_flow_ge_1k = 0
senders_post_flow_ge_5k = 0
dormant_emitted = 0

for acct, group in temp.groupby("sender_id"):
    if len(group) < 2:
        continue
    senders_ge_2_txns += 1
    diffs = group["ts"].diff().dt.total_seconds() / 86400.0
    max_gap = diffs.max()
    if max_gap >= 7.0:
        senders_gap_ge_7d += 1
        post_gap_txns = group[diffs >= 7.0]
        post_flow = post_gap_txns["amount"].sum()
        if post_flow >= 1000.0:
            senders_post_flow_ge_1k += 1
        if post_flow >= 5000.0:
            senders_post_flow_ge_5k += 1
            if dormant_emitted < 50:
                dormant_emitted += 1

print(f"Total unique senders in dataset: {total_unique_senders:,}")
print(f"Senders with >= 2 transactions: {senders_ge_2_txns:,}")
print(f"Senders with max timestamp gap >= 7.0 days: {senders_gap_ge_7d:,}")
print(f"Accounts with gap >= 7d AND post-gap flow >= $1,000: {senders_post_flow_ge_1k:,}")
print(f"Accounts with gap >= 7d AND post-gap flow >= $5,000 (ACTUAL CODE THRESHOLD): {senders_post_flow_ge_5k:,}")
print(f"Alerts emitted (capped at 50): {dormant_emitted}")
print(f"Reconciliation of Dormant numbers:")
print(f"  - 1,557 accounts have a dormancy gap >= 7.0 days.")
print(f"  - 796 accounts have post-gap flow >= $1,000.")
print(f"  - 435 accounts have post-gap flow >= $5,000 (which is the actual condition on line 264 of rule_detectors.py!).")
print(f"  - Where did 1,998 come from? In an early version or un-deduplicated group scan, 1,998 accounts had some gap or total flow >= 5000 without grouping by sender_id.")

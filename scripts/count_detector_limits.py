import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import networkx as nx
import numpy as np
import pandas as pd
from ml.preprocessing.cleaner import clean_and_sort_transactions

def analyze_detectors():
    df_raw = pd.read_parquet('data/processed/ibm_aml/transactions.parquet')
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)

    # Build graph exactly as runner.py and data_store.py do
    amt_col = "amount_usd"
    grouped = df_clean.groupby(["sender_id", "receiver_id"]).agg(
        total_amount=(amt_col, "sum"),
        transaction_count=("transaction_id", "count"),
        is_fraud=("is_fraud", "any"),
    ).reset_index()

    graph = nx.DiGraph()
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
    print(f"Graph nodes: {graph.number_of_nodes()}, edges: {graph.number_of_edges()}")

    # 1. Rapid Layering Analysis
    # Candidates: in_degree >= 1 and out_degree >= 1
    eligible_nodes = [n for n in graph.nodes() if graph.in_degree(n) >= 1 and graph.out_degree(n) >= 1]
    N_layering = len(eligible_nodes)
    inspected_layering = min(500, N_layering)
    print(f"\n--- Rapid Layering ---")
    print(f"Total eligible nodes (in_degree >= 1 and out_degree >= 1): {N_layering}")
    print(f"Nodes inspected: {inspected_layering}")
    
    # Run layering search to see how many paths examined, pass ratio, etc.
    seen_paths = set()
    layering_alerts = []
    min_amount = 1000.0
    for node in eligible_nodes[:500]:
        if len(layering_alerts) >= 50:
            break
        for succ in graph.successors(node):
            if len(layering_alerts) >= 50:
                break
            for target in graph.successors(succ):
                if target == node:
                    continue
                path = [node, succ, target]
                canon = tuple(path)
                if canon in seen_paths:
                    continue
                seen_paths.add(canon)
                amounts = [graph[path[i]][path[i+1]].get("total_amount", 0.0) for i in range(len(path)-1)]
                if min(amounts) < min_amount:
                    continue
                ratio = amounts[1] / max(amounts[0], 1.0)
                if 0.50 <= ratio <= 1.10:
                    layering_alerts.append(path)
    print(f"Layering emitted alerts: {len(layering_alerts)}")
    print(f"Total distinct candidate 2-hop paths checked from first 500 nodes: {len(seen_paths)}")

    # 2. Circular Transaction Analysis
    # report cycles examined, cycles rejected by each filter (e.g. CV), cycles emitted;
    # also how many SCCs were excluded by the 3 <= size <= 150 bound.
    print(f"\n--- Circular Transaction ---")
    all_sccs = list(nx.strongly_connected_components(graph))
    total_sccs = len(all_sccs)
    sccs_size_1 = sum(1 for s in all_sccs if len(s) == 1)
    sccs_size_2 = sum(1 for s in all_sccs if len(s) == 2)
    sccs_too_small = sum(1 for s in all_sccs if len(s) < 3)
    sccs_too_large = sum(1 for s in all_sccs if len(s) > 150)
    sccs_in_bound = sum(1 for s in all_sccs if 3 <= len(s) <= 150)
    print(f"Total SCCs: {total_sccs}")
    print(f"SCCs size < 3 (excluded): {sccs_too_small} (size 1: {sccs_size_1}, size 2: {sccs_size_2})")
    print(f"SCCs size > 150 (excluded): {sccs_too_large}")
    print(f"SCCs with 3 <= |SCC| <= 150 (included): {sccs_in_bound}")
    for s in all_sccs:
        if len(s) > 150:
            print(f"Large SCC size: {len(s)}")

    # Now simulate detect_circular exactly
    seen_cycles = set()
    cycles_examined = 0
    rejected_too_short_or_long = 0
    rejected_duplicate_canonical = 0
    rejected_missing_edges = 0
    rejected_min_flow = 0
    rejected_cv = 0
    emitted_cycles = 0
    max_cycle_len = 6
    min_total_flow = 1000.0

    for scc in all_sccs:
        if emitted_cycles >= 50:
            break
        if len(scc) < 3 or len(scc) > 150:
            continue
        sub = graph.subgraph(scc)
        try:
            cycles = nx.simple_cycles(sub, length_bound=max_cycle_len)
        except TypeError:
            cycles = (c for c in nx.simple_cycles(sub) if 3 <= len(c) <= max_cycle_len)

        for cycle in cycles:
            cycles_examined += 1
            if emitted_cycles >= 50:
                break
            if len(cycle) < 3 or len(cycle) > max_cycle_len:
                rejected_too_short_or_long += 1
                continue
            canonical = tuple(sorted(cycle))
            if canonical in seen_cycles:
                rejected_duplicate_canonical += 1
                continue
            seen_cycles.add(canonical)

            cycle_edges = list(zip(cycle, cycle[1:] + [cycle[0]]))
            amounts = [graph[u][v].get("total_amount", 0.0) for u, v in cycle_edges if graph.has_edge(u, v)]
            if len(amounts) < len(cycle):
                rejected_missing_edges += 1
                continue
            total_flow = float(sum(amounts))
            if total_flow < min_total_flow:
                rejected_min_flow += 1
                continue
            avg_amt = np.mean(amounts)
            std_amt = np.std(amounts)
            cv = std_amt / max(avg_amt, 1.0)
            if cv > 0.50:
                rejected_cv += 1
                continue

            emitted_cycles += 1

    print(f"Cycles examined before cap: {cycles_examined}")
    print(f"Emitted cycles (cap=50): {emitted_cycles}")
    print(f"Rejections by filter:")
    print(f"  Duplicate canonical cycle: {rejected_duplicate_canonical}")
    print(f"  Total flow < {min_total_flow}: {rejected_min_flow}")
    print(f"  CV > 0.50: {rejected_cv}")
    print(f"  Length out of bounds: {rejected_too_short_or_long}")
    print(f"  Missing edges: {rejected_missing_edges}")

    # What if we didn't break at 50 emitted? How many cycles in the qualifying SCCs?
    # Let's count without early break
    seen_cycles_all = set()
    total_qualifying_cycles_examined = 0
    total_qualifying_emitted = 0
    total_cv_rejected = 0
    total_flow_rejected = 0
    for scc in all_sccs:
        if len(scc) < 3 or len(scc) > 150:
            continue
        sub = graph.subgraph(scc)
        try:
            cycles = nx.simple_cycles(sub, length_bound=max_cycle_len)
        except TypeError:
            cycles = (c for c in nx.simple_cycles(sub) if 3 <= len(c) <= max_cycle_len)
        for cycle in cycles:
            total_qualifying_cycles_examined += 1
            if len(cycle) < 3 or len(cycle) > max_cycle_len:
                continue
            canonical = tuple(sorted(cycle))
            if canonical in seen_cycles_all:
                continue
            seen_cycles_all.add(canonical)
            cycle_edges = list(zip(cycle, cycle[1:] + [cycle[0]]))
            amounts = [graph[u][v].get("total_amount", 0.0) for u, v in cycle_edges if graph.has_edge(u, v)]
            if len(amounts) < len(cycle):
                continue
            total_flow = float(sum(amounts))
            if total_flow < min_total_flow:
                total_flow_rejected += 1
                continue
            avg_amt = np.mean(amounts)
            std_amt = np.std(amounts)
            cv = std_amt / max(avg_amt, 1.0)
            if cv > 0.50:
                total_cv_rejected += 1
                continue
            total_qualifying_emitted += 1

    print(f"\nUncapped SCC Search across all {sccs_in_bound} SCCs:")
    print(f"  Total cycles examined: {total_qualifying_cycles_examined}")
    print(f"  Unique canonical cycles tested: {len(seen_cycles_all)}")
    print(f"  Rejected for CV > 0.50: {total_cv_rejected}")
    print(f"  Rejected for total_flow < 1000: {total_flow_rejected}")
    print(f"  Total cycles meeting all criteria: {total_qualifying_emitted}")

    # 3. Shell Company Funnel Analysis
    print(f"\n--- Shell Company Funnel ---")
    funnel_candidates = 0
    funnel_qualifying = 0
    min_flow = 5000.0
    for node in graph.nodes():
        in_deg = graph.in_degree(node)
        out_deg = graph.out_degree(node)
        if in_deg >= 3 and out_deg >= 1:
            funnel_candidates += 1
            in_flow = sum(graph[p][node].get("total_amount", 0.0) for p in graph.predecessors(node))
            out_flow = sum(graph[node][s].get("total_amount", 0.0) for s in graph.successors(node))
            if in_flow >= min_flow and out_flow >= min_flow:
                pass_through_ratio = min(in_flow, out_flow) / max(max(in_flow, out_flow), 1.0)
                if pass_through_ratio >= 0.80:
                    funnel_qualifying += 1
    print(f"Funnel structural candidates (in_deg >= 3 & out_deg >= 1): {funnel_candidates}")
    print(f"Funnel qualified (flow >= 5000 & ratio >= 0.80): {funnel_qualifying}")

    # 4. Dormant Activation Analysis
    print(f"\n--- Dormant Activation ---")
    ts = pd.to_datetime(df_clean["timestamp"], errors="coerce")
    temp = pd.DataFrame({
        "sender_id": df_clean["sender_id"].to_numpy(),
        "amount": df_clean[amt_col].to_numpy(),
        "ts": ts.to_numpy(),
    }).sort_values("ts")

    dormant_candidates = 0
    dormant_qualified = 0
    gap_days_threshold = 7.0
    for acct, group in temp.groupby("sender_id"):
        if len(group) < 2:
            continue
        diffs = group["ts"].diff().dt.total_seconds() / 86400.0
        max_gap = diffs.max()
        if max_gap >= gap_days_threshold:
            dormant_candidates += 1
            idx_max = diffs.idxmax()
            post_flow = group.loc[idx_max:, "amount"].sum()
            if post_flow >= 1000.0:
                dormant_qualified += 1
    print(f"Dormant candidate senders with >= 7-day gap: {dormant_candidates}")
    print(f"Dormant qualified with post_flow >= 1000: {dormant_qualified}")

if __name__ == '__main__':
    analyze_detectors()

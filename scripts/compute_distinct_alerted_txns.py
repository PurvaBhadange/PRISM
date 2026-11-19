import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import json
import pandas as pd
from ml.preprocessing.cleaner import clean_and_sort_transactions
from ml.preprocessing.splitter import chronological_split

def compute_alerted_transactions():
    df_raw = pd.read_parquet('data/processed/ibm_aml/transactions.parquet')
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)
    
    # Split
    train_df, val_df, test_df, summaries = chronological_split(df_clean)
    
    # Mark partition on each transaction in df_clean
    df_clean['partition'] = 'train'
    df_clean.loc[df_clean['transaction_id'].isin(val_df['transaction_id']), 'partition'] = 'val'
    df_clean.loc[df_clean['transaction_id'].isin(test_df['transaction_id']), 'partition'] = 'test'
    
    with open('data/processed/pipeline_outputs_v2/prism_alerts.json', 'r', encoding='utf-8') as f:
        alerts = json.load(f)
        
    print(f"Loaded {len(alerts)} alerts.")
    
    # 1. Edge-level transaction matching:
    # Build a lookup of (sender_id, receiver_id) -> set of transaction_ids
    edge_to_txns = {}
    node_to_txns = {}
    for idx, row in df_clean.iterrows():
        t_id = row['transaction_id']
        s = row['sender_id']
        r = row['receiver_id']
        edge_to_txns.setdefault((s, r), set()).add(t_id)
        node_to_txns.setdefault(s, set()).add(t_id)
        node_to_txns.setdefault(r, set()).add(t_id)
        
    alerted_txn_ids_edge = set()
    
    for a in alerts:
        pt = a.get('pattern_type', '')
        src = a.get('source', '')
        ents = a.get('entities', [])
        
        if src == 'ml' or pt == 'ML-Detected Anomaly':
            if len(ents) >= 2:
                u, v = ents[0], ents[1]
                alerted_txn_ids_edge.update(edge_to_txns.get((u, v), set()))
        elif pt == 'Circular Transaction':
            for i in range(len(ents)):
                u = ents[i]
                v = ents[(i + 1) % len(ents)]
                alerted_txn_ids_edge.update(edge_to_txns.get((u, v), set()))
        elif pt == 'Rapid Layering':
            for i in range(len(ents) - 1):
                u = ents[i]
                v = ents[i + 1]
                alerted_txn_ids_edge.update(edge_to_txns.get((u, v), set()))
        elif pt == 'Smurfing / Structuring':
            target = ents[0]
            for sender in ents[1:]:
                alerted_txn_ids_edge.update(edge_to_txns.get((sender, target), set()))
        elif pt == 'Shell Company Funnel':
            node = ents[0]
            # Funnel is pass-through at node
            # Edges into node and out of node
            for (u, v), txns in edge_to_txns.items():
                if u == node or v == node:
                    alerted_txn_ids_edge.update(txns)
        elif pt == 'Dormant Activation':
            node = ents[0]
            for (u, v), txns in edge_to_txns.items():
                if u == node:
                    alerted_txn_ids_edge.update(txns)
                    
    print(f"\nDistinct alerted transaction count (edge/typology mapping): {len(alerted_txn_ids_edge)}")
    
    # Check sum of distinct alerted transactions per partition
    alerted_df = df_clean[df_clean['transaction_id'].isin(alerted_txn_ids_edge)]
    
    total_distinct_usd = alerted_df['amount_usd'].sum()
    train_distinct_usd = alerted_df[alerted_df['partition'] == 'train']['amount_usd'].sum()
    val_distinct_usd = alerted_df[alerted_df['partition'] == 'val']['amount_usd'].sum()
    test_distinct_usd = alerted_df[alerted_df['partition'] == 'test']['amount_usd'].sum()
    oos_distinct_usd = val_distinct_usd + test_distinct_usd
    
    total_txns_usd = df_clean['amount_usd'].sum()
    train_txns_usd = train_df['amount_usd'].sum()
    val_txns_usd = val_df['amount_usd'].sum()
    test_txns_usd = test_df['amount_usd'].sum()
    oos_txns_usd = val_txns_usd + test_txns_usd
    
    print("\n--- Money Audit Results ---")
    print(f"(i) Total amount_usd of all 100,000 transactions: ${total_txns_usd:,.2f}")
    print(f"(ii) Per partition total amount_usd:")
    print(f"     Train: ${train_txns_usd:,.2f}")
    print(f"     Val:   ${val_txns_usd:,.2f}")
    print(f"     Test:  ${test_txns_usd:,.2f}")
    print(f"     Val + Test (OOS): ${oos_txns_usd:,.2f}")
    print(f"(iii) Sum of amount_usd over DISTINCT alerted transactions:")
    print(f"     All:   ${total_distinct_usd:,.2f} ({len(alerted_df):,} txns, {total_distinct_usd/total_txns_usd*100:.2f}% of total)")
    print(f"     Train: ${train_distinct_usd:,.2f} ({len(alerted_df[alerted_df['partition']=='train']):,} txns, {train_distinct_usd/train_txns_usd*100:.2f}% of train)")
    print(f"     Val:   ${val_distinct_usd:,.2f} ({len(alerted_df[alerted_df['partition']=='val']):,} txns, {val_distinct_usd/val_txns_usd*100:.2f}% of val)")
    print(f"     Test:  ${test_distinct_usd:,.2f} ({len(alerted_df[alerted_df['partition']=='test']):,} txns, {test_distinct_usd/test_txns_usd*100:.2f}% of test)")
    print(f"     Val + Test (OOS): ${oos_distinct_usd:,.2f} ({len(alerted_df[alerted_df['partition'].isin(['val','test'])]):,} txns, {oos_distinct_usd/oos_txns_usd*100:.2f}% of OOS)")

if __name__ == '__main__':
    compute_alerted_transactions()

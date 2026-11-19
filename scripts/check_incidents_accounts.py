import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import json
import pandas as pd
from ml.preprocessing.cleaner import clean_and_sort_transactions

def check_incidents_and_accounts():
    df_raw = pd.read_parquet('data/processed/ibm_aml/transactions.parquet')
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)

    with open('data/processed/pipeline_outputs_v2/prism_incidents.json', 'r', encoding='utf-8') as f:
        incidents = {inc['incident_id']: inc for inc in json.load(f)}

    with open('data/processed/pipeline_outputs_v2/prism_alerts.json', 'r', encoding='utf-8') as f:
        alerts = {a['alert_id']: a for a in json.load(f)}

    inc1 = incidents['INC-0001']
    print('INC-0001 recorded total_flow on disk:', inc1['total_flow'])

    # Member alert edges
    member_txns = []
    for aid in inc1['alert_ids']:
        a = alerts[aid]
        u, v = a['entities'][0], a['entities'][1]
        matching = df_clean[(df_clean['sender_id'] == u) & (df_clean['receiver_id'] == v)]
        amt_sum = matching['amount_usd'].sum()
        print(f"Alert {aid} ({u} -> {v}): {len(matching)} txns, amount_usd sum={amt_sum:,.2f}")
        member_txns.append(matching)

    inc1_df = pd.concat(member_txns).drop_duplicates(subset=['transaction_id'])
    distinct_sum = inc1_df['amount_usd'].sum()
    print(f"INC-0001 distinct member transactions count: {len(inc1_df)}")
    print(f"INC-0001 distinct member transactions sum: ${distinct_sum:,.2f} ({distinct_sum})")
    
    # What about account profile totals?
    # Let's inspect an account, e.g. '150240-812D22980'
    acct = '150240-812D22980'
    sent = df_clean[df_clean['sender_id'] == acct]
    recv = df_clean[df_clean['receiver_id'] == acct]
    print(f"\nAccount {acct}:")
    print(f"Sent: {len(sent)} txns, sum=${sent['amount_usd'].sum():,.2f}")
    print(f"Received: {len(recv)} txns, sum=${recv['amount_usd'].sum():,.2f}")
    print(f"Overlap txns (sent to self): {len(sent[sent['receiver_id'] == acct])}")

if __name__ == '__main__':
    check_incidents_and_accounts()

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import json
import pandas as pd
from ml.preprocessing.cleaner import clean_and_sort_transactions
from ml.preprocessing.splitter import chronological_split

def main():
    df_raw = pd.read_parquet('data/processed/ibm_aml/transactions.parquet')
    df_clean = clean_and_sort_transactions(df_raw, sort_chronological=True, apply_fx=True)
    
    total_usd_all = df_clean['amount_usd'].sum()
    train_df, val_df, test_df, summaries = chronological_split(df_clean)
    
    train_usd = train_df['amount_usd'].sum()
    val_usd = val_df['amount_usd'].sum()
    test_usd = test_df['amount_usd'].sum()
    oos_usd = val_usd + test_usd
    
    fraud_txns = df_clean[df_clean['is_fraud'] == 1]
    print(f"Total is_fraud=1 transactions: {len(fraud_txns)}")
    print(f"Sum of is_fraud=1 amount_usd: ${fraud_txns['amount_usd'].sum():,.2f}")
    
    with open('data/processed/pipeline_outputs_v2/prism_alerts.json', 'r', encoding='utf-8') as f:
        alerts = json.load(f)
        
    t1_alerts = [a for a in alerts if a.get('tier') == 1]
    print(f"Sum of Tier 1 alerts total_flow: ${sum(a['total_flow'] for a in t1_alerts):,.2f}")
    
    t1_rule = [a for a in t1_alerts if a.get('source') == 'rule']
    print(f"Sum of Tier 1 rule alerts total_flow: ${sum(a['total_flow'] for a in t1_rule):,.2f}")
    
    # What was the code in Stage 2 backend that computed total_alert_volume?
    # Let's check git show 070f917 backend/app/api/endpoints.py or data_store.py
    
if __name__ == '__main__':
    main()

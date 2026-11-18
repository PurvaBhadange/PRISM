import pandas as pd
import numpy as np
import json
import os

print("--- PROFILING PRISM DATASETS ---")

# 1. Load CSV and Parquet
csv_path = "PRISM/data/processed/ibm_aml/transactions.csv"
parquet_path = "PRISM/data/processed/ibm_aml/transactions.parquet"

df_csv = pd.read_csv(csv_path)
df_pq = pd.read_parquet(parquet_path)

print(f"CSV Rows: {len(df_csv)}, Columns: {len(df_csv.columns)}")
print(f"Parquet Rows: {len(df_pq)}, Columns: {len(df_pq.columns)}")

# Consistency comparison
print("\n--- CSV vs Parquet Consistency ---")
print(f"Columns match: {list(df_csv.columns) == list(df_pq.columns)}")
print("CSV dtypes vs Parquet dtypes:")
for col in df_csv.columns:
    print(f"  {col}: CSV={df_csv[col].dtype}, Parquet={df_pq[col].dtype}")

# Check value equality
discrepancies = {}
for col in df_csv.columns:
    if col == "amount":
        diff = np.max(np.abs(df_csv[col].to_numpy() - df_pq[col].to_numpy()))
        discrepancies[col] = f"Max float diff: {diff}"
    else:
        # compare string representations or exact
        mismatches = (df_csv[col].astype(str) != df_pq[col].astype(str)).sum()
        discrepancies[col] = f"Mismatches: {mismatches}"
print("\nValue equality summary:")
for k, v in discrepancies.items():
    print(f"  {k}: {v}")

# 2. Missing values and duplicates
print("\n--- Missing Values & Duplicates ---")
missing_csv = df_csv.isnull().sum()
print("Missing values in CSV:")
print(missing_csv)
print(f"Exact duplicate rows: {df_csv.duplicated().sum()}")
print(f"Duplicate transaction_ids: {df_csv['transaction_id'].duplicated().sum()}")

# 3. Target label distribution
print("\n--- Target Label Distribution ('is_fraud') ---")
label_counts = df_csv["is_fraud"].value_counts(dropna=False)
label_pct = df_csv["is_fraud"].value_counts(normalize=True) * 100
print("Counts:\n", label_counts)
print("Percentage:\n", label_pct)

# 4. Pattern and Case ID analysis (Leakage check)
print("\n--- Fraud Pattern & Case ID Columns ---")
print("fraud_pattern counts:\n", df_csv["fraud_pattern"].value_counts(dropna=False))
print("fraud_case_id counts:\n", df_csv["fraud_case_id"].value_counts(dropna=False).head(10))
print("Cross-tab of is_fraud vs fraud_pattern:")
print(pd.crosstab(df_csv["is_fraud"], df_csv["fraud_pattern"]))
print("Cross-tab of is_fraud vs fraud_case_id is not empty:")
print(pd.crosstab(df_csv["is_fraud"], df_csv["fraud_case_id"] != ""))

# 5. Categorical column distributions
print("\n--- Categorical Columns Distributions ---")
cats = ["sender_type", "receiver_type", "currency", "transaction_type", "channel", "purpose_code", "sender_branch", "receiver_branch"]
for col in cats:
    print(f"\nValue counts for '{col}' (Top 10):")
    print(df_csv[col].value_counts().head(10))
    print(f"Unique count: {df_csv[col].nunique()}")

# 6. Entity analysis
print("\n--- Entity / Counterparty Analysis ---")
senders = df_csv["sender_id"].unique()
receivers = df_csv["receiver_id"].unique()
all_accounts = set(senders).union(set(receivers))
print(f"Unique senders: {len(senders)}")
print(f"Unique receivers: {len(receivers)}")
print(f"Total unique accounts: {len(all_accounts)}")

pairs = df_csv.groupby(["sender_id", "receiver_id"]).size()
print(f"Unique directed pairs (edges): {len(pairs)}")
print(f"Single-transaction pairs: {(pairs == 1).sum()} ({(pairs == 1).sum() / len(pairs) * 100:.2f}%)")
print(f"Max transactions on an edge: {pairs.max()}")

activity = pd.concat([df_csv["sender_id"], df_csv["receiver_id"]]).value_counts()
print(f"Account activity percentiles (txns per account):")
print(f"  Min: {activity.min()}")
print(f"  25%: {activity.quantile(0.25)}")
print(f"  50% (Median): {activity.median()}")
print(f"  75%: {activity.quantile(0.75)}")
print(f"  90%: {activity.quantile(0.90)}")
print(f"  99%: {activity.quantile(0.99)}")
print(f"  Max: {activity.max()}")

# 7. Numerical amount distribution
print("\n--- Amount Distribution ---")
amt = df_csv["amount"]
print(f"Min: {amt.min()}")
print(f"25%: {amt.quantile(0.25):.2f}")
print(f"50% (Median): {amt.median():.2f}")
print(f"75%: {amt.quantile(0.75):.2f}")
print(f"90%: {amt.quantile(0.90):.2f}")
print(f"95%: {amt.quantile(0.95):.2f}")
print(f"99%: {amt.quantile(0.99):.2f}")
print(f"Max: {amt.max():.2f}")
print(f"Mean: {amt.mean():.2f}")
print(f"Std: {amt.std():.2f}")
print(f"Skewness: {amt.skew():.2f}")
print(f"Zero amount count: {(amt == 0).sum()}")
print(f"Negative amount count: {(amt < 0).sum()}")

# 8. Temporal analysis
print("\n--- Temporal Analysis ---")
df_csv["ts_parsed"] = pd.to_datetime(df_csv["timestamp"], errors="coerce")
print(f"Invalid/unparseable timestamps: {df_csv['ts_parsed'].isnull().sum()}")
min_ts = df_csv["ts_parsed"].min()
max_ts = df_csv["ts_parsed"].max()
print(f"Min timestamp: {min_ts}")
print(f"Max timestamp: {max_ts}")
print(f"Date range span: {max_ts - min_ts}")

is_sorted = df_csv["ts_parsed"].is_monotonic_increasing
print(f"Is dataset chronologically sorted in CSV: {is_sorted}")

# Sort check and distribution by month
df_sorted = df_csv.sort_values("ts_parsed").reset_index(drop=True)
monthly_counts = df_sorted.set_index("ts_parsed").resample("ME").size()
print("\nMonthly transaction counts:")
print(monthly_counts)

monthly_fraud = df_sorted.set_index("ts_parsed")["is_fraud"].resample("ME").sum()
print("\nMonthly fraud counts:")
print(monthly_fraud)

print("\n--- PROFILING COMPLETED ---")

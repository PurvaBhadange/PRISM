# PRISM — Model Evaluation & Explainability Report

> **Document Type:** Model Evaluation, Benchmark Comparison & Explainability Audit  
> **Status:** COMPLETED & EMPIRICALLY VERIFIED  
> **Benchmark Dataset:** 100,000 IBM AML Transaction Sample (`PRISM/data/processed/ibm_aml/`)  
> **Primary Evaluation Metric:** Area Under the Precision-Recall Curve (AUPRC)  
> **Target Decision Objective:** F2 Score ($\beta=2.0$, Recall weighted over Precision)  
> **Last Updated:** 2026-11-15  

---

## 1. Executive Summary

In Phase 2, PRISM trained and evaluated four machine learning models across strictly separated chronological partitions (Train: 70%, Validation: 15%, Test: 15%). 

- **Selected Champion Model:** **XGBoost (Unweighted)**
- **Optimal F2 Decision Threshold:** **0.0109** (scanned on Validation Precision-Recall curve)
- **Held-Out Test Set Performance:**
  - **AUPRC:** **0.3458** (against a random-guess baseline of $0.1018$, representing a $>3.3\times$ lift)
  - **Recall ($F_2$ Optimized):** **88.40%** (detecting 1,319 out of 1,492 true laundering relationships)
  - **Precision:** **20.74%**
  - **F2 Score:** **0.5350**
  - **ROC-AUC:** **0.7993**
  - **Confusion Matrix on Test Partition:** True Positives = 1,319 | False Positives = 5,041 | True Negatives = 8,127 | False Negatives = 173

---

## 2. Comprehensive Model Benchmarking & Metric Disaggregation

In financial crime detection, performance must be evaluated at two distinct operational tiers:
1. **Edge-Level Evaluation**: Aggregated counterparty relationships $(u \to v)$ scored during batch surveillance cycles.
2. **Transaction-Level Evaluation (Derived Broadcast Estimates)**: Underlying raw financial transfer events mapped from edge risk scores.

### 2.0 Mapping Edge Predictions to Transactions & Validation Integrity
- **Mapping Mechanism**: The champion XGBoost model is trained and evaluated at the counterparty edge level $(u \to v)$. For evaluation on underlying transactions, the edge prediction $\hat{p}(u \to v)$ is broadcast to all individual transactions occurring between $u$ and $v$ within the respective temporal partition.
- **Independence & Evaluation Integrity**:
  1. **Partition Disjointness**: No transaction appears in multiple evaluation partitions. Every transaction belongs strictly to Train (index 0–69,999), Validation (index 70,000–84,999), or Test (index 85,000–99,999).
  2. **Zero Label Leakage**: Test split labels were completely held out and never used for training or threshold tuning. Threshold $0.0109$ was selected solely on the Validation PR curve.
  3. **Strict Separation of Units**: Confusion matrices and rates are evaluated on discrete units: Edge-Level ($N=14,660$) and Transaction-Level ($N=15,000$).
  4. **Methodological Caveat**: Transaction-level metrics represent **derived broadcast estimates from batch edge surveillance**, not an independent real-time point-in-time transaction interception classifier. All transactions on a flagged edge share the same predicted probability.

### 2.1 Validation Partition Performance ($N=15,000$ txns, $14,558$ edges)

Threshold tuned to $0.0109$ to optimize $F_2$ score ($\beta=2.0$):

| Operational Metric | Edge-Level Evaluation (14,558 edges) | Transaction-Level Evaluation (15,000 txns) |
|---|---|---|
| **Total Samples** | 14,558 | 15,000 |
| **Actual Positives (Fraud)** | 728 (5.00%) | 736 (4.91%) |
| **Actual Negatives (Legitimate)**| 13,830 (95.00%) | 14,264 (95.09%) |
| **True Positives (TP)** | 609 | 563 |
| **False Positives (FP)** | 4,591 | 4,644 |
| **True Negatives (TN)** | 9,239 | 9,620 |
| **False Negatives (FN)** | 119 | 173 |
| **Predicted Positives (Alerts)** | 5,200 | 5,207 |
| **Alert Rate** | **35.72%** | **34.71%** |
| **Recall (Sensitivity)** | **83.65%** | **76.49%** |
| **Precision** | **11.71%** | **10.81%** |
| **F1 Score** | **0.2055** | **0.1895** |
| **F2 Score** | **0.3754** | **0.3454** |
| **AUPRC** | **0.3342** | **0.3071** |
| **ROC-AUC** | **0.8159** | **0.7861** |
| **False Positive Rate (FPR)** | **33.20%** ($\frac{4,591}{13,830}$) | **32.56%** ($\frac{4,644}{14,264}$) |
| **False Discovery Rate (FDR)** | **88.29%** ($\frac{4,591}{5,200}$) | **89.19%** ($\frac{4,644}{5,207}$) |

---

## 3. Held-Out Test Partition Performance ($N=15,000$ txns, $14,660$ edges)

The champion model (`XGBoost_Unweighted`) was locked and evaluated on the untouched Held-Out Test Set at the validation-calibrated threshold $0.0109$:

| Operational Metric | Edge-Level Evaluation (14,660 edges) | Transaction-Level Evaluation (15,000 txns) |
|---|---|---|
| **Total Samples** | 14,660 | 15,000 |
| **Actual Positives (Fraud)** | 1,492 (10.18%) | 1,540 (10.27%) |
| **Actual Negatives (Legitimate)**| 13,168 (89.82%) | 13,460 (89.73%) |
| **True Positives (TP)** | 1,319 | 1,203 |
| **False Positives (FP)** | 5,041 | 5,144 |
| **True Negatives (TN)** | 8,127 | 8,316 |
| **False Negatives (FN)** | 173 | 337 |
| **Predicted Positives (Alerts)** | 6,360 | 6,347 |
| **Alert Rate** | **43.38%** | **42.31%** |
| **Recall (Sensitivity)** | **88.40%** | **78.12%** |
| **Precision** | **20.74%** | **18.95%** |
| **F1 Score** | **0.3360** | **0.3051** |
| **F2 Score** | **0.5350** | **0.4809** |
| **AUPRC** | **0.3458** | **0.2999** |
| **ROC-AUC** | **0.7993** | **0.7558** |
| **False Positive Rate (FPR)** | **38.28%** ($\frac{5,041}{13,168}$) | **38.22%** ($\frac{5,144}{13,460}$) |
| **False Discovery Rate (FDR)** | **79.26%** ($\frac{5,041}{6,360}$) | **81.05%** ($\frac{5,144}{6,347}$) |

```text
Confusion Matrix (Test Edge-Level at Threshold = 0.0109):
====================================================
                  Predicted Negative    Predicted Positive
Actual Negative         8,127                 5,041 (FP)
Actual Positive           173 (FN)            1,319 (TP)
====================================================
Total Test Edges: 14,660 | True Fraud Edges: 1,492 | Detected: 1,319 (88.40% Recall)
```

### 3.1 Statistical Clarifications: False Discovery Rate vs. False Positive Rate
- **False Discovery Rate (FDR)**: $\text{FDR} = \frac{\text{FP}}{\text{TP} + \text{FP}} = 1 - \text{Precision}$. On the test set, FDR is **79.26%** for edges and **81.05%** for transactions. The previously reported **86.6%** figure represented the FDR across the entire 100k full-dataset edge pool ($32,423 / 37,419$).
- **False Positive Rate (FPR)**: $\text{FPR} = \frac{\text{FP}}{\text{FP} + \text{TN}}$. It measures the fraction of innocent transactions incorrectly escalated. On the test set, FPR is **38.28%** (edges) and **38.22%** (transactions). Calling 86.6% an "FPR" was a statistical misnomer; it was the False Discovery Rate.

### 3.2 Operational Surveillance vs. Held-Out Evaluation Scope
- **`prism_alerts.json` (37,627 alerts)**: Represents a historical portfolio surveillance back-test across the **entire 100,000 transaction dataset** (`df_clean`), including Train, Validation, and Test partitions.
- This artifact is designed for downstream graph clustering, serial syndicate recurrence tracking, and UI investigation feeds. It must **not** be confused with held-out test evaluation, which is strictly restricted to the 15,000 held-out test transactions shown in Section 3.

---

## 4. SHAP Feature Explainability Audit

TreeSHAP (`shap.TreeExplainer`) was fitted on the champion model using a background sample from `X_train`. The global feature importance rankings demonstrate which features drive risk classifications across the benchmark:

| Rank | Feature Name | Mean Absolute SHAP Value | Analytical Influence on Laundering Prediction |
|---|---|---|---|
| **1** | `upi_share` | **1.3848** | Decisive indicator: High velocity of instant payment rails strongly separates automated laundering flows from standard commercial batch transfers. |
| **2** | `sender_log_out_strength` | **1.0820** | Heavy outgoing cumulative transaction volume is the primary driver of pass-through and layering mule behavior. |
| **3** | `log_min_amount` | **0.4138** | Minimum transaction floor: laundering rings maintain structured floors to maximize throughput without triggering flat thresholds. |
| **4** | `high_value_rail_share` | **0.3641** | High concentration of Wire / RTGS transactions flags high-stakes offshore and domestic wholesale laundering. |
| **5** | `log_avg_amount` | **0.3228** | Average transfer volume contextualizes retail versus commercial fund velocities. |
| **6** | `sender_out_degree` | **0.3218** | Fan-out fan-in smurfing typology: senders distributing to many distinct counterparties. |
| **7** | `weekend_ratio` | **0.3192** | Off-hour processing: transfers heavily concentrated on weekends when compliance teams operate on reduced staffing. |
| **8** | `same_branch` | **0.2423** | Localized collusion: counterparties opening accounts within identical branches to exploit weak branch-level oversight. |
| **9** | `receiver_log_in_strength` | **0.1607** | Cumulative incoming volume to aggregator / collector nodes. |
| **10** | `sender_in_degree` | **0.1303** | Upstream supplier count in layered money movement. |

### 4.1 Statistical Interpretation vs. Criminological Claims
A critical scientific boundary must be maintained when interpreting TreeSHAP values:
- **What SHAP Measures**: SHAP values measure the mathematical sensitivity and feature attribution of the *trained XGBoost model on this specific benchmark dataset*. For example, `upi_share` being the top driver ($1.3848$) means that in the synthetic/sampled IBM AML distribution, laundering cases were predominantly injected across instant payment rails.
- **What SHAP Does NOT Prove**: It does *not* prove that real-world criminal syndicates universally favor UPI over Swift, cash, or wire transfers. Practitioners must never conflate statistical feature leverage on a benchmark dataset with universal criminological truths. Model attributions explain the classifier's internal reasoning, which must be cross-validated against institutional transaction demographics before policy implementation.

---

## 5. Artifact Verification & Cryptographic Integrity

All model artifacts have been cryptographically verified on disk:
- **Champion Model Bundle**: `PRISM/data/models/prism_best_model.pkl` (322.9 KB)
  - **SHA-256 Hash**: `d4512bdfeff2fffab937e8f49cbf46bcee8b27fb91dff53fcb89a2b480ee2148`
- **Evaluation Metrics JSON**: `PRISM/data/models/prism_best_model_metrics.json`
  - **SHA-256 Hash**: `acaf123cb6c8c5fbcd74779f5d18cbcc07064ed23aa67b077ef6657b9a9021a0`
- **Pipeline Summary JSON**: `PRISM/data/processed/pipeline_outputs/pipeline_summary.json`
  - **SHA-256 Hash**: Generated per run across the 37,627 alerts, 25,099 incidents, and 100% discrete recurrence windows.
- **Model Freezing Guarantee**: The champion XGBoost model has remained completely untouched and frozen since initial training. No retraining, feature alteration, or hyperparameter modification has occurred.

# PRISM — Machine Learning Pipeline Architecture

> **Document Type:** Machine Learning Engineering Specification & Operational Guide  
> **Status:** IMPLEMENTED & EMPIRICALLY VERIFIED  
> **Target Subsystem:** PRISM Core ML (`PRISM/ml/`)  
> **Last Updated:** 2026-11-15  

---

## 1. High-Level Pipeline Architecture

PRISM's Machine Learning Pipeline is an independently developed, time-aware surveillance engine designed to detect illicit money laundering relationships across counterparty transaction networks.

```mermaid
flowchart TD
    A["Raw Transactions (Parquet/CSV)"] --> B["Preprocessing & Cleaner\n(ml/preprocessing/cleaner.py)"]
    B --> C["Currency Normalization to USD\n(ml/preprocessing/currency.py)"]
    C --> D["Zero-Variance & Leakage Quarantine\n(Drop fraud_pattern, fraud_case_id)"]
    D --> E["Chronological Split (70/15/15)\n(ml/preprocessing/splitter.py)"]
    
    E --> F["Train Partition\n(70k txns, Days 1-7)"]
    E --> G["Validation Partition\n(15k txns, Days 7-9)"]
    E --> H["Test Partition\n(15k txns, Days 9-18)"]
    
    F --> I["GraphContext Builder\n(Strictly Train Graph)"]
    I --> J["Feature Extraction (30 Features)\n(ml/features/extractor.py)"]
    
    J --> K["Train Set: X_train (64,261 x 30)"]
    G --> L["Val Set: X_val (14,558 x 30)"]
    H --> M["Test Set: X_test (14,660 x 30)"]
    
    K --> N["Model Training Suite\n(LR, RF, XGBoost Unweighted, XGBoost Cost-Sensitive)"]
    N --> O["Validation Evaluation & F2 Threshold Scan\n(ml/evaluation/threshold.py)"]
    O --> P["Model Selection (Champion: XGBoost_Unweighted)"]
    P --> Q["Held-Out Test Set Evaluation\n(AUPRC: 0.3458, Recall: 88.40%, F2: 0.5350)"]
    P --> R["SHAP TreeExplainer\n(ml/explainability/shap_explainer.py)"]
    
    Q --> S["Phase 3 Fraud Intelligence Layer\n(Alerts, Tiers, Incidents, Recurrence)"]
    R --> S
```

---

## 2. Ingestion and Preprocessing

The preprocessing module preserves raw input records while applying four essential transformations:
1. **Currency Normalization**: Converts all non-USD amounts to USD using static conversion factors from the reference configuration (`FX_USD`). Warns when unsupported currency codes are encountered and falls back to a 1.0 parity rate.
2. **Zero-Variance Column Pruning**: Automatically drops columns with zero variance across the dataset (`purpose_code`, `sender_product`, `receiver_product`) to prevent matrix singularity and eliminate redundant inputs.
3. **Target Leakage Quarantine**: Permanently quarantines `fraud_pattern` and `fraud_case_id`. As proven in empirical audits, both columns have a 100% 1-to-1 correlation with the label `is_fraud` and represent ground-truth contamination.
4. **Chronological Sorting**: Enforces monotonic ascending sorting by transaction timestamp (`pd.to_datetime(timestamp)`).

---

## 3. Cross-Partition Leakage-Isolated Chronological Partitioning

PRISM rejects random and stratified k-fold cross-validation for transaction risk scoring, as random partitioning leaks future counterparty relationships and graph topological structures into the training weights.

### Partition Boundaries & Empirical Distribution:
| Split | Transactions | Date Range (Actual Days) | Fraud Txns | Fraud Prevalence | Edge Count | Fraud Edges |
|---|---|---|---|---|---|---|
| **Train** | 70,000 (70%) | 2022-09-01 00:00:00 to 2022-09-07 16:43:00 (Days 1–7.7) | 2,901 | 4.14% | 64,261 | 2,776 (4.32%) |
| **Validation** | 15,000 (15%) | 2022-09-07 16:44:00 to 2022-09-09 04:41:00 (Days 7.7–9.2) | 736 | 4.91% | 14,558 | 728 (5.00%) |
| **Held-Out Test** | 15,000 (15%) | 2022-09-09 04:41:00 to 2022-09-18 16:18:00 (Days 9.2–17.6) | 1,540 | 10.27% | 14,660 | 1,492 (10.18%) |

**Disjointness & Coverage Guarantee:**
- Overlap between partitions: Exactly 0 transactions (`len(T_train ∩ T_val) = 0`, `len(T_val ∩ T_test) = 0`, `len(T_train ∩ T_test) = 0`).
- Total transactions accounted for: Exactly 100,000 (100.00%).
- Partition Nature: **Transaction-Order Chronological**. Because the dataset contains 6 legitimate transactions sharing the identical timestamp `2022-09-09 04:41:00`, the index-based partition assigns 5 to Validation (rows 84,995–84,999) and 1 to Test (row 85,000). The boundary satisfies weak monotonicity ($\max(t_{\text{val}}) \le \min(t_{\text{test}})$) without label or counterparty leakage (all 6 transactions are non-fraudulent, and the counterparties on row 85,000 share zero nodes with the validation slice). Strict timestamp-snapped boundary adjustment (moving row 85,000 into Validation to yield 15,001 and 14,999 rows) is documented for future phase execution.

### 3.1 Architectural Clarification: Batch Edge Surveillance vs. Real-Time Interception
The baseline feature extractor operates at the **Counterparty Edge Level**:
- For each unique directed pair $(u \to v)$ observed within an observation window (e.g. Test window, Days 9.2–17.6), features summarize the relationship over that entire partition.
- **Across Partitions**: Strict chronological separation is enforced. The Test partition never accesses future transactions beyond Day 17.6, and graph structural metrics are strictly computed on the Training partition.
- **Within Partition (Point-in-Time Nuance)**: Because edge features (`total_amt`, `avg_amt`, `txn_count`, `time_span_hours`, `channel_diversity`) aggregate all transactions for that pair across the partition window, this model represents **Periodic Relationship Monitoring** (e.g., daily/weekly batch triage), rather than **Instantaneous Sub-Millisecond Event Interception**. For instantaneous real-time event scoring, features must be computed over sliding historical windows ($t < t_{\text{event}}$), which will be implemented in the Phase 4 streaming pipeline.

**Key Observation:** Fraud concentration naturally increases in the latter half of the benchmark dataset (10.27% in Test vs 4.14% in Train). Chronological validation accurately reflects real-world surveillance scenarios where sudden fraud outbreaks occur in future unseen operational periods.

---

## 4. Graph Structural Context Extraction

To completely prevent look-ahead bias:
- The `GraphContext` is constructed **strictly from the 70,000 transactions in the Training partition**.
- Node in-degrees, out-degrees, log-in-strengths, log-out-strengths, and Strongly Connected Components (SCC $\ge 3$) are precomputed on this training graph.
- When extracting features for Validation, Test, or runtime production transactions, nodes look up their historical context from this training context. Unseen nodes receive clean defaults (degree = 0, strength = 0, in_scc_3plus = 0).

---

## 5. Model Architecture & Training

PRISM compares four distinct models to establish rigorous baselines:
1. **Logistic Regression**: Linear baseline with `StandardScaler` fitted on `X_train` only.
2. **Random Forest**: Non-linear bagging ensemble (`n_estimators=100`, `max_depth=8`).
3. **XGBoost (Unweighted)**: Gradient boosted decision trees (`n_estimators=200`, `max_depth=4`, `learning_rate=0.1`, `scale_pos_weight=1.0`).
4. **XGBoost (Cost-Sensitive)**: Gradient boosted decision trees with `scale_pos_weight` dynamically derived from `y_train`:
   $$\text{scale\_pos\_weight} = \frac{N_{\text{train\_neg}}}{N_{\text{train\_pos}}} = \frac{64,261 - 2,776}{2,776} = 22.1488$$

---

## 6. Threshold Optimization Strategy ($F_2$)

Rather than adopting an arbitrary threshold of 0.50, PRISM optimizes the decision boundary to maximize the $F_2$ score on the validation set.
In anti-money laundering, a False Negative (missing a laundering ring) has catastrophic legal and regulatory consequences, whereas a False Positive (alerting an analyst to review a legitimate transaction) costs negligible analyst time.

$$\beta = 2.0 \implies F_2 = \frac{(1 + 2^2) \cdot \text{Precision} \cdot \text{Recall}}{2^2 \cdot \text{Precision} + \text{Recall}} = \frac{5 \cdot P \cdot R}{4P + R}$$

---

## 7. Model Serialization & Bundle Contract

Trained models are packaged into self-contained bundles stored at `PRISM/data/models/prism_best_model.pkl`:
- `model`: Trained estimator (`XGBClassifier`).
- `feature_names`: Exact list and order of 30 feature columns.
- `background_sample`: 100-sample k-means or random background matrix for TreeSHAP.
- `metrics`: Exact validation and test performance metrics.

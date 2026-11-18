# PRISM — Feature Dictionary

> **Document Type:** Machine Learning Feature Engineering Specification  
> **Status:** IMPLEMENTED & VERIFIED  
> **Target Subsystem:** `PRISM/ml/features/extractor.py`  
> **Total Features:** 30 Baseline Features  
> **Last Updated:** 2026-11-15  

---

## 1. Overview & Baseline Reproducibility

PRISM reproduces the complete 30-feature baseline established in the reference architecture (`reference/RUDRA`), organized into 4 distinct analytical groups. Every feature is computed per directed counterparty edge $(u \to v)$ using only historical context available at decision time.

---

## 2. Category 1: Transaction Amount Features (5 Features)

| Feature Name | Type | Formula / Definition | Analytical Rationale |
|---|---|---|---|
| `log_total_amount` | Float | $\log(1 + \sum \text{amount\_usd})$ | Captures total fund volume exchanged between counterparty pair; log-transformed to dampen extreme skewness. |
| `log_avg_amount` | Float | $\log(1 + \text{mean}(\text{amount\_usd}))$ | Captures typical transfer size; distinguishes small retail transfers from corporate wholesale flows. |
| `log_max_amount` | Float | $\log(1 + \max(\text{amount\_usd}))$ | Highlights outlier transactions and sudden capital spikes. |
| `log_min_amount` | Float | $\log(1 + \min(\text{amount\_usd}))$ | Detects probing / micro-testing transfers preceding large money movements. |
| `amount_cv` | Float | $\frac{\sigma(\text{amount\_usd})}{\max(\mu(\text{amount\_usd}), 1.0)}$ | Coefficient of variation. Low CV on high volume indicates automated or structured batch disbursements. |

---

## 3. Category 2: Temporal and Velocity Features (3 Features)

| Feature Name | Type | Formula / Definition | Analytical Rationale |
|---|---|---|---|
| `time_span_hours` | Float | $\frac{\text{ts}_{\max} - \text{ts}_{\min}}{3600.0}$ | Total duration of the counterparty relationship in hours. Short spans with high volume indicate burst layering. |
| `night_ratio` | Float | $\frac{\sum \mathbb{I}(\text{hour} < 6 \lor \text{hour} \ge 22)}{\text{count}}$ | Fraction of transactions executed outside normal banking hours (10:00 PM – 6:00 AM). |
| `weekend_ratio` | Float | $\frac{\sum \mathbb{I}(\text{weekday} \ge 5)}{\text{count}}$ | Fraction of transactions executed on Saturdays or Sundays. |

---

## 4. Category 3: Account Activity & Graph Context Features (9 Features)

All degree and strength metrics are precomputed strictly on the training partition to prevent look-ahead bias.

| Feature Name | Type | Formula / Definition | Analytical Rationale |
|---|---|---|---|
| `txn_count` | Integer | $\text{count}(\text{transactions})$ | Total frequency of payments between sender $u$ and receiver $v$. |
| `sender_in_degree` | Integer | $| \{w : w \to u\} |$ | In-degree of sender account in historical graph context. |
| `sender_out_degree` | Integer | $| \{w : u \to w\} |$ | Out-degree of sender account; high out-degree indicates a distribution hub or smurfing master. |
| `sender_log_in_strength` | Float | $\log(1 + \sum_{w \to u} \text{amount\_usd})$ | Total historical incoming volume to sender. |
| `sender_log_out_strength` | Float | $\log(1 + \sum_{u \to w} \text{amount\_usd})$ | Total historical outgoing volume from sender. Top SHAP global driver. |
| `receiver_in_degree` | Integer | $| \{w : w \to v\} |$ | In-degree of receiver; high in-degree indicates an aggregator, money mule, or exchange wallet. |
| `receiver_out_degree` | Integer | $| \{w : v \to w\} |$ | Out-degree of receiver. |
| `receiver_log_in_strength` | Float | $\log(1 + \sum_{w \to v} \text{amount\_usd})$ | Total historical incoming volume to receiver. |
| `receiver_log_out_strength` | Float | $\log(1 + \sum_{v \to w} \text{amount\_usd})$ | Total historical outgoing volume from receiver. |

---

## 5. Category 4: Relationship & Typology Features (13 Features)

| Feature Name | Type | Formula / Definition | Analytical Rationale |
|---|---|---|---|
| `sender_is_individual` | Binary (0/1) | $\mathbb{I}(\text{sender\_type} == \text{"Individual"})$ | Individual entity indicator for sender. |
| `sender_is_business` | Binary (0/1) | $\mathbb{I}(\text{sender\_type} == \text{"Business"})$ | Corporate / commercial entity indicator for sender. |
| `sender_is_shell` | Binary (0/1) | $\mathbb{I}(\text{sender\_type} == \text{"Shell"})$ | Shell company indicator for sender (high flow imbalance with negligible dwell time). |
| `receiver_is_individual` | Binary (0/1) | $\mathbb{I}(\text{receiver\_type} == \text{"Individual"})$ | Individual entity indicator for receiver. |
| `receiver_is_business` | Binary (0/1) | $\mathbb{I}(\text{receiver\_type} == \text{"Business"})$ | Corporate entity indicator for receiver. |
| `receiver_is_shell` | Binary (0/1) | $\mathbb{I}(\text{receiver\_type} == \text{"Shell"})$ | Shell company indicator for receiver. |
| `same_branch` | Binary (0/1) | $\mathbb{I}(\text{branch}_u == \text{branch}_v \land \text{branch}_u \ne \text{""})$ | Counterparties belong to identical bank branch. High importance for local mule networks. |
| `in_scc_3plus` | Binary (0/1) | $\mathbb{I}(u, v \in \text{SCC} \land |\text{SCC}| \ge 3)$ | Counterparties participate in a strongly connected cycle of size $\ge 3$. |
| `channel_diversity` | Integer | $|\text{unique}(\text{channels})|$ | Number of distinct channels used (Branch, Online, ATM, Mobile). Laundering syndicates often exploit multiple channels. |
| `rail_diversity` | Integer | $|\text{unique}(\text{transaction\_types})|$ | Number of distinct payment rails used (ACH, Wire, UPI, NEFT). |
| `high_value_rail_share` | Float | $\frac{\sum \mathbb{I}(\text{rail} \in \{\text{Wire, RTGS}\})}{\text{count}}$ | Fraction of transfers moving through high-value settlement rails. |
| `upi_share` | Float | $\frac{\sum \mathbb{I}(\text{rail} == \text{"UPI"})}{\text{count}}$ | Fraction of transfers moving through real-time instant payment rails. Highest global SHAP driver. |
| `near_threshold_score` | Float | $\max(0, 1 - \frac{|\mu - 9500|}{9500}) \cdot \mathbb{I}(\mu < 11000)$ | Structuring proximity score. Peaks at $1.0$ exactly at $\$9,500$ (just below the $\$10,000$ CTR threshold). |

---

## 6. Mathematical Ordering Guarantee

The feature matrix $X$ is guaranteed to have columns ordered strictly according to `BASELINE_FEATURE_COLUMNS` defined in `ml/features/extractor.py`. This strict column index alignment ensures complete compatibility between model training, SHAP tree explainers, and inference serialization bundles.

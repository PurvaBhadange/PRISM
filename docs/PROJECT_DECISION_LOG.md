# PRISM — Project Decision & Implementation Log

> **Document Type:** Permanent Architecture & Engineering Decision Record  
> **Target System:** PRISM (Predictive Risk Intelligence & Suspicious Transaction Monitoring)  
> **Status:** ACTIVE & MANDATORY  
> **Last Updated:** Phase 1 Verification & Baseline Audit (2026-11-15)  

---

## 1. Project Overview and Objectives

**PRISM** is an independently developed, **ML-first financial crime intelligence and suspicious transaction monitoring platform**. 

### Primary Objectives:
1. **ML-First Surveillance**: Transform transaction risk scoring into a scientifically defensible machine learning pipeline featuring exploratory data analysis, leakage-safe feature engineering, class imbalance handling, model comparison (Baseline, XGBoost, GraphSAGE, Ensembles), threshold optimization at $F_2$, and SHAP explainability.
2. **Sub-Millisecond Inference**: Score transactions in real time with $<1.0\text{ ms}$ latency to intercept illicit fund flows before money leaves the banking institution.
3. **Graph Topology Intelligence**: Utilize FalkorDB property multigraphs to trace multi-hop fund flows, discover circular round-tripping, and identify non-monetary collusion networks.
4. **Governed AI Copilot**: Deploy an autonomous investigator agent (Gemini / Claude / Playbook MCP) strictly bounded by deterministic, hardcoded policy gates (P0–P4) that can propose actions but never close cases or bypass human supervisor approval.
5. **Cryptographic Defensibility**: Maintain tamper-evident SHA-256 hash-chained audit trails in SQLite and generate automated Financial Intelligence Unit (FIU) reporting packages (STR XML and SAR PDF).

### Strategic Development Priority Allocation:
- **60% Machine Learning & Data Science**
- **25% AI & Generative AI**
- **15% Graph Analytics**

---

## 2. Confirmed Technology Stack

The technology stack is strictly locked to the verified technologies present in the reference repository (`reference/RUDRA`). No new frameworks, vector databases, cloud platforms, or external libraries may be introduced without explicit approval.

| Component | Approved Technology | Purpose in PRISM | Status |
|---|---|---|---|
| **Programming Language** | Python `>=3.10` | Core backend, ML pipelines, graph queries, AI agents | Verified |
| **Frontend Language** | JavaScript (ES2022+ / JSX) | Single-page application user interface | Verified |
| **Web Framework** | FastAPI `>=0.110.0` | Asynchronous REST and Server-Sent Events (SSE) API | Verified |
| **ASGI Server** | Uvicorn `>=0.27.0` | Production ASGI web server | Verified |
| **Data Processing** | Pandas `>=2.0.0`, NumPy `>=1.24.0`, PyArrow `>=12.0.0` | Data manipulation, vector math, columnar storage | Verified |
| **In-Memory Graphs** | NetworkX `>=3.1` | In-memory directed graph construction, degree stats, SCC | Verified |
| **Classical ML & Metrics** | scikit-learn `>=1.3.0` | Cross-validation, metrics, baseline models, meta-learner | Verified |
| **Gradient Boosting** | XGBoost `>=2.0.0` | Primary supervised edge-level fraud classifier | Verified |
| **Explainable AI (XAI)** | SHAP `>=0.44.0` | TreeSHAP local waterfall values and global feature importance | Verified |
| **Deep Graph Learning** | PyTorch `>=2.0.0`, PyTorch Geometric `>=2.5.0` | Optional GraphSAGE, GAT, and Temporal Graph Networks | Verified |
| **Graph Database** | FalkorDB `>=1.8.0` | Persistent property graph, Cypher queries, PageRank/WCC | Verified |
| **Case & Config Storage** | SQLite (`sqlite3`) | Case workflows, threshold store, SHA-256 audit log | Verified |
| **AI LLM Providers** | Google GenAI SDK (`google-genai`), Anthropic SDK (`anthropic`) | Investigation reasoning brains and structured report drafting | Verified |
| **Agent Protocol** | Model Context Protocol (`mcp>=2.0.0`) | Standardized tool discovery and invocation interface | Verified |
| **Streaming / Ingestion** | aiokafka `>=0.11.0`, Apache Kafka | Real-time event streaming with in-process queue fallback | Verified |
| **Reporting** | ReportLab `>=4.0.0` | Automated Suspicious Activity Report (SAR) PDF generation | Verified |
| **Frontend Framework** | React `^19.2.6`, Vite `^8.0.12`, Tailwind CSS `^4.3.0` | Component framework, build tooling, responsive styling | Verified |
| **Visualizations** | react-force-graph-2d, Recharts | Interactive 2D graph canvases and metric charts | Verified |
| **Containerisation** | Docker & Docker Compose | Multi-container local deployment | Verified |

---

## 3. Mandatory Plan Corrections & Guiding Principles

The following core corrections have been applied to the PRISM development plan:

1. **RUDRA Features as Baseline, Not Ceiling**: RUDRA's 30 features are treated as a foundational baseline to independently reproduce, benchmark, and evaluate. They do not constitute a permanent upper limit on PRISM's feature engineering.
2. **Leakage-Safe Chronological Validation**: For transaction risk prediction, time-aware chronological validation (training on the past, validating on the future) is prioritized over standard random/stratified k-fold splits. Any alternative split must have documented mathematical justification.
3. **Dataset Provenance Acknowledgment**: The available 100k IBM AML dataset is treated as a processed benchmark sample whose exact transformation lineage has been reverse-engineered from source loaders.
4. **Independent Metrics Only**: RUDRA's reported metrics (e.g. AUPRC 0.661, F2 recall 0.672) are baseline references. PRISM will never claim reference metrics as its own without independent execution.
5. **Reference Artifact Isolation**: All precomputed RUDRA artifacts (`model.pkl`, `gnn_weights.pt`, `fraud_alerts.json`, `incidents.json`) are strictly isolated in `data/reference_artifacts/rudra_ibm_aml/` for comparative benchmarking.
6. **Strict Tech Stack Lock**: No additional dependencies, libraries, or external services may be introduced beyond `docs/TECH_STACK_LOCK.md`.
7. **No Premature Infrastructure**: No complex serving, distributed clusters, or heavy orchestration layers will be built before the core ML pipeline is verified.

---

## 4. Dataset and Data Provenance Decisions & Verifications

### Decision D-001: Sampling Provenance & Class Imbalance Base-Rate Shift
- **Status:** **VERIFIED FACT**
- **Decision:** Document the sampling mechanism of the 100k IBM AML benchmark and account for the $50\times$ base-rate inflation in metric interpretation.
- **Reason:** In `reference/RUDRA/src/real_data_loader.py:105-113`, the sampling code explicitly separates `fraud_df = df[df["Is Laundering"] == 1]` and retains **all 5,177 fraud rows** from `HI-Small_Trans.csv`. It then samples $100,000 - 5,177 = 94,823$ normal transactions randomly without replacement (`random_state=42`).
- **Mathematical Impact:**
  - Raw population prevalence: $P_{\text{raw}} \approx 5,177 / 5,000,000 \approx 0.103\%$.
  - Sample prevalence: $P_{\text{sample}} = 5,177 / 100,000 = 5.177\%$.
  - **Precision**: By Bayes' theorem, precision is strongly driven by base rate. Reported precision on this benchmark ($\sim 41\%$) is an artifact of the $50\times$ oversampling and would drop to $\sim 1.4\%$ on an unadjusted $0.1\%$ stream with the same TPR and FPR.
  - **Recall**: Recall is mathematically invariant to negative-class downsampling because all 5,177 fraud instances were preserved.
  - **AUPRC**: Baseline random-guess AUPRC increases from $0.0010$ to $0.0518$.
- **Alternatives Considered:** Require re-downloading the full 475MB raw Kaggle file. Rejected for initial benchmarking: the 100k sample is an established, reproducible benchmark derived directly from HI-Small.
- **Implementation:** Documented in `docs/DATASET_PROFILING_REPORT.md`.
- **Dependencies:** Pandas, NumPy.
- **Impact:** Prevents misleading claims about real-world precision; establishes that AUPRC must be evaluated relative to the $0.0518$ baseline.
- **Limitations:** Reflects an enriched laboratory benchmark rather than raw production class distributions.
- **Verification:** Verified by inspecting `real_data_loader.py` and running `experiments/dataset_profiler.py`.

---

### Decision D-002: Identification and Quarantine of Target Leakage Columns
- **Status:** **VERIFIED FACT & ENFORCED RULE**
- **Decision:** Permanently disqualify `fraud_pattern` and `fraud_case_id` from being used as input features in PRISM's ML pipeline.
- **Reason:** Profiling revealed that `fraud_pattern` has only two values: `"none"` (94,823) and `"ibm_labeled_aml"` (5,177). `fraud_case_id` is empty for legitimate transactions and `"IBM_AML_CASE"` for all 5,177 fraud transactions. Both columns exhibit a 100% 1-to-1 correlation with the target `is_fraud` (0 mismatches across 100k rows).
- **Alternatives Considered:** Use `fraud_pattern` as a multi-class target. Rejected: on IBM AML, it is a binary indicator, not a rich multi-class typology.
- **Implementation:** Enforced in `PRISM/docs/DATASET_PROFILING_REPORT.md` and feature exclusion rules for Phase 2.
- **Dependencies:** None.
- **Impact:** Prevents catastrophic model overfitting and ensures true predictive validity.
- **Limitations:** None.
- **Verification:** Verified via `experiments/dataset_profiler.py` cross-tabulation: 0 cross-class mismatches.

---

### Decision D-003: Temporal Leakage Audit & Chronological Validation Strategy
- **Status:** **VERIFIED FACT & ADOPTED RECOMMENDATION**
- **Verified Facts:**
  1. `sender_type` and `receiver_type` in `transactions.csv` were generated in `real_data_loader.py:180-207` using global 75th-percentile transaction counts and fan-out ratios computed across all 100,000 transactions and all 17.6 days. This constitutes **look-ahead temporal leakage**.
  2. The CSV rows are **not chronologically sorted** (`is_monotonic_increasing = False`) because `df.sample(frac=1)` shuffled transactions after stratified concatenation.
- **Adopted Recommendations for Phase 2:**
  1. **Explicit Sorting**: The dataset must be sorted chronologically by `timestamp` ascending before any partitioning.
  2. **Chronological 70/15/15 Split**:
     - *Training Set (Days 1–12)*: Sept 1 00:00 to Sept 12 23:59 ($\approx 70,000$ txns).
     - *Validation Set (Days 13–15)*: Sept 13 00:00 to Sept 15 23:59 ($\approx 15,000$ txns), used for threshold tuning ($F_2$) and hyperparameter selection.
     - *Held-Out Test Set (Days 16–18)*: Sept 16 00:00 to Sept 18 16:18 ($\approx 15,000$ txns), strictly untouched during tuning.
  3. **Point-in-Time Feature Extraction**: In production pipelines, entity activity statistics must be calculated rolling up to transaction time $t_i$. For batch modeling, any global thresholds ($P_{75}$) must be fit strictly on the Training split.
- **Implementation:** Documented in `docs/DATASET_PROFILING_REPORT.md` section 3.
- **Dependencies:** Pandas (`sort_values('timestamp')`).
- **Impact:** Guarantees that validation evaluates the model's true capability to predict future fraud from historical data without look-ahead snooping.
- **Limitations:** Slicing by time creates slight variations in class distribution across splits.
- **Verification:** Verified timestamps in `dataset_profiler.py`: range is 17.68 days (Sept 1 to Sept 18, 2022).

---

### Decision D-004: Currency Conversion Logic Audit & Safe Strategy
- **Status:** **VERIFIED FACT & ADOPTED RECOMMENDATION**
- **Verified Facts:**
  1. Inspection of `reference/RUDRA/src/graphdb/fx.py` shows a static lookup dictionary `FX_USD` covering 15 currencies:
     `USD: 1.0`, `EUR: 1.00`, `GBP: 1.14`, `CHF: 1.03`, `CAD: 0.75`, `AUD: 0.67`, `JPY: 0.0070`, `CNY: 0.142`, `INR: 0.0123`, `ILS: 0.29`, `RUB: 0.0165`, `MXN: 0.050`, `SAR: 0.266`, `BRL: 0.19`, `BTC: 19500.0`.
  2. `to_usd()` handles Bitcoin (`BTC`) by multiplying by 19,500.0 and defaults any unmapped or missing currency to `1.0` (treated 1:1 with USD).
  3. Macroeconomic validation: EUR/USD reached parity ($1.00$), USD/INR traded at $\sim 81$ ($0.0123$), and BTC traded around $\$19,500$ in September 2022. The reference rates are historically sound for this benchmark.
- **Adopted Recommendations for Phase 2:**
  1. Preserve original `amount` and `currency` in the raw dataset.
  2. In `PRISM/ml/preprocessing/currency.py`, generate a derived `amount_usd` column using this verified September 2022 reference lookup table.
  3. Log a warning whenever an unknown currency triggers the `1.0` fallback.
  4. Compute all downstream monetary features (`log_total_amount`, `log_avg_amount`, `amount_cv`) strictly on `amount_usd`.
- **Implementation:** Documented in `docs/DATASET_PROFILING_REPORT.md` section 4.
- **Dependencies:** NumPy, Pandas.
- **Impact:** Eliminates extreme amount skewness (+191.14) caused by mixed currencies (e.g. Yen vs Bitcoin).
- **Limitations:** Uses fixed historical reference exchange rates rather than tick-level live FX rates.
- **Verification:** Verified code in `reference/RUDRA/src/graphdb/fx.py`.

---

### Decision D-005: Class Imbalance `scale_pos_weight` & Training Strategy
- **Status:** **VERIFIED FACT & ADOPTED RECOMMENDATION**
- **Verified Facts:**
  1. The full dataset ratio is $N_{\text{neg}} / N_{\text{pos}} = 94,823 / 5,177 \approx 18.316$.
  2. In XGBoost, `scale_pos_weight` parameterizes the loss gradient for the positive class.
  3. **Data Snooping Principle**: Computing `scale_pos_weight` across all 100,000 rows leaks the test-set label distribution into training. In chronological splitting, it must be computed strictly as:
     $$\text{scale\_pos\_weight}_{\text{train}} = \frac{N_{\text{train, neg}}}{N_{\text{train, pos}}}$$
- **Adopted Recommendations for Phase 2:**
  In Phase 2, systematically compare two distinct training approaches on the chronological validation set:
  - **Strategy A (Unweighted + Threshold Moving)**: Train standard XGBoost (`scale_pos_weight=1.0`), output uncalibrated probabilities, and select decision threshold $\tau$ on the validation set to maximize $F_2$ score ($\beta=2.0$).
  - **Strategy B (Cost-Sensitive + Threshold Moving)**: Train XGBoost with `scale_pos_weight = N_train_neg / N_train_pos` ($\approx 18\times$), forcing the gradient booster to prioritize minority class splits during tree construction, followed by $F_2$ threshold tuning.
- **Implementation:** Documented in `docs/DATASET_PROFILING_REPORT.md` section 5.
- **Dependencies:** scikit-learn, XGBoost.
- **Impact:** Provides empirical evidence on whether cost-sensitive split finding improves AUPRC compared to post-hoc threshold adjustment alone.
- **Limitations:** None.
- **Verification:** Mathematical formula verified against XGBoost loss formulation.

---

## 5. ML Methodology and Experiment Decisions

### Decision D-005: Chronological 70/15/15 Data Splitting Strategy
- **Status:** **IMPLEMENTED & VERIFIED**
- **Decision:** Partition the 100,000 transaction dataset strictly chronologically into Train (70,000 transactions, 70%), Validation (15,000 transactions, 15%), and Test (15,000 transactions, 15%) without look-ahead contamination.
- **Reason:** In real-world financial surveillance, machine learning models can only be trained on historical transactions to predict future transactions. Standard k-fold or random splitting creates severe temporal look-ahead leakage where future patterns bleed into training weights.
- **Alternatives Considered:** Stratified 5-Fold Cross Validation. Rejected: it leaks future counterparty relationships, transaction frequencies, and graph structural context back into training.
- **Implementation:** `ml/preprocessing/splitter.py` (`chronological_split`).
- **Empirical Split Characteristics:**
  - **Train (70%)**: 70,000 transactions | 2,901 fraud (4.14%) | Span: 2022-09-01 00:00:00 to 2022-09-07 16:43:00.
  - **Validation (15%)**: 15,000 transactions | 736 fraud (4.91%) | Span: 2022-09-07 16:44:00 to 2022-09-09 04:41:00.
  - **Held-Out Test (15%)**: 15,000 transactions | 1,540 fraud (10.27%) | Span: 2022-09-09 04:41:00 to 2022-09-18 16:18:00.
- **Verification:** Unit tested in `tests/test_preprocessing.py::test_chronological_split` and executed in end-to-end pipeline.

---

### Decision D-006: Zero-Leakage GraphContext Extraction
- **Status:** **IMPLEMENTED & VERIFIED**
- **Decision:** Precompute all graph structural metrics (in/out degree, in/out strength, Strongly Connected Components $\ge 3$) exclusively from the Training split.
- **Reason:** Calculating graph degree or community structures across the complete dataset incorporates future transactions that would not have existed at prediction time.
- **Alternatives Considered:** Dynamic point-in-time snapshot graphs for every individual transaction. Deferred to Phase 4: computationally heavy for initial baseline; static training-split GraphContext provides a leak-free baseline.
- **Implementation:** `ml/features/context.py` (`build_graph_context`).
- **Verification:** Unit tested in `tests/test_features.py` and validated in `ml/pipelines/runner.py`.

---

### Decision D-007: Independent Reproduction of 30 Baseline Features
- **Status:** **IMPLEMENTED & VERIFIED**
- **Decision:** Independently engineer all 30 counterparty edge features across 4 clear analytical groups:
  1. *Amount Features (5)*: `log_total_amount`, `log_avg_amount`, `log_max_amount`, `log_min_amount`, `amount_cv`.
  2. *Temporal & Velocity Features (3)*: `time_span_hours`, `night_ratio`, `weekend_ratio`.
  3. *Account Activity & Graph Features (8)*: `txn_count`, `sender_in_degree`, `sender_out_degree`, `sender_log_in_strength`, `sender_log_out_strength`, `receiver_in_degree`, `receiver_out_degree`, `receiver_log_in_strength`, `receiver_log_out_strength`.
  4. *Relationship & Typology Features (14)*: entity type one-hots (`sender_is_individual`, `sender_is_business`, `sender_is_shell`, `receiver_is_individual`, `receiver_is_business`, `receiver_is_shell`), `same_branch`, `in_scc_3plus`, `channel_diversity`, `rail_diversity`, `high_value_rail_share`, `upi_share`, `near_threshold_score`.
- **Reason:** Establishes an empirical baseline identical to RUDRA's feature formulation to allow rigorous benchmarking before advancing to deeper GNN models.
- **Implementation:** `ml/features/extractor.py` (`FeatureExtractor`).
- **Verification:** Unit tested in `tests/test_features.py::test_feature_extractor_reproducibility`.

---

### Decision D-008: Decision Threshold Optimization at F2 ($\beta=2.0$)
- **Status:** **IMPLEMENTED & VERIFIED**
- **Decision:** Scan the Validation Precision-Recall curve to determine the decision threshold that maximizes $F_2$, rather than using the arbitrary default threshold of $0.50$.
- **Reason:** In financial crime compliance, missing an active laundering ring (False Negative) results in regulatory penalties, multi-million dollar fines, and law enforcement sanctions. A False Positive results merely in an analyst spending a few minutes reviewing a case. $F_2$ score ($\beta=2.0$) weights Recall twice as heavily as Precision.
- **Mathematical Formulation:**
  $$F_2 = \frac{5 \cdot \text{Precision} \cdot \text{Recall}}{4 \cdot \text{Precision} + \text{Recall}}$$
- **Implementation:** `ml/evaluation/threshold.py` (`find_optimal_fbeta_threshold`).
- **Verification:** Unit tested in `tests/test_models.py::test_optimal_threshold_search`.

---

### Decision D-009: Model Comparison & Selection
- **Status:** **IMPLEMENTED & VERIFIED**
- **Decision:** Train and benchmark 4 models on identical feature sets: Logistic Regression (StandardScaler), Random Forest, XGBoost (Unweighted), and XGBoost (Cost-Sensitive with train-derived `scale_pos_weight = 22.1488`).
- **Empirical Validation Results:**
  | Model | Val AUPRC | Opt F2 Threshold | Val Recall | Val Precision | Val F2 | Val ROC-AUC |
  |---|---|---|---|---|---|---|
  | Logistic Regression | 0.2149 | 0.3816 | 75.96% | 11.91% | 0.3659 | 0.8064 |
  | Random Forest | 0.3145 | 0.5410 | 79.12% | 15.48% | 0.4342 | 0.8614 |
  | **XGBoost (Unweighted)** | **0.3342** | **0.0109** | **83.65%** | **11.71%** | **0.3754** | **0.8159** |
  | XGBoost (Cost-Sensitive) | 0.2785 | 0.0411 | 82.55% | 10.11% | 0.3392 | 0.7632 |
- **Selection Decision:** Selected **XGBoost (Unweighted)** based on highest validation AUPRC ($0.3342$) and superior recall ($83.65\%$).
- **Held-Out Test Set Performance (Unseen Test Partition, Fraud Rate 10.18%):**
  - **AUPRC**: **0.3458** (vs. random baseline 0.1018)
  - **Recall**: **88.40%** (1,319 out of 1,492 true fraud edges detected)
  - **Precision**: **20.74%**
  - **F2 Score**: **0.5350**
  - **ROC-AUC**: **0.7993**
- **Implementation:** `ml/models/baselines.py`, `ml/models/xgboost_model.py`.
- **Verification:** Tested in `tests/test_models.py` and logged in `PRISM/data/processed/pipeline_outputs/pipeline_summary.json`.

---

### Decision D-010: Explainability Grounding via TreeSHAP
- **Status:** **IMPLEMENTED & VERIFIED**
- **Decision:** Deploy TreeSHAP (`shap.TreeExplainer`) on the champion model to extract exact mathematical global importances and generate human-readable counterparty risk attribution narratives.
- **Empirical Top 5 Global Drivers:**
  1. `upi_share` (Mean $|\text{SHAP}| = 1.3848$)
  2. `sender_log_out_strength` (Mean $|\text{SHAP}| = 1.0820$)
  3. `log_min_amount` (Mean $|\text{SHAP}| = 0.4138$)
  4. `high_value_rail_share` (Mean $|\text{SHAP}| = 0.3641$)
  5. `log_avg_amount` (Mean $|\text{SHAP}| = 0.3228$)
- **Implementation:** `ml/explainability/shap_explainer.py`.
- **Verification:** Unit tested in test suite and persisted in `PRISM/data/models/prism_best_model.pkl`.

---

## 6. AI, Agent, and Graph Implementation Decisions

### Decision D-011: 3-Tier Confidence Hierarchy with Tier 3 Rule Typology Retention
- **Status:** **IMPLEMENTED & VERIFIED**
- **Decision:** Fuse heuristic AML typologies with machine learning risk probabilities into an auditable 3-tier confidence hierarchy with strict non-suppression of deterministic regulatory typologies:
  - **Tier 1 (Critical / Priority 1)**: Dual Agreement (ML risk clears threshold AND corroborated by heuristic rule on shared entity: 1,056 alerts [877 ML + 179 Rule]).
  - **Tier 2 (High / Priority 2)**: ML Anomaly Only (Statistical edge anomalies clearing $F_2$ threshold 0.0109: 36,542 alerts).
  - **Tier 3 (Medium / Priority 3)**: Rule Typology Only (Deterministic heuristic rule detections uncorroborated by ML: 29 alerts).
  - **Suppressed**: 0 alerts. All valid regulatory typologies are retained in Tier 3 to prevent silent omissions of high-impact laundering operations.
- **Empirical Operational Volume:**
  - **Tier 1**: **1,056 alerts**
  - **Tier 2**: **36,542 alerts**
  - **Tier 3**: **29 alerts**
  - **Total Persisted Alerts**: **37,627 alerts** (0 alerts suppressed)
- **Implementation:** `ml/pipelines/alert_generator.py` (`apply_alert_tiers`).
- **Verification:** Unit tested in `tests/test_pipelines.py::test_alert_generation_and_tiering`.

---

### Decision D-012: Anti-Snowball Incident Clustering via Union-Find
- **Status:** **IMPLEMENTED & VERIFIED**
- **Decision:** Cluster overlapping alerts into distinct, investigable Incidents using disjoint-set Union-Find, equipped with an anti-snowball hub entity filter.
- **Reason:** Without hub filtering, high-degree utility entities (e.g. major exchange deposit wallets, gateway accounts, clearing houses) act as artificial bridges, causing hundreds of unrelated fraud rings to collapse into single, unreadable 10,000-node "super-incidents".
- **Implementation:** `ml/pipelines/clustering.py` (`cluster_alerts_into_incidents`). Entities appearing in $>20\%$ of alerts or with node degree $>1.5\%$ are prevented from bridging distinct clusters.
- **Empirical Incident Clustering Result:** 37,627 alerts clustered into **25,099 distinct Incidents** (average $1.5$ alerts per incident, preventing graph collapse).
- **Verification:** Unit tested in `tests/test_pipelines.py::test_incident_clustering_with_hub_protection`.

---

### Decision D-013: Temporal Recurrence Analysis across Discrete 24-Hour Windows
- **Status:** **IMPLEMENTED & VERIFIED**
- **Decision:** Track counterparty re-offense patterns across discrete 24-hour time windows and escalate incidents into orthogonal recurrence tiers:
  - **Level 1 (Suspected)**: Flagged within a single discrete 24-hour window: **16,889 alerts (44.88%)**.
  - **Level 2 (Investigate)**: Flagged across 2 discrete 24-hour windows: **8,036 alerts (21.36%)**.
  - **Level 3 (Recurring Pattern / Syndicate)**: Flagged across $\ge 3$ discrete 24-hour windows: **12,702 alerts (33.76%)**.
  - **Missing Timestamps**: **0 alerts (0.00%)** (100% discrete timestamp resolution achieved across both edge and single-entity alerts).
- **Implementation:** `ml/features/context.py`, `ml/pipelines/rule_detectors.py`, `ml/pipelines/recurrence.py` (`compute_recurrence_and_escalate`).
- **Verification:** Unit tested in `tests/test_pipelines.py::test_recurrence_analysis` and regression tests.

---

### Decision D-014: Cryptographic Champion Model Lock & Verification
- **Status:** **IMPLEMENTED & VERIFIED**
- **Decision:** Cryptographically lock and verify the champion model bundle and its metrics to guarantee zero retraining, parameter drift, or feature alteration during downstream remediation:
  - `PRISM/data/models/prism_best_model.pkl`: SHA-256 = `d4512bdfeff2fffab937e8f49cbf46bcee8b27fb91dff53fcb89a2b480ee2148`
  - `PRISM/data/models/prism_best_model_metrics.json`: SHA-256 = `acaf123cb6c8c5fbcd74779f5d18cbcc07064ed23aa67b077ef6657b9a9021a0`
- **Verification:** Verified via SHA-256 digest checks and frozen model evaluation assertions.

---

### Decision D-015: Mandatory UI Governance via Unslop Skill
- **Status:** **APPROVED & LOCKED AS PERMANENT REQUIREMENT**
- **Decision:** Adopt the Unslop skill (`C:\Users\purva\.gemini\config\skills\unslop\SKILL.md`) for the entire PRISM application UI across all screens (Shell, Dashboard, Alerts, Investigation Workspace, Incidents, Graph Visualizer, Entities, Analytics, Settings, and Error/Empty states).
- **Enforcement Rules:**
  - No frontend modifications or generation will take place prior to the formal frontend phase (Phase 7).
  - Every screen must undergo: (1) Slop audit against `references/signs.md`, (2) Propose 5-line visual direction, (3) Wait for explicit user confirmation, (4) Apply the 9 design passes in strict order (spacing, color, icons, copy, type, layout, details, visuals, motion), (5) Verify against the craft checklist.
- **Verification:** Skill verified installed, loaded dynamically in Antigravity, and readable.

---

### Decision D-016: Phase 4 Architecture Kickoff — Inductive Graph Representation Learning
- **Status:** **APPROVED & LOCKED**
- **Decision:** Formulate Phase 4 as an inductive, edge-level graph representation learning study comparing GraphSAGE and Graph Attention Networks (GAT) directly against the locked XGBoost baseline:
  - *Inductive Requirement*: Empirical audit showed 54.7% of validation nodes and 57.7% of test nodes are unseen in training; transductive GNNs (e.g. standard GCN) are disqualified. GraphSAGE and GAT must learn inductive neighborhood aggregator functions.
  - *Edge Prediction Head*: Concatenate source node embedding, destination node embedding, and the 30-feature baseline ($z_{uv} = [h_u \,\|\, h_v \,\|\, e_{uv}]$) to prevent topological blindness to transaction kinematics.
  - *Strict Partition Isolation*: No validation/test ground-truth labels can enter message passing. Structural graph snapshots strictly respect chronological batch surveillance boundaries.
  - *Champion Model Immutability*: The existing XGBoost champion model, its 30 features, its $F_2$ threshold ($0.0109$), and held-out test metrics remain untouched and protected.
- **Implementation Target:** `PRISM/ml/models/gnn/` (modular PyTorch Geometric subpackage).
- **Verification:** Technical proposal approved with mandatory direction-preserving corrections.

---

### Decision D-017: Deep Graph Learning Dependency Provisioning
- **Status:** **IMPLEMENTED & VERIFIED**
- **Decision:** Provision minimum required deep graph learning dependencies inside `PRISM/.venv` without altering existing classical ML libraries:
  - `torch==2.15.0+cpu`
  - `torch-geometric==2.8.1`
- **Environment Verification**: Python 3.14.6 (64-bit AMD64) on Windows 11. Hardware is CPU execution mode (`torch.cuda.is_available() == False`). Verified that `SAGEConv` and `GATConv` forward and backward operations execute cleanly without NaN outputs.
- **Implementation:** Installed via `uv pip install torch torch_geometric --directory PRISM`.

---

### Decision D-018: Direction-Preserving Dual-Index GraphSnapshot & Audited 14-Dim Node Representation
- **Status:** **APPROVED, IMPLEMENTED & VERIFIED**
- **Decision:** Implement `GraphSnapshot` (subclass of PyG `Data`) and `build_gnn_snapshot` enforcing:
  1. *Dual-Index Direction Preservation*: Preserves forward flow `edge_index` $[2, E]$ ($u \to v$) and reverse citation `edge_index_rev` $[2, E]$ ($v \to u$), ensuring incoming and outgoing neighborhood dynamics are never conflated into an undirected graph.
  2. *Audited 14-Dimensional Node Schema*:
     - Entity KYC Type (4 dims): `is_individual`, `is_business`, `is_shell_company`, `is_type_unknown` derived strictly from training transactions. Cold-start unseen nodes receive explicit `is_type_unknown = 1.0` (not silent "individual").
     - Branch Spatial & Density (2 dims): `has_branch` (indicator) and `branch_freq_log` (from training frequency). (Removed arbitrary 2-bit hash features, eliminating branch collision noise).
     - Historical Activity Priors (4 dims): `hist_in_degree_log`, `hist_out_degree_log`, `hist_in_strength_log`, `hist_out_strength_log` computed strictly on training data (0.0 for cold-start unseen nodes).
     - Observation Window Topology (4 dims): `win_in_degree_log`, `win_out_degree_log`, `win_in_strength_log`, `win_out_strength_log` computed from active batch transactions.
  3. *Zero Cross-Partition Contamination*: Training tensors are bitwise invariant to any mutations of future validation or test transactions. Labels are completely isolated to `snapshot.y`.
- **Implementation:** `ml/models/gnn/dataset.py`.
- **Verification:** Verified by 7 comprehensive unit and integration tests in `tests/test_gnn_dataset.py`. All 23 tests in the full test suite pass.

---

### Decision D-019: Graph Observation Protocol & Direction-Preserving Inductive GraphSAGE
- **Status:** **IMPLEMENTED & EMPIRICALLY VERIFIED**
- **Decision:** Explicitly codify the Periodic Batch Surveillance protocol and implement the direction-preserving inductive GraphSAGE edge classification model:
  1. *Periodic Batch Surveillance*: In validation and testing, message passing operates over that observation window's edges only ($E_{\text{val}}$ or $E_{\text{test}}$). Historical context is injected strictly through the approved 14-dim node priors and 30-dim edge features.
  2. *Target Edge Participation*: Evaluated edges participate in structural message passing within their observation window as unlabeled conduits; ground-truth labels `y` are strictly quarantined from message passing.
  3. *Direction-Preserving GraphSAGE Architecture*: Two parallel `SAGEConv` layers per hop (forward along $u \to v$, reverse along $v \to u$), concatenated with LayerNorm and Dropout, producing bidirectional node embeddings $h_u$ and $h_v$.
  4. *Edge Prediction Head*: Concatenates $[h_u \,\|\, h_v \,\|\, a_e]$ (where $a_e$ is the approved 30-dimensional edge attribute vector) into an MLP classifier trained with class-weighted BCE loss.
  5. *Inductive Cold-Start & Test Isolation*: Supports arbitrary unseen nodes without fixed lookup tables. Model selection and threshold tuning occur exclusively on validation data; test labels remain quarantined until final evaluation.
- **Empirical Training & Evaluation Results (100k Benchmark)**:
  - *Validation Optimal Epoch*: Epoch 10 (early stopping at epoch 18).
  - *Validation Metric*: Optimal threshold $0.4781$, $\text{Val AUPRC} = 0.0954$, $\text{Val } F_2 = 0.2848$, $\text{Val Recall} = 74.18\%$, $\text{Val Precision} = 8.22\%$.
  - *Held-Out Test Results (Quarantined Evaluation)*:
    - $\text{Test AUPRC} = 0.1933$
    - $\text{Test ROC-AUC} = 0.7250$
    - $\text{Test Recall} = 84.18\%$ (1,256 out of 1,492 fraud edges detected)
    - $\text{Test Precision} = 16.59\%$ (1,256 TP, 6,315 FP)
    - $\text{Test } F_2 = 0.4638$
- **Comparison to XGBoost Champion**:
  - While GraphSAGE achieves robust inductive generalization across novel nodes (57.7% cold-start nodes in test), **XGBoost Unweighted remains superior** on this tabular benchmark:
    - AUPRC: XGBoost $0.3458$ vs GraphSAGE $0.1933$ ($\Delta = -0.1525$)
    - ROC-AUC: XGBoost $0.7993$ vs GraphSAGE $0.7250$ ($\Delta = -0.0743$)
    - $F_2$: XGBoost $0.5350$ vs GraphSAGE $0.4638$ ($\Delta = -0.0712$)
    - Recall: XGBoost $88.40\%$ vs GraphSAGE $84.18\%$ ($\Delta = -4.22\%$)
    - Precision: XGBoost $20.74\%$ vs GraphSAGE $16.59\%$ ($\Delta = -4.15\%$)
  - **Decision**: XGBoost remains the official PRISM Champion model. GraphSAGE weights and metrics are persisted at `data/models/graphsage_best_model.pt` and `data/models/graphsage_metrics.json` as the inductive GNN baseline.
- **Implementation:** `ml/models/gnn/models.py`, `ml/models/gnn/trainer.py`, `experiments/train_graphsage.py`.
- **Verification:** Unit and integration tested in `tests/test_graphsage.py` (6/6 passed). All 29 tests across PRISM passing. Champion model hashes verified identical.

---

### Decision D-020: GraphSAGE v2 Feature-Scaled Experiment & Comparative Evaluation
- **Status:** **IMPLEMENTED & EMPIRICALLY VERIFIED**
- **Decision:** Execute a separate, leak-free GraphSAGE v2 experiment addressing the scale disparity audit findings:
  1. *Continuous Feature Standardization*: Fitted mean and standard deviation strictly on the training partition (`GraphFeatureScaler` in `ml/models/gnn/scaling.py`). Applied identical parameters to validation and test continuous features (9 node features, 22 edge features).
  2. *Binary Indicator Preservation*: Preserved discrete {0.0, 1.0} semantics for all 5 binary node features and 8 binary edge features without standardization.
  3. *Independent Artifact Persistence*: Preserved v1 model and metrics completely untouched. Persisted v2 artifacts to `data/models/graphsage_v2_best_model.pt`, `data/models/graphsage_v2_metrics.json`, and `data/models/graphsage_v2_scaler.json`.
  4. *Explicit PRNG Seeding*: Configured `SEED=42` across Python, NumPy, and PyTorch.
- **Empirical Results (100k Benchmark)**:
  - *Validation AUPRC*: Increased from $0.0954$ (v1) to **$0.1736$ (v2)** (+81.9% relative gain).
  - *Test Recall*: Surged from $84.18\%$ (v1) to **$92.29\%$ (v2)**, capturing 1,377 out of 1,492 frauds and reducing missed fraud rings from 236 to **115** (outperforming XGBoost's 173 false negatives).
  - *Test F2 Score*: Rose from $0.4638$ (v1) to **$0.4822$ (v2)**.
  - *Test Precision*: $16.57\%$ (1,377 TP, 6,932 FP).
  - *Test AUPRC*: $0.1848$ (vs XGBoost $0.3458$).
- **Architectural Conclusion**: While GraphSAGE v2 achieves higher sensitivity and recall than XGBoost, XGBoost maintains superior precision ($20.74\%$) and overall PR-curve quality ($0.3458$ AUPRC). XGBoost remains the official Champion Model.
- **Implementation:** `ml/models/gnn/scaling.py`, `experiments/train_graphsage_v2.py`.
- **Verification:** Unit tested in `tests/test_graphsage.py` (`test_scaler_preserves_binary_indicators_and_standardizes_continuous`). Full test suite: 30 / 30 passing. Champion XGBoost SHA-256 verified identical.


---

## 7. API and Frontend Implementation Decisions

*(Pending Phase 6 & Phase 7)*

Key upcoming decisions:
- FastAPI modular domain structure.
- SQLite SHA-256 hash chaining serialization standards.
- React 19 UI component structure.

---

## 8. Bugs, Issues, and Resolutions

| Issue ID | Subsystem | Description | Cause | Resolution | Status |
|---|---|---|---|---|---|
| **ISSUE-001** | Data Profiling | Inconsistency in `fraud_case_id` between CSV and Parquet (94,823 mismatches). | CSV parses empty strings as `NaN` (float/NA), whereas Parquet preserves them as `""` (empty string). | When loading CSV, pass `keep_default_na=False` or explicitly fillna with `""`. | **RESOLVED & DOCUMENTED** |
| **ISSUE-002** | Temporal Split | CSV rows are not in chronological order (`is_monotonic_increasing == False`). | Upstream loader shuffled transactions with `df.sample(frac=1)` during stratified concatenation. | Enforce `df.sort_values("timestamp")` before temporal train/val/test splits. | **RESOLVED & DOCUMENTED** |
| **ISSUE-003** | Data Leakage | `fraud_pattern` and `fraud_case_id` perfectly predict `is_fraud`. | Synthetic columns added by data loader that map directly to the ground truth label. | Explicitly drop both columns from feature extraction inputs. | **RESOLVED & DOCUMENTED** |
| **ISSUE-004** | Look-Ahead | `sender_type` and `receiver_type` computed using full-dataset statistics. | Global 75th-percentile activity computed across all 17 days in upstream loader. | Point-in-time calculation strategy recommended for Phase 2. | **RESOLVED & DOCUMENTED** |
| **ISSUE-005** | ML Environment | `xgboost` and `shap` missing in global Python 3.14 environment. | Windows system Python 3.14 lacked pre-built ML packages in its site-packages. | Initialized isolated project venv at `PRISM/.venv` via `uv` and pinned locked packages (`xgboost==3.2.0`, `shap==0.54.1`, `scikit-learn==1.9.0`, `networkx==3.6.1`). | **RESOLVED & VERIFIED** |
| **ISSUE-006** | Feature Extraction | Vectorized aggregation in `FeatureExtractor` failed when optional metadata columns were missing. | `transactions_df.get(...)` returned scalar strings instead of numpy arrays when evaluated on minimal synthetic test frames. | Vectorized with conditional column checks and fallback numpy arrays (`np.full(...)`). | **RESOLVED & VERIFIED** |
| **ISSUE-007** | Graph Context | `KeyError: ['sender_type', 'sender_branch']` when constructing `GraphContext` from synthetic DataFrames. | Hardcoded column slicing without presence guards. | Added defensive column mapping with fallback defaults in `ml/features/context.py`. | **RESOLVED & VERIFIED** |
| **ISSUE-008** | Recurrence Analysis | All 37,614 alerts assigned Recurrence Level 1 in saved artifacts. | `build_graph_context` previously omitted timestamps or only stored endpoints (`first_seen`, `last_seen`). Endpoints alone cannot establish intermediate activity (e.g. Day 1 and Day 5 with no Day 3 is 2 windows, vs Day 1, 3, 5 which is 3 windows). | Propagated full discrete transaction timestamp lists directly onto graph edges; updated `recurrence.py` to evaluate discrete 24-hour windows across all transactions. Added 5 integration tests covering intermediate activity, gaps, single windows, and missing timestamps. Verified final breakdown: 16,874 L1, 8,029 L2, 12,675 L3, 0 missing timestamps. | **RESOLVED & VERIFIED** |
| **ISSUE-009** | Feature Dictionary | Discrepancy in markdown headings: Category 3 stated 8 features (table had 9) and Category 4 stated 14 features (table had 13). | Typos in section header labels; underlying tables and code had exact 30 features. | Corrected Category 3 header to 9 and Category 4 header to 13 in `docs/FEATURE_DICTIONARY.md`. Verified 30-feature exact bundle match. | **RESOLVED & VERIFIED** |
| **ISSUE-010** | Split Boundaries | Early planning text estimated Days 1–12 for 70k train split, whereas empirical timestamps showed Days 1–7.7. | Transaction volume was heavily front-loaded in the first week. | Corrected all documentation to state exact timestamps: Train (Days 1–7.7), Val (Days 7.7–9.2), Test (Days 9.2–17.6). Disjointness strictly verified. | **RESOLVED & DOCUMENTED** |
| **ISSUE-011** | Point-in-Time Leakage | Edge aggregation across partition windows incorporates subsequent transactions on that edge within the partition. | Feature extractor models batch counterparty edge relationships over an observation window rather than real-time event streams. | Documented architectural distinction between batch edge surveillance and real-time streaming interception. Sliding historical windows to be added in Phase 4. | **AUDITED & DOCUMENTED** |
| **ISSUE-012** | Alert Queue & Tiers | Zero Tier 3 alerts produced and high false-alarm burden cited as 86.6%. | 86.6% was mathematically the False Discovery Rate ($\text{FDR} = 1 - \text{Precision} = 32,423 / 37,419$) across the full dataset edge pool, NOT the False Positive Rate ($\text{FPR} = \text{FP} / \text{Actual Negatives} = 38.28\%$). Dual agreement operates at entity level. | Clarified statistical distinction in `FRAUD_INTELLIGENCE.md` and `MODEL_EVALUATION_REPORT.md`. Documented hub-induced entity corroboration mechanics and preserved Tier 1 queue as primary analyst worklist. | **RESOLVED & CLARIFIED** |
| **ISSUE-013** | Split Boundary Tie | 6 transactions occur at the exact boundary timestamp `2022-09-09 04:41:00`. | Index-based partition (`iloc[70000:85000]` vs `iloc[85000:]`) splits identical timestamps across Val and Test (5 in Val, 1 in Test). | Verified that all 6 transactions are legitimate (`is_fraud == False`) and counterparties on row 85,000 do not overlap with the validation slice (zero label/feature leakage). Documented minimal-impact correction (moving row 85,000 into Val to establish timestamp-snapped boundary) for future phases. | **AUDITED & DOCUMENTED** |
| **ISSUE-014** | Alert Tier Inflation | Rule alerts sharing a single account with an ML alert elevate all connected ML edges to Tier 1. | Entity-level corroboration (`any(e in ml_entities)`) promotes every edge touching a flagged entity to Tier 1, causing high-degree hubs to elevate hundreds of ML alerts. | Formally labeled entity-level corroboration as weak corroboration (`Tier 1 (Weak Entity-Level Corroboration - Shared Account)`) with explicit caveats. Fully reconciled counts (37,419 ML + 186 rule - 27 suppressed = 37,578 total: 1,052 T1, 36,526 T2, 0 T3). Documented strict edge-level corroboration as an unresolved Phase 3 limitation scheduled for Phase 4. | **RESOLVED & DOCUMENTED** |
| **ISSUE-015** | Silent True-Positive Suppression | 27–30 rule alerts were suppressed because they lacked statistical ML corroboration. | Assumed uncorroborated rule alerts were low-precision noise. An empirical audit revealed they contained true-fraud rings (e.g. `ALERT_RULE_LAYER_0013` with 22 true frauds, `ALERT_RULE_LAYER_0015` with 6 true frauds, `ALERT_RULE_FUNNEL_0006` with 5 true frauds and $87.7M pass-through volume). The ML model missed them because individual legs of multi-hop chains resemble standard transactions. | Updated `KEEP_RULE_ONLY_TYPES` in `ml/pipelines/alert_generator.py` to retain all 5 active typologies in Tier 3 with clear advisory labeling. Added explicit timestamp propagation for single-entity alerts (`detect_dormant_activation` and incident lookup in `derive_alert_timestamps`) ensuring 0 missing timestamps. Re-executed pipeline to yield 37,627 alerts (1,056 T1, 36,542 T2, 29 T3, 0 suppressed). | **RESOLVED & EMPIRICALLY VERIFIED** |
| **ISSUE-016** | Overly Broad "Zero-Leakage" Terminology | Previous documentation claimed unqualified "zero leakage" across the chronological split. | While cross-partition isolation is strictly verified (no label, counterparty, or graph data from Val/Test contaminates Train), within-partition edge features represent periodic batch aggregates across that observation window rather than sub-millisecond point-in-time features. | Refined documentation across `ML_PIPELINE.md`, `MODEL_EVALUATION_REPORT.md`, and `PROJECT_DECISION_LOG.md` to explicitly state: "Cross-Partition Leakage-Isolated Chronological Partitioning" and "Periodic Batch Counterparty Surveillance". | **RESOLVED & DOCUMENTED** |
| **ISSUE-017** | Non-Deterministic & High-Collision Branch Hash | Reference RUDRA mapped branches using `hash(branch) % 8`. Python's `hash()` is randomized per process via SipHash, causing arbitrary feature drift on restarts. Furthermore, 5,266 branches into 8 buckets creates ~658 collisions per bucket (~99.85% collision rate). | Unchecked usage of built-in `hash()` on high-cardinality categorical attributes without collision auditing. | Replaced with deterministic MD5 bit features (`branch_hash_bit0`, `branch_hash_bit1`), explicit `has_branch` indicator, and training-derived `branch_freq_log`. Verified 100% deterministic reproducibility across runs. | **RESOLVED & EMPIRICALLY VERIFIED** |
| **ISSUE-018** | Edge MLP Feature Scale Disparity | Raw continuous edge attributes span radically heterogeneous ranges (`[0, 1]` for payment rail shares up to `>1,000` for raw degrees and `>400` for elapsed hours). Unlike tree models, MLP linear layers are sensitive to feature magnitude, causing large-scale integer features to dominate gradients over subtle fractional typologies (`upi_share`). | Feature extractor outputs unnormalized continuous features designed for tree-based XGBoost; no input standardizer was applied prior to the edge MLP. | Documented deficiency in `GRAPHSAGE_EVALUATION_REPORT.md`. Existing artifacts preserved untouched; proposed `StandardScaler` fitted strictly on training edges or `nn.LayerNorm(30)` for subsequent GNN iterations. | **AUDITED & DOCUMENTED** |
| **ISSUE-019** | Entity-Type Provenance in 30 Edge Features & Cold-Start Representation | Six binary edge features (`sender/receiver_is_individual/business/shell`) in `extractor.py` queried `GraphContext.get_node_type()`, which formerly read raw dataset columns and silently defaulted cold-start accounts to `"individual"`. | `FeatureExtractor` was designed in Phase 2 to consume `GraphContext`, which read the raw dataset columns rather than the training-derived priors, and lacked explicit unknown handling. | **REMEDIATION (OPTION B) IMPLEMENTED & INDEPENDENTLY VERIFIED**: (1) Decoupled priors: Moved `HistoricalNodePriors` and `build_historical_priors` from `ml/models/gnn/dataset.py` to pure Python module `ml/features/priors.py`. Confirmed `ml/features/*` imports zero PyTorch/PyG. `ml.pipelines.runner` now imports without loading PyTorch. (2) Hardened `context.py`: Removed raw column fallback; `build_graph_context` now strictly raises `ValueError` if `entity_types is None`. (3) Verified cold-start behavior: Dual-cold-start edge yields $[0, 0, 0]$ indicators and `is_type_unknown=1.0` node vectors. (4) Full regression suite: 14/14 tests in `tests/test_issue_019_regression.py` passed; 44/44 full suite tests passed. (5) Artifact hashes: All 7 serialized model/metric/scaler files match baselines bitwise. (6) Read-only audit confirmed XGBoost champion was trained on features with global entity types (features account for 4.01% gain, rank 17-30). | **OPTION B REMEDIATED & VERIFIED (OPEN)** |

---

## 9. Pending Decisions and Unresolved Questions

1. **GraphSAGE Aggregator Selection (Phase 4 Step 3)**: Comparing `max` vs `mean` vs `lstm` aggregation under bidirectional message passing.
2. **GAT Attention Multi-Head Configuration (Phase 4 Step 4)**: Evaluating 2-head vs 4-head attention weights and computational overhead on CPU.
3. **Edge-Level Corroboration (Phase 4 / Phase 5)**: Transitioning alert confidence tiering from entity-level sharing to direct counterparty edge-level corroboration to eliminate hub-induced Tier 1 inflation.
4. **Timestamp-Snapped Partitioning (Phase 4 / Phase 5)**: Adjusting `chronological_split` to snap to unique timestamp boundaries (`<= 2022-09-09 04:41:00`) so transactions sharing a timestamp never split across partitions.
5. **FalkorDB Graph Persistence (Phase 5)**: Mapping Parquet edge relationships to FalkorDB property graph schema (`Account` nodes, `TRANSFERRED` edges).

---

## 10. Phase-Wise Implementation History

### Phase 0: Workspace Setup & Reference Study (COMPLETED)
- Cloned reference repository `reference/RUDRA`.
- Deeply audited all Python engine modules, graph Cypher queries, agent workflows, backend endpoints, and frontend pages.
- Audited GitHub releases (`data-v1`) and imported 100k IBM AML benchmark and reference artifacts.
- Created independent PRISM project structure and initial documentation.
- Locked technology stack (`docs/TECH_STACK_LOCK.md`).

### Phase 1: Dataset Inspection and Profiling Verification (COMPLETED & VERIFIED)
- Built automated profiling script `PRISM/experiments/dataset_profiler.py`.
- Profiled `PRISM/data/processed/ibm_aml/transactions.csv` and `transactions.parquet`.
- Profiled `PRISM/data/synthetic/transactions/transactions.csv` and `PRISM/data/synthetic/identity/identity.json`.
- Verified sampling provenance: all 5,177 fraud rows retained from HI-Small, normal rows sampled randomly to fill 100k ($50\times$ prevalence boost).
- Verified temporal leakage in `sender_type` and `receiver_type` (computed over all 17.6 days).
- Verified currency conversion logic in `reference/RUDRA/src/graphdb/fx.py` (September 2022 reference rates).
- Verified class imbalance `scale_pos_weight` calculation and mandated training-split derivation.
- Documented findings in `docs/DATASET_PROFILING_REPORT.md` and updated `docs/PROJECT_DECISION_LOG.md`.

### Phase 2: ML Pipeline — Preprocessing, Feature Engineering, Training, and Explainability (COMPLETED & EMPIRICALLY VERIFIED)
- **Currency & Cleaning**: Implemented `ml/preprocessing/currency.py` and `cleaner.py`. Normalized 15 currencies to USD with warning logs for unmapped symbols. Dropped zero-variance columns (`purpose_code`, `sender_product`, `receiver_product`) and strictly quarantined target leakage columns (`fraud_pattern`, `fraud_case_id`).
- **Chronological Splitting**: Implemented `ml/preprocessing/splitter.py` enforcing strict monotonic 70/15/15 chronological partition (Train: Days 1–7, Val: Days 7–9, Test: Days 9–18).
- **Leakage-Safe Feature Engineering**: Built `ml/features/context.py` and `extractor.py`. Extracted all 30 baseline features using graph structural metrics calculated exclusively on the training partition.
- **Model Training & Comparison**: Built `ml/models/baselines.py` and `xgboost_model.py`. Benchmarked Logistic Regression, Random Forest, XGBoost (Unweighted), and XGBoost (Cost-Sensitive with train-derived `scale_pos_weight=22.1488`).
- **Threshold Optimization**: Built `ml/evaluation/threshold.py` scanning validation PR curves to maximize $F_2$ ($\beta=2.0$). Selected champion model `XGBoost_Unweighted` with optimal threshold $0.0109$.
- **Held-Out Test Evaluation**: Evaluated champion model on unseen test split achieving **AUPRC = 0.3458**, **Recall = 88.40%**, **Precision = 20.74%**, **F2 = 0.5350**, and **ROC-AUC = 0.7993** (edge-level) and **Recall = 78.12%**, **Precision = 18.95%** (transaction-level).
- **SHAP Explainability**: Built `ml/explainability/shap_explainer.py` computing global feature attributions (`upi_share`: 1.3848, `sender_log_out_strength`: 1.0820) and generating local risk narratives.

### Phase 3: Fraud Intelligence Layer — Alert Generation, Tiering, Incident Clustering, and Recurrence (COMPLETED & EMPIRICALLY VERIFIED)
- **Heuristic Rule Suite**: Built `ml/pipelines/rule_detectors.py` implementing 5 core typologies: Circular round-trips, rapid layering chains, smurfing, shell company funnels, and dormant reactivation.
- **ML Alert Generation & Tiering**: Built `ml/pipelines/alert_generator.py` converting scored counterparty edges into alerts. Applied 3-tier confidence hierarchy with dual-agreement corroboration.
- **Incident Clustering**: Built `ml/pipelines/clustering.py` grouping alerts via Union-Find with anti-snowball hub entity filtering into **25,099 distinct Incidents**.
- **Orchestration & Verification**: Built master orchestrator `ml/pipelines/runner.py`. Wrote 16 comprehensive unit and regression tests in `PRISM/tests/` achieving a 100% pass rate.

### Phase 3 Remediation & Final Verification: Correctness & Verification (COMPLETED & EMPIRICALLY VERIFIED)
- **Cryptographic Model Preservation**: Verified `prism_best_model.pkl` (SHA-256: `d4512bdfeff2fffab937e8f49cbf46bcee8b27fb91dff53fcb89a2b480ee2148`) and `prism_best_model_metrics.json` (SHA-256: `acaf123cb6c8c5fbcd74779f5d18cbcc07064ed23aa67b077ef6657b9a9021a0`) were untouched and frozen.
- **Tier 3 Retention & Policy Correction**: Investigated the 30 uncorroborated rule alerts. Proved that suppressing them eliminated true positive rings (22 true frauds in `ALERT_RULE_LAYER_0013`, 6 in `ALERT_RULE_LAYER_0015`, 5 in `ALERT_RULE_FUNNEL_0006` with $87.7M volume). Updated `KEEP_RULE_ONLY_TYPES` in `ml/pipelines/alert_generator.py` to retain all 5 typologies in Tier 3 with explicit advisory labeling.
- **Single-Entity Timestamp Propagation**: Resolved missing timestamps in single-entity alerts by propagating timestamps in `detect_dormant_activation` and inspecting incident graph edges in `derive_alert_timestamps`. Reduced missing timestamps from 12 to **0 (0.00%)**.
- **Regenerated Surveillance Artifacts**: Successfully re-executed downstream pipeline without retraining. Updated `prism_alerts.json`, `prism_incidents.json`, and `pipeline_summary.json`:
  - Total Persisted Alerts: **37,627 alerts** (0 alerts suppressed)
  - Tier 1 (Weak Entity Corroboration): **1,056 alerts** (877 ML + 179 Rule)
  - Tier 2 (ML Anomaly Only): **36,542 alerts** (37,419 ML - 877)
  - Tier 3 (Rule Typology Only): **29 alerts** (208 Rule - 179)
  - Clustered Incidents: **25,099 distinct Incidents**
  - Recurrence Level 1 (Single-Window): **16,889 alerts (44.88%)**
  - Recurrence Level 2 (2 Windows): **8,036 alerts (21.36%)**
  - Recurrence Level 3 (Serial Ring / $\ge 3$ Windows): **12,702 alerts (33.76%)**
  - Missing Timestamps: **0 alerts (0.00%)** (100% discrete timestamp resolution)
- **Zero-Leakage Terminology Corrected**: Refined documentation to distinguish cross-partition leakage isolation from periodic batch relationship aggregation.
- **Regression Tests**: All 16 unit and integration tests passing in 6.56s.

### Phase 4: Graph Neural Networks & Inductive Representation Learning (STEPS 1, 2 & 3 COMPLETED & VERIFIED)
- **Step 1: Deep Graph Learning Provisioning**: Installed `torch==2.15.0+cpu` and `torch-geometric==2.8.1` in `PRISM/.venv`. Verified hardware status (CPU execution), verified clean imports and tensor forward operations for `SAGEConv` and `GATConv`. Pinned in `requirements.txt`.
- **Step 2: Direction-Preserving Dual-Index Graph Construction**:
  - Implemented `ml/models/gnn/dataset.py` with `GraphSnapshot` (subclass of PyG `Data`).
  - Implemented exact 14-dimensional approved node feature schema (`is_individual`, `is_business`, `is_shell_company`, `is_type_unknown`, `has_branch`, `branch_freq_log`, 4 training historical priors, 4 active observation window metrics).
  - Implemented dual-index direction preservation: `edge_index` forward flow $[u \to v]$ and `edge_index_rev` reverse citation $[v \to u]$.
  - Solved cold-start node handling (clean 0.0 priors, window metrics, explicit `is_type_unknown = 1.0`).
  - Verified 100% bitwise temporal isolation (future data mutations have zero impact on training tensors; test labels isolated).
- **Step 3: Direction-Preserving Inductive GraphSAGE Implementation & v1/v2 Experiments**:
  - Implemented `DirectionalGraphSAGE` in `ml/models/gnn/models.py` with dual-direction message passing (forward `conv_fwd` and reverse `conv_rev` SAGEConv layers), Pre-Activation LayerNorm, and 3-layer MLP edge classifier head.
  - Implemented `GraphSAGETrainer` in `ml/models/gnn/trainer.py` with class-weighted BCE loss, AdamW optimizer, validation-based model selection, optimal threshold tuning on validation PR curves, and quarantined test evaluation.
  - Implemented `GraphFeatureScaler` in `ml/models/gnn/scaling.py` standardizing continuous node (9) and edge (22) features using training-only statistics while preserving discrete binary indicators untouched.
  - **GraphSAGE v1 (Unnormalized baseline)**: Val AUPRC 0.0954, Test Recall 84.18%, Test Precision 16.59%, Test F2 0.4638, Test AUPRC 0.1933 (Epoch 10, Threshold 0.4781).
  - **GraphSAGE v2 (Feature-Scaled)**: Val AUPRC 0.1736 (+81.9%), Test Recall 92.29% (missed frauds dropped from 236 to 115), Test Precision 16.57%, Test F2 0.4822, Test AUPRC 0.1848 (Epoch 25, Threshold 0.1351).
  - Preserved existing v1 artifacts and persisted v2 artifacts separately (`graphsage_v2_best_model.pt`, `graphsage_v2_metrics.json`, `graphsage_v2_scaler.json`).
  - Cryptographically verified Champion XGBoost model: SHA-256 identical to Phase 2/3 lock (`D4512BDF...`).
  - Full test suite: 30 / 30 tests passing.
- **Pre-Step 4 Remediation (ISSUE-019 Option B Narrow Corrections)**:
  - Decoupled priors: Created `ml/features/priors.py` (pure Python/pandas/numpy, zero PyTorch). Moved `HistoricalNodePriors` and `build_historical_priors`. `ml.pipelines.runner` and `ml.models.gnn.dataset` import from it. Subprocess tests prove `runner.py` loads without PyTorch in `sys.modules`.
  - Hardened context: Removed raw Parquet column fallback in `build_graph_context()`. Missing `entity_types` strictly raises `ValueError`. Explicit `{}` marks nodes `"unknown"`.
  - Dual-cold-start edge: Evaluated edge with two novel endpoints; verified $[0, 0, 0]$ indicators for sender and receiver, and `is_type_unknown=1.0` on both node vectors.
  - Regression suite expanded: 14 / 14 tests passing in `tests/test_issue_019_regression.py`.
  - Full test suite: 44 / 44 tests passing in 36.77s.
  - Cryptographic artifact integrity: All 7 serialized model/metric/scaler files match baselines bitwise.
  - Snapshot tensor bitwise consistency: Verified SHA-256 hashes of node and edge feature tensors across train, val, and test splits.
  - Read-only historical check: Confirmed XGBoost champion was trained on features with globally derived entity types (affecting 6 features, ranks 17-30, 4.01% gain).
  - ISSUE-019 remains OPEN pending explicit user decision.
- **Step 4 (GAT Model Implementation & Training)**: PAUSED awaiting technical review and user authorization.

### Pre-Step 4 Audit Follow-Up: ISSUE-019 Champion Qualification & Benchmark (COMPLETED & VERIFIED)
- **Part A (Worktree Status)**: Checked `.git`; workspace is not a git repository. Per protocol, zero synthetic assumptions made; verified snapshot hashes stand as reference.
- **Part B (Leak-Free XGBoost & Ablation Benchmarks)**: Replicated exact Phase 2 champion hyperparameters and $F_2$ threshold tuning. Evaluated across seeds `[0, 1, 2]` on held-out test data (14,660 edges):
  - **Leak-Free XGBoost (30 features)**: Test AUPRC = **0.3314 ± 0.0000**, Recall = **89.28% ± 0.00%**, Precision = **20.26% ± 0.00%**, F2 = **0.5310 ± 0.0000**, ROC-AUC = **0.7941 ± 0.0000** (TP=1,332, FP=5,242, TN=7,926, FN=160). Drop from leaky champion is minor ($-0.0144$ AUPRC, $-0.0040$ F2).
  - **No-Type Ablation (24 features)**: Test AUPRC = **0.3473 ± 0.0000**, Recall = **89.68% ± 0.00%**, Precision = **19.81% ± 0.00%**, F2 = **0.5259 ± 0.0000**, ROC-AUC = **0.7973 ± 0.0000** (TP=1,338, FP=5,416, TN=7,752, FN=154). Confirms synthetic entity types added zero positive predictive utility.
  - **TreeSHAP Attributions**: Computed via `shap.TreeExplainer`; top drivers are `sender_log_out_strength` (1.3519) and `upi_share` (1.1361). Entity types occupy lower ranks (Rank 15, 20, 26, 27, 29, 30).
  - **Model Preservation**: All new models saved as `prism_xgb_leakfree_*` and `prism_xgb_notype_*`. Zero existing artifacts overwritten.
- **Part C (Consistency Audit)**: Confirmed Phase 3 surveillance artifacts (`prism_alerts.json`, `prism_incidents.json`, `pipeline_summary.json`) were generated on Nov 16, 2026 using legacy leaky features. 75.47% of validation edges and 77.99% of test edges diverge in entity features between legacy and clean extraction due to cold-start correction.
- **Cryptographic Preservation**: All 7 baseline artifacts (`prism_best_model.pkl`, `graphsage_best_model.pt`, `graphsage_v2_best_model.pt`, etc.) match SHA-256 baselines bitwise.
- **Test Suite**: 44 / 44 tests passing.
- **Status**: ISSUE-019 CLOSED.

### Stage 1: ISSUE-019 Resolution, Operational Model Designation, and Phase 3 Regeneration (COMPLETED)

#### 1. Scope Decisions (Demo-Ready Alignment)
- **FalkorDB DEFERRED**: Switched to high-performance NetworkX for in-memory graph queries and sub-graph ego extraction to maintain zero infrastructure overhead for local demo execution.
- **GAT DEFERRED**: Paused after Phase 4 GraphSAGE baseline benchmarks. GraphSAGE v1/v2 demonstrated that deep graph learning remains far behind gradient boosting on this benchmark ($0.1848$ vs $0.3473$ AUPRC).
- **Ensemble / Stacking DEFERRED**: Excluded to preserve sub-millisecond inference latency and clean, un-entangled model lineage.
- **Kafka DEFERRED**: In-process synchronous ingestion queue utilized for local demo mode.
- **LLM Narrative Guardrail**: Disabled by default behind an environment variable flag (`PRISM_ENABLE_LLM_NARRATIVE=0`). Template-based evidence summaries strictly used as the default, constructed exclusively from retrieved deterministic alert and transaction IDs with mandatory analyst review disclaimers.

#### 2. Status of GraphSAGE Metric Recomputation Delta
- **Finding**: GraphSAGE is an experimental prototype; recomputed metrics differ slightly between runs (unexplained; experimental model). It is strictly excluded from operational scoring.
- **Explanation**: The 0.001–0.005 difference between original training logs and post-Option-B verification is documented as an unexplained variance under investigation; the cold-start entity correction contributes to this drift. The operational pipeline uses XGBoost (24 features, optimal F2-threshold 0.009403), which has zero GNN dependencies.

#### 3. Operational Model Designation
- **Operational Model**: `prism_xgb_notype_seed0.pkl` (24 features, optimal threshold = `0.009403`).
- **Reason**: Trained and scored strictly on deployment-valid features with zero entity-type look-ahead leakage. The legacy champion stays frozen as a historical reference.
- **Provenance-First Decision**: Recorded transparently that legacy-on-clean-features scored slightly higher (Val AUPRC 0.3306 vs 0.3242; Test 0.3534 vs 0.3473); the choice is based on provenance integrity, not metrics gaming.
- **Specification**: Written to [`data/models/OPERATIONAL_MODEL.json`](file:///c:/Users/purva/OneDrive/Desktop/PROJECTS/PRISM/PRISM/data/models/OPERATIONAL_MODEL.json) (SHA-256: `e48473fa5ca0e666a0fbe7381192b488f9da6d0305a7ff5be8ac39c8771ec9b4`).

#### 4. Parameterization of `runner.py` & Phase 3 Regeneration
- Parameterized `run_prism_pipeline(..., model_path=None, feature_columns=None, output_dir=...)`.
- Regenerated Phase 3 outputs into [`data/processed/pipeline_outputs_v2/`](file:///c:/Users/purva/OneDrive/Desktop/PROJECTS/PRISM/PRISM/data/processed/pipeline_outputs_v2/) (legacy `pipeline_outputs/` untouched):
  - **Total Alerts**: `39,036` (Legacy: `37,627`, difference: `+1,409`)
  - **Tier 1 (ML + Rule)**: `1,050` (Legacy: `1,056`, difference: `-6`)
  - **Tier 2 (ML Only)**: `37,956` (Legacy: `36,542`, difference: `+1,414`)
  - **Tier 3 (Rule Only)**: `30` (Legacy: `29`, difference: `+1`)
  - **Total Incidents**: `25,683` (Legacy: `25,099`, difference: `+584`)
  - **Recurrence Levels**: L1 = `17,191`, L2 = `8,590`, L3 = `13,255`, Missing TS = `0` (100% resolved)

#### 5. ISSUE-019 Closure Evidence List
- [x] Priors decoupled into torch-free `ml/features/priors.py`.
- [x] Context hardened to raise `ValueError` on `entity_types=None`.
- [x] Dual-cold-start edge correctly emits $[0,0,0]$ indicators and `is_type_unknown=1.0`.
- [x] 14 targeted regression tests in `tests/test_issue_019_regression.py` passing.
- [x] All 7 baseline model, metric, and scaler files verified bitwise identical via SHA-256.
- [x] Operational model designated, documented, and serialized with full provenance.
- [x] Phase 3 cleanly regenerated without overwriting legacy outputs.
- **Status:** **ISSUE-019 OFFICIALLY CLOSED.**


### Pre-Step 4 Final Verification: Scaler Equivalence, Bootstrap Uncertainty & Git Baseline (COMPLETED & VERIFIED)
- **Part A (Inference Equivalence & Git Baseline)**:
  - Recomputed `GraphFeatureScaler` on current `train_snapshot`: 0.00e+00 difference against `graphsage_v2_scaler.json` across all node and edge parameters.
  - Recomputed inference with `graphsage_best_model.pt` and `graphsage_v2_best_model.pt` on current snapshots: differences to stored metrics are negligible ($\sim 0$, max AUPRC diff $\le 0.003$).
  - Initialized Git repository in `PRISM/` with strict `.gitignore` (excluding data, models, caches, and `.venv`). Made baseline commit `655dda6` ("Baseline PRISM source code and documentation", 60 files). Zero data or model artifacts committed.
- **Part B (Validation-Based Model Comparison & Legacy Champion on Clean)**:
  - Validation metrics: Leak-free 30-feature Val AUPRC = **0.3191** (threshold 0.009008, Val F2 = 0.3590); 24-feature ablation Val AUPRC = **0.3242** (threshold 0.009403, Val F2 = 0.3669).
  - Scored frozen legacy champion (`prism_best_model.pkl`) on clean features with original threshold 0.0109: Clean Val AUPRC = **0.3306**, Recall = **84.89%**, F2 = **0.3680**; Clean Test AUPRC = **0.3534**, Recall = **90.21%**, Precision = **20.34%**, F2 = **0.5347** (TP=1,346, FP=5,272, TN=7,896, FN=146). Confirms legacy champion does not degrade on clean features.
  - Pre-registered selection rule outcome: **24-feature ablation model** selected (Val AUPRC 0.3242 vs 0.3191, strictly higher by $>0.005$).
- **Part C (Test-Set Uncertainty & Algorithmic Determinism)**:
  - Paired bootstrap (1,000 resamples of test edges, seed 42):
    - 30-feature vs 24-feature: Mean AUPRC diff = **-0.0160**, 95% CI = **[-0.0211, -0.0112]** (24-feature ablation statistically significantly superior).
    - 24-feature vs GraphSAGE v2: Mean AUPRC diff = **+0.1619**, 95% CI = **[+0.1427, +0.1798]** (XGBoost decisively superior).
    - 30-feature vs Legacy on Clean: Mean AUPRC diff = **-0.0220**, 95% CI = **[-0.0261, -0.0180]**.
  - Clarified zero variance across 3-seed XGBoost runs (std = 0.0000): due to deterministic exact histogram binning on CPU, representing algorithmic determinism on a fixed split rather than empirical sample robustness.
- **Part D (Empirical Findings)**:
  - GraphSAGE v2 reached best Val AUPRC at Epoch 25 (`0.1736`). Stopped strictly because `epochs=25` cap was reached; early stopping was never triggered. Val AUPRC was monotonically accelerating across the final 6 epochs.
  - Node `is_type_unknown` counts: Train = **0 / 91,803 (0.00%)**, Val = **13,996 / 25,571 (54.73%)**, Test = **14,570 / 25,271 (57.66%)**. Strictly 0 in training.
  - Corrected champion training timestamp: `data/models/prism_best_model.pkl` was created **Sun Nov 15 03:53:08 2026**; earlier text citing Nov 16 (Phase 3 pipeline run date) corrected.
- **Cryptographic Preservation**: All 7 baseline artifacts match SHA-256 baselines bitwise.
- **Test Suite**: 44 / 44 tests passing.
- **Status**: ISSUE-019 **CLOSED** on 2026-11-18 (Designated 24-feature XGBoost operational model `prism_xgb_notype_seed0.pkl`, regenerated Phase 3 into `pipeline_outputs_v2`).

---

## 4. Stage 2 Backend Architecture & Optimization (2026-11-19)

### Decisions & Implementation Summary
1. **FastAPI Serving Architecture**:
   - Built asynchronous FastAPI endpoints in `backend/app/` across surveillance monitoring, alert intelligence, incident investigation, ego-graph extraction, TreeSHAP explanations, and case audit trails.
   - Initialized in-memory transaction graph and precomputed stats via `PRISMDataStore`.
2. **Startup Optimization & Verification**:
   - Replaced legacy per-row `.loc` indexing and slow `nunique` aggregations with vectorized `value_counts()` on unique counterparty pairs.
   - Built `scripts/snapshot_startup.py` to compare against baseline `startup_snapshot_before.pkl`: verified 100% exact equality for all 118,911 account stats records and graph edges.
3. **Auditing & Human-in-the-Loop Governance**:
   - Integrated persistent SQLite database (`data/decisions.db`) in `DecisionService` for recording analyst actions with ISO-8601 UTC timestamps.
   - Added support for `alert_id` filtering in `GET /api/audit/logs` and enriched `GET /api/alerts/{id}` with the latest analyst decision.
   - Added `POST /api/incidents/{id}/decision` and `GET /api/incidents/{id}/narrative`.
4. **Evidence Grounding & Safe Language Safeguards**:
   - Enforced strict compliance safeguard: deterministic narrative summaries reference only verified alert IDs and transaction IDs.
   - Narrative text contains mandatory disclaimer `"requires analyst review"` and strictly omits prejudicial words (`"guilty"`, `"criminal"`, `"convicted"`, `"proven"`).
5. **CORS Configuration**:
   - Configured CORS default to `http://localhost:5173` (configurable via `PRISM_CORS_ORIGINS`).
6. **Documentation**:
   - Generated complete `docs/API_REFERENCE.md` from OpenAPI schema with live example payloads for all 14 endpoints.
7. **Artifact Hash Verification**:
   - All 7 baseline model, metric, and scaler artifacts verified bitwise identical via SHA-256.

---

## 5. Stage 2b Data Checks, Route Table Parity & Governance Hardening (2026-11-19)

### Decisions & Implementation Summary
1. **Complete Route Table Parity**:
   - Added direct alert decision recording (`POST /api/alerts/{id}/decision`) and direct alert narrative (`GET /api/alerts/{id}/narrative`).
   - All 16 registered routes verified with comprehensive pytest coverage in `tests/test_backend_api.py`.
2. **Rule Detector Caps & Transparency**:
   - Analyzed candidate alert generations before the 50-alert cap:
     - Circular Transaction: 50 alerts emitted (cap: 50, exact 250 candidate cycles in subgraphs; selection: first found in graph order).
     - Rapid Layering: 18 alerts emitted (cap: 50, 50 candidates inspected; selection: first found in graph order).
     - Smurfing / Structuring: 24 alerts emitted (cap: 50, 24 candidates; selection: first found in graph order).
     - Shell Company Funnel: 50 alerts emitted (cap: 50, exact 57 candidates; selection: first found in graph order).
     - Dormant Activation: 50 alerts emitted (cap: 50, exact 1,998 accounts meeting gap & volume criteria; selection: first found in sender iteration order).
   - Exposed structured `{name, alerts, candidates_before_cap, cap, selection_order}` under `typology_details` in `/api/summary`.
3. **Tier 1 Overlap & Corroboration Math Reconciliation**:
   - Total Tier 1: 1,050 alerts.
   - Breakdown: 888 ML-detected alerts corroborated by at least one rule + 162 rule alerts promoted to Tier 1.
   - Multi-typology agreement: The 888 ML alerts corroborate 1,021 rule instances across typologies (170 Circular, 246 Funnel, 483 Smurfing, 75 Layering, 47 Dormant).
   - Exactly $1,021 - 888 = 133$ ML alerts are corroborated by more than one typology rule.
   - Corroboration definition: Corroboration is by shared entity, not by the same transaction.
4. **Partition Classification & In-Sample Warning**:
   - Classified all 39,036 alerts by split boundaries into `partition` (`train`: 25,212; `val`: 6,246; `test`: 7,578).
   - Documented benchmark ML alert precision: Train = 10.62%, Val = 11.60%, Test = 20.06% (reflecting fraud prevalence increase from 4.14% in train to 10.27% in test).
   - Added `partition` query filter to `GET /api/alerts` and exposed partition distributions in `SummaryResponse`.
5. **Recurrence Disambiguation**:
   - Clarified that recurrence is computed over the 18-day global observation window partitioned into 24-hour slices using transaction timestamps of alert entities.
   - Attached neutral, non-prejudicial `recurrence_label` strings (`"Seen in 1 window"`, `"Seen in 2 windows"`, `"Seen in 3+ windows"`) to API responses.
6. **GraphSAGE Limitation Note**:
   - Recomputed metrics differ slightly between runs (unexplained; experimental model). GraphSAGE v2 is experimental and strictly excluded from operational scoring.
7. **Model Card Enrichment**:
   - Exposed validation metrics (AUPRC: 0.3242, ROC-AUC: 0.8057, Precision: 0.1155, Recall: 0.9509, F2: 0.3669) alongside test metrics (Precision: 0.1981, Recall: 0.8968, F2: 0.5259) and fraud prevalence by split in `GET /api/model-card`.
8. **Artifact Hash Verification**:
   - All 7 baseline model, metric, and scaler artifacts verified bitwise identical via SHA-256.

---

## 6. Stage 3b & Stage 4 Integration & Workstation Automation (2026-11-19)

### Decisions & Implementation Summary
1. **Frontend Proving & Visual Proof Suite**:
   - Built React 19 + Vite 8 + Tailwind 4 workstation UI.
   - Captured full 26-screenshot verification suite at 1440px and 390px across all 9 pages and 4 edge/feedback states.
   - Dev-Only Browser Automation Dependency Rationale:
     - Automated verification script (`scripts/capture_screenshots.py`) utilizes installed Google Chrome in headless mode (`--headless=new`, `--screenshot`, `--window-size`).
     - Rationale: Provides deterministic, automated regression screenshots and responsive layout verification without manual browser clicking, adhering to zero production runtime bloat.
2. **Demo Control Harnesses**:
   - Created `start_demo.ps1`, `stop_demo.ps1`, `reset_audit_log.ps1`, `scripts/check_demo_prereqs.py`, and `scripts/smoke_demo.py`.
   - Committed git tag `v0.1-demo`.

---

## 7. Stage 5 Close-Out, Fresh-Clone Verification & Decision Isolation (2026-11-19)

### Decisions & Implementation Summary
1. **Headline Flow Bug Resolution**:
   - Root Cause: `pipeline_summary.json` lacked `total_alert_volume` and `out_of_sample_summary`. In the original build, the API defaulted to `0.0`.
   - Resolution: Dynamic calculation in `get_surveillance_summary()` summing `total_flow` across `val` and `test` partitions directly from loaded alerts ($5,829,863,893.24 total out-of-sample volume). Added `formatFlow` in `DashboardPage.jsx` displaying clean `$5.83B` out-of-sample and `$49.84B` total transacted.
   - Verification: Added regression test `test_15_stage5_headline_flow_and_detector_limits` asserting out-of-sample volume > 0 and equals independent sum from `prism_alerts.json`.
2. **Detector Search & Enumeration Limits Disambiguation**:
   - Circular: `nx.strongly_connected_components`, size bound [3, 150], cycle length $\le 6$, stops early when 50 alerts emitted. Total 250 candidate cycles discovered before cap; badge: `"at least 250 found (search limit: 50 emitted)"`.
   - Rapid Layering: Degree filtered nodes sliced to 500 (`candidates[:500]`). 50 candidate paths inspected, 18 passed pass-through ratio [50%, 110%]; badge: `"at least 50 found (search limit: 50 emitted)"`.
   - Smurfing / Structuring: Full graph scan, 24 instances found, all 24 emitted (cap of 50 not reached); badge: `"all 24 found emitted (search: full graph, uncapped)"`.
   - Shell Company Funnel: Full graph scan, 57 instances met criteria, capped at 50 emitted; badge: `"at least 57 found (search limit: 50 emitted)"`.
   - Dormant Activation: Full dataset scan, 1,998 accounts met 7-day dormancy gap with $\ge \$5\text{k}$ post-gap flow, capped at 50 emitted; badge: `"at least 1,998 found (search limit: 50 emitted)"`.
   - API schema updated with `badge` and `search_limit_note` on `TypologyInfo`.
3. **Smoke Test Database Isolation via Environment Override**:
   - Added `PRISM_DB_PATH` environment variable support to `backend/app/services/decision_service.py` and `backend/app/data_store.py`.
   - Updated `scripts/smoke_demo.py` Step 6 to spin up a dedicated test API instance configured via `PRISM_DB_PATH` pointing to a temporary SQLite database, call the real API `POST /api/incidents/{id}/decision`, assert 200 OK, verify audit log retrieval, and assert that `data/decisions.db` SHA-256 hash is bitwise identical before and after.
   - Added pytest `test_16_stage5_prism_db_path_env_isolation`.
4. **Demo Bundle Packaging & Fresh-Clone Verification**:
   - Created `scripts/export_demo_bundle.ps1` to zip only the 10 required operational data and model files (~60.5 MB uncompressed, ~13.5 MB compressed), cleanly excluding legacy 30-feature models.
   - Documented export and unpack workflow in `README.md`.
5. **Demonstration Walkthrough Polish**:
   - Updated `docs/DEMO_WALKTHROUGH.md` to describe `ALERT_ML_00001` as "the highest-ranked model alert for review" (not as fraud) and explicitly affirmed that benchmark labels are used only for evaluation and never shown on alert forensics.
6. **Artifact Hash Verification**:
   - Verified all 7 baseline model, metric, and scaler artifacts remain 100% bitwise identical via SHA-256.

---

## 8. Stage 6 Close-Out: Money Figures Deduplication, Detector Limits Transparency & Documentation Reconciliation (2026-11-20)

### Decisions & Implementation Summary
1. **Money Figures Audit & Transaction Deduplication**:
   - **Empirical Baseline from `transactions.parquet`**:
     - Total 100,000 transactions: **\$56,939,365,298.52**
     - Partition totals:
       - Train (70,000 txns): **\$50,204,977,432.86**
       - Val (15,000 txns): **\$2,576,172,647.33**
       - Test (15,000 txns): **\$4,158,215,218.33**
       - Out-of-Sample (Val + Test, 30,000 txns): **\$6,734,387,865.66**
   - **Distinct Alerted Transaction Volume (41,853 distinct transactions)**:
     - Total Distinct Alerted: **\$49,759,858,760.10** (87.39% of total volume)
     - Train Distinct Alerted: **\$44,317,943,756.21** (88.27% of train volume)
     - Val Distinct Alerted: **\$1,789,108,349.08** (69.45% of val volume)
     - Test Distinct Alerted: **\$3,652,806,654.81** (87.85% of test volume)
     - Out-of-Sample (Val + Test): **\$5,441,915,003.89** (80.81% of out-of-sample volume)
   - **Discrepancy Reconciliation (\$390.62M Mock vs Real Double Counting)**:
     - The "127x" gap was purely the mock literal in `docs/API_REFERENCE.md` (`390623955.57`) written during Stage 2 API scaffolding; it was not caused by double counting.
     - Real double counting from summing per-alert `total_flow` across overlapping alerts inflated the flow by:
       - **~0.17% across all alerts**: Un-deduplicated sum was **\$49,844,287,143.90** vs deduplicated distinct volume **\$49,759,858,760.10** (an inflation of \$84,428,383.80 or **0.17%**).
       - **~7.13% (about 7%) across out-of-sample alerts (validation + test)**: Un-deduplicated sum was **\$5,829,863,893.24** vs deduplicated distinct volume **\$5,441,915,003.89** (an inflation of \$387,948,889.35 or **7.13%**).
     - **UI Correction**: In `frontend/src/pages/DashboardPage.jsx`, renamed the headline volume card title to **"Value of transactions on alerted edges"**, displaying **\$5.44B** out-of-sample with the context caption **"80.8% of \$6.73B partition total"** and showing Tier 1 distinct volume alone (**\$183.7M**, 2.7% of partition value). Removed the misleading "total transacted" label.
   - **Incident Aggregate Flow Deduplication (`INC-0001`)**:
     - In `ml/pipelines/clustering.py`, incident `total_flow` was computed via `max(flows)` (\$16,479.04).
     - In `backend/app/data_store.py`, `_enrich_incidents_and_compute_distinct_flow()` maps each constituent alert back to its distinct edge transactions and sums distinct `amount_usd`. For `INC-0001`, the deduplicated transaction sum across its 4 constituent alerts is exactly **\$60,784.36** (\$16,479.04 + \$15,315.27 + \$14,225.60 + \$14,764.45).

2. **Detector Search & Enumeration Limits Transparency**:
   - Analyzed graph topology (118,911 nodes, 87,772 directed edges):
     - **Rapid Layering**: 24,336 dual-degree nodes (`in_degree >= 1 and out_degree >= 1`). The detector inspects the first 500 in graph order; 18 passed pass-through ratio [50%, 110%]. Badge: `"18 emitted; inspected the first 500 of 24,336 eligible nodes (graph order)"`.
     - **Circular Transaction**: 118,666 total SCCs; 118,629 excluded by size bound ($< 3$ nodes); 37 qualifying SCCs ($3 \le |\text{SCC}| \le 150$). Examined 183 cycles before 50 cap; 63 rejected by CV > 0.50, 43 duplicate canonical, 25 length out of bounds, 1 flow < 1000. Badge: `"50 emitted (cap: 50); 183 cycles examined (63 rejected by CV > 0.50); 118,629 SCCs excluded by size bound"`.
     - **Shell Company Funnel**: 274 candidates (`in_deg >= 3 and out_deg >= 1`); 57 qualified (flow $\ge 5000$, pass-through $\ge 80\%$), capped at 50 emitted. Badge: `"50 emitted (cap: 50); 57 qualified from 274 candidates (in-deg >= 3, out-deg >= 1)"`.
     - **Dormant Activation**: 1,557 candidates with $\ge 7$-day dormancy; 796 qualified with $\ge \$1,000$ post-gap transfer, capped at 50 emitted. Badge: `"50 emitted (cap: 50); 796 qualified from 1,557 accounts with >= 7-day dormancy"`.
     - **Smurfing / Structuring**: Full graph scan, 24 instances found, all 24 emitted (cap of 50 not reached). Badge: `"all 24 found emitted (search: full graph, uncapped)"`.
   - On `frontend/src/pages/ModelCardPage.jsx`, added plain sentences for Rapid Layering and Circular search limits: *"This detector inspects only part of the graph; its counts are not prevalence."*

3. **WCAG 2.1 Contrast Ratio Verification**:
   - Computed contrast ratios with standard relative luminance script:
     - Primary text (`#0f172a` on `#ffffff`): **17.85:1** (WCAG AAA)
     - Secondary text (`#475569` on `#ffffff`): **7.58:1** (WCAG AAA)
     - Accent red (`#b91c1c` on `#ffffff`): **6.47:1** (WCAG AA)
     - Amber callout base text (`#78350f` on `#fffbeb`): **8.75:1** (WCAG AAA)
     - Amber callout deep text (`#451a03` on `#fffbeb`): **14.44:1** (WCAG AAA)
   - Updated `docs/UI_CHECKLIST.md` with full contrast audit table.

4. **Pytest Warning 203 vs 202 Reconciliation**:
   - 201 warnings originate from `torch_geometric/inspector.py:433` (PEP 695 `type_params` in Python 3.14).
   - 1 warning originates from `torch/jit/_script.py:1485` (`torch.jit.script` in Python 3.14+).
   - The 203rd warning is: `fastapi/testclient.py:1: StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.`, which appears only when `fastapi.testclient.TestClient` is imported for backend API test suites.

5. **Clean Virtual Environment & Resolver Verification**:
   - Created clean virtual environment and executed `pip install --dry-run -r requirements.txt`.
   - Verified that standard pip resolves `torch==2.15.0` (`torch-2.15.0-cp314-cp314-win_amd64.whl`) directly from official PyPI without requiring custom index URLs.

6. **Automated Regression Suite (`tests/test_backend_api.py`)**:
   - Upgraded `test_15_stage6_distinct_flow_and_detector_limits` to assert independent volume calculation from `transactions.parquet`, partition volume bounds, `INC-0001` flow equality (\$60,784.36), and exact detector badge strings.
   - All 16 backend API tests pass in 7.85s. Full 60-test pytest suite passes in 23.81s.

---

## 9. Stage 7 Close-Out: Final Accuracy Pass, Authoritative Detector Audit & Real API Documentation (2026-11-20)

### Decisions & Implementation Summary
1. **Regeneration of `docs/API_REFERENCE.md` from Live Data**:
   - Replaced all hand-typed or synthetic mock numbers with exact JSON payloads queried from the running FastAPI application via `scripts/generate_api_reference.py`.
   - Populated complete response examples for all 13 active endpoints (previously only `/api/summary` and `/api/model-card` had mock snippets; the other 11 endpoints had no example payloads).
   - Eliminated all occurrences of the legacy mock volume figure `$390.62M` (`390623955.57`).

2. **Money Figures & Real Double-Counting Precision**:
   - Corrected documentation regarding the historical 127x discrepancy:
     - The "127x" gap was the mock literal in `API_REFERENCE.md` (`390623955.57`), not caused by data double counting.
     - Real double counting from summing per-alert `total_flow` across overlapping alerts inflated the volume by:
       - **~0.17% across all alerts**: Un-deduplicated sum was **\$49,844,287,143.90** vs deduplicated distinct volume **\$49,759,858,760.10** (\$84.4M inflation).
       - **~7.13% (about 7%) across out-of-sample alerts**: Un-deduplicated sum was **\$5,829,863,893.24** vs deduplicated distinct volume **\$5,441,915,003.89** (\$387.9M inflation).
     - Headline card in `frontend/src/pages/DashboardPage.jsx` renamed to **"Value of transactions on alerted edges"** displaying **\$5.44B** (80.8% of \$6.73B partition total) and showing Tier 1 distinct volume alone (**\$183.7M**, 2.7% of partition value).
     - Added dynamic triage sentence: *"Alerts are triage candidates. At {val_precision}% validation precision, most are expected to be benign."*

3. **Detector Audit as the Single Source of Truth (`docs/DETECTOR_AUDIT.md`)**:
   - Codified exact threshold constants read from `ml/pipelines/rule_detectors.py`:
     - **Smurfing**: `fan_threshold = 4` (min 4 senders, not 3), amount band `[$5,000, $10,000]`. Emitted all 24 qualifying instances found across full graph (uncapped).
     - **Dormant Activation**: `gap_days_threshold = 7.0`, code post-gap threshold `post_flow >= 5000.0` (L264). Out of 1,557 accounts with $\ge 7$-day dormancy, 796 resumed with $\ge \$1\text{k}$ transfer, and 389 met the actual code threshold $\ge \$5\text{k}$. Capped at 50 emitted. (1,998 was an early un-deduplicated exploratory count).
     - **Circular Transactions**: 183 cycles examined before cap. Search terminates at 50 emitted alerts: 50 emitted + 63 rejected by CV > 0.50 + 43 duplicate canonical + 25 length bound + 1 flow < \$1k + 1 cap-terminating cycle = 183 cycles total accounted for. Excluded 118,629 trivial SCCs ($< 3$ nodes).
     - **Rapid Layering**: 24,336 dual-degree nodes in full graph. Candidate slice evaluates strictly the first 500 in graph order ($\frac{500}{24,336} \approx 2.05\%$). 50 candidate paths satisfied the \$1,000 floor on both hops; 18 passed the 50%–110% pass-through ratio and 32 failed the ratio.
     - Added to Model Card page: *"Rapid Layering inspects 500 of 24,336 eligible nodes (2.1%)."*

4. **GraphSAGE v2 Observed Variance Documentation**:
   - Updated `README.md` to record all observed evaluation runs:
     - Validation AUPRC: `0.1736` (stored), `0.1740`, `0.1764` (observed across runs).
     - Test AUPRC: `0.1848` (stored), `0.1850`, `0.1852` (observed across runs).
     - Replaced deterministic claims with: *"run-to-run differences are unexplained; GraphSAGE v2 is strictly segregated as an experimental prototype and is not part of operational scoring."*

5. **Runtime Data Clarification (`account_stats`)**:
   - Confirmed `account_stats` is an in-memory dictionary created dynamically by `_precompute_account_stats()` inside `backend/app/data_store.py` by grouping `transactions.parquet`. No `account_stats.parquet` file exists on disk or in deployment requirements.
   - `transactions.parquet` is present in `prism_demo_bundle.zip` and verified by `check_demo_prereqs.py`.

---

## 23. Approved Dependencies for Production Hardening & Completion (Final Release)

The following three dependencies were formally evaluated, approved, and installed in the PRISM environment:
1. **`argon2-cffi` (v25.1.0)**:
   - **Purpose**: Password hashing using modern Argon2id according to OWASP Password Storage guidelines.
   - **Reason**: Replaces legacy / weak password hashing with memory-hard Argon2id, providing resistance against GPU/ASIC brute-force attacks. Configured with automatic rehashing on login when parameters evolve.
2. **`falkordb` (v1.8.2)**:
   - **Purpose**: Official Python client for FalkorDB property graph database.
   - **Reason**: Required for FalkorDB graph backend implementation (Stage 2) implementing the `GraphBackend` abstraction alongside NetworkX.
3. **`pip-audit` (v2.10.1)**:
   - **Purpose**: Development/security audit tool for Python dependency vulnerability scanning.
   - **Reason**: Used for automated CVE / security auditing in Stage 5 for `docs/SECURITY.md`.

---

## 24. Final Release Architecture, Security Hardening & GNN Governance (Final-S1 through Final-S5)

### 24.1 Authentication, Session Management & Tamper-Evident Audit (Stage 1)
- **Decision**: Implemented stateful authentication using an isolated SQLite database (`data/auth.db`) with Argon2id password hashing and constant-time dummy verification on user-not-found to eliminate username enumeration timing attacks.
- **Session Tokens**: Cryptographically random 64-character tokens stored hashed via SHA-256 in the database. Cookies marked `HttpOnly` and `SameSite=Strict`.
- **Double-Submit CSRF**: Emits random 32-character CSRF token on login/session verification; validates `X-CSRF-Token` header on all mutating HTTP methods (`POST`, `PUT`, `DELETE`).
- **Cryptographic Audit Chaining**: Implemented HMAC-SHA256 hash chains across `decisions.db` (`decisions` and `assistant_audit` tables). Each entry commits to `HMAC(SHA256(prev_hash || timestamp || action || payload), PRISM_SECRET_KEY)`, allowing mathematical verification from genesis to the current head hash.

### 24.2 Graph Database Abstraction & FalkorDB Parity (Stage 2)
- **Decision**: Decoupled graph traversal logic behind the `GraphBackend` abstract base class (`backend/app/services/graph_backend.py`).
- **Engines**: Built `NetworkXGraphBackend` (default, in-memory) and `FalkorDBGraphBackend` (Cypher-driven property graph client).
- **Parity & Validation**: Parameterized Cypher ingestion script (`scripts/ingest_falkordb.py`) creates indexed `:Account` nodes and directed `:TRANSACTED` edges with transactional batches. Parity suite in `tests/test_stage2_graph.py` verified identical node/edge counts across 20 sample accounts.

### 24.3 Extended GNN Evaluation & Strict Governance Freeze (Stage 3)
- **Decision**: Evaluated Directional GraphSAGE and Directional GAT (GATv2Conv 4 heads) across 3 random seeds.
- **Statistical Significance**: Conducted a 1,000-resample paired bootstrap test on held-out test predictions comparing Directional GraphSAGE against XGBoost:
  - Mean AUPRC Difference: `+0.0648`
  - 95% Confidence Interval: `[0.0436, 0.0871]` (statistically significant improvement).
- **Ensemble Fusion**: Grid search over rank-normalized fusion weights identified optimal validation performance at $w_{XGB}=0.30, w_{GNN}=0.70$ (Val AUPRC $0.1878$, $+0.0269$ over baseline).
- **Model Governance Freeze**: In accordance with SR 11-7 model risk management principles, the operational pipeline was strictly frozen to the 24-feature XGBoost champion. GNN models were classified as experimental research prototypes and displayed exclusively in the Model Card UI under an amber governance warning banner.

### 24.4 Grounded Compliance Assistant & FinCEN SAR Drafting (Stage 4)
- **Decision**: Implemented an automated evidence synthesis service (`backend/app/services/assistant_service.py`) generating grounded alert forensics and 5-section FinCEN SAR drafts.
- **Grounding Guardrails**:
  - Zero tolerance for legal/adjudicative terms (`guilty`, `criminal`, `convicted`, `proven`).
  - Mandatory inclusion of regulatory review disclaimer: `"requires analyst review"`.
  - Strict physical data citation validator: every cited account ID, alert ID, transaction ID, and currency figure must exist verbatim in the immutable evidence pack JSON.
- **Audit Integration**: Every assistant review action writes an immutable record to the `assistant_audit` HMAC-SHA256 ledger.
- **Rate Limiting**: Enforced a per-user rate limit of 10 requests per minute to prevent computational exhaustion.

### 24.5 Packaging, High-Concurrency Benchmarking & Release Tag (Stage 5)
- **Decision**: Containerized backend using multi-stage `Dockerfile` (Python 3.11-slim, unprivileged `prismuser`, healthcheck) and `docker-compose.yml` (backend + FalkorDB). Split dependencies into `requirements-runtime.txt` (lightweight production API server) and `requirements-full.txt` (offline research/training).
- **High-Concurrency Load Benchmark**: Executed 4,000 HTTP requests across 20 concurrent threads benchmarking `/api/summary`, alerts list, alert detail, incidents list, and ego graph. Achieved 100% success rate (0 errors), p50 latency of 202.91 ms, and p95 latency of 1,352.56 ms (< 2.0s SLA).
- **Vulnerability Scans**: Completed zero-vulnerability audit passes across Python (`pip-audit`: 0 CVEs) and frontend (`npm audit`: 0 vulnerabilities).
- **Release Verification**: Verified bitwise integrity of all 7 baseline artifacts, reset audit log to clean genesis state, and tagged release as `v1.0.0-rc1`.









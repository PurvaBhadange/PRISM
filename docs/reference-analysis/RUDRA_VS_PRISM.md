# RUDRA vs PRISM — Comparative Analysis & Strategic Differentiation

> **Document Version:** 1.0.0  
> **Reference Baseline:** InnovAstra_Falkor (RUDRA Investigator)  
> **Target Project:** PRISM (Predictive Risk Intelligence & Suspicious Transaction Monitoring)

---

## 1. High-Level Comparison Matrix

| Architectural Dimension | RUDRA (Reference Project) | PRISM (Our Project) |
|---|---|---|
| **Primary Project Identity** | Graph-native agent investigation system built for a graph hackathon (WeMakeDevs $\times$ FalkorDB). | **ML-First Financial Crime Intelligence Platform** combining deep data science with graph analytics and governed AI. |
| **Development Priorities** | Graph-heavy and agent-focused: graph traversals, MCP tools, and LLM reasoning loops. | **60% ML & Data Science**, **25% AI & Generative AI**, **15% Graph Analytics**. |
| **ML Lifecycle Implementation** | ML models (XGBoost, GraphSAGE, TGN) are static, pre-trained artifacts primarily used to populate edge scores on the graph. | Complete, transparent, reproducible ML lifecycle: exploratory data analysis, leakage-safe feature engineering, cross-validation, hyperparameter tuning, model comparison, and threshold optimization. |
| **Data Science Depth** | Minimal public EDA; single-script feature generation; fixed 30-feature vector. | Systematic EDA, distribution analysis, class imbalance benchmarking, modular feature extraction pipelines, and automated data quality checks. |
| **Decision Thresholding** | Fixed $F_2$ threshold ($\beta=2.0$) computed during initial pipeline run and stored statically. | Configurable, mathematically grounded threshold tuning at $F_2$ with precision-recall curve trade-off analysis and risk-tiered operating points. |
| **Model Explainability** | SHAP `TreeExplainer` computed on-demand for individual alerts via an endpoint. | Deep explainability integrated across the UI and agent: global feature importance, local SHAP waterfall attributions, and counterfactual risk explanations. |
| **Graph Technology Role** | Primary load-bearing component: system fails completely without FalkorDB. | Vital structural and investigative layer: provides topological features to the ML models, runs temporal-causal tracing, and surfaces collusion networks. |
| **Generative AI & Agent Role** | Agent loops directly through 19 MCP graph tools to produce an investigative narrative. | Evidence-grounded investigator assistant that synthesizes ML risk predictions, SHAP attributions, and graph traces under deterministic policy gates. |
| **Backend Architecture** | Large monolithic FastAPI file (`main.py`, ~1,970 lines) loading global in-memory state dictionaries. | Modular, clean-architecture FastAPI backend organized by domains (`api/`, `core/`, `services/`, `models/`). |
| **Frontend Architecture** | 24 pages in React 19 + Tailwind 4, oriented around graph and agent exploration. | Streamlined, investigator-centric React application emphasizing model diagnostics, risk scoring, explainability, graph journeys, and case auditing. |

---

## 2. Core Capabilities to Reproduce

PRISM will reproduce the following verified, high-value mechanisms from RUDRA:

1. **ML-Led, Rule-Corroborated Tiered Detection**:
   - The ML edge classifier acts as the primary fraud detector.
   - Heuristic typologies corroborate ML detections into **Tier 1** (ML + Rule agreement), **Tier 2** (ML-only anomaly), and **Tier 3** (Clean Rule typology).
2. **Recall-Favouring $F_2$ Operating Point**:
   - Setting the decision threshold at $\beta=2.0$ to ensure financial crime surveillance prioritizes high recall over standard $F_1$ balance.
3. **GraphSAGE Edge-Feature Fusion**:
   - Concatenating the tabular feature vector $x_{uv}$ directly with node embeddings $z_u, z_v$ in the GNN edge classifier head, which lifted AUPRC from $\sim 0.13$ to $0.62$.
4. **Temporal-Causal Fund Tracing**:
   - Multi-hop tracing in Cypher enforcing chronological forward ordering ($t_{i+1} > t_i$) and fund conservation ($50\% \le A_{i+1}/A_i \le 110\%$).
5. **Transitive Collusion Rings**:
   - Union-Find / graph traversal over shared device, IP, and KYC identifiers to detect mule networks without direct monetary transfers.
6. **Deterministic Policy Enforcement (P0–P4)**:
   - Floor safety preventing AI from closing cases; precedent memory checking prior human supervisor decisions.
7. **Cryptographic Case Audit Trail**:
   - Tamper-evident SHA-256 hash chaining of every case event in SQLite.
8. **One-Click FIU Reporting Package**:
   - Automated export containing STR XML, ReportLab SAR PDF, subgraph JSON, transaction chain CSV, and the audit log.

---

## 3. Features to Simplify or Refactor

1. **Monolithic Backend State**:
   - *RUDRA*: Uses a massive global `state` dictionary populated inside `backend/main.py`.
   - *PRISM Refactor*: Uses dependency injection, modular services (`TransactionService`, `MLService`, `GraphService`, `AgentService`), and typed Pydantic schemas.
2. **Over-Coupled Cypher Invocations**:
   - *RUDRA*: 1,200 lines of raw Cypher in a single `queries.py` file.
   - *PRISM Refactor*: Categorized Cypher repositories separated into schema, traversals, algorithms, and audit memory.
3. **UI Page Proliferation**:
   - *RUDRA*: Contains 24 separate frontend page routes, resulting in fragmented user journeys.
   - *PRISM Refactor*: Consolidates workflows into cohesive, goal-driven dashboards: Transaction Monitoring, Model Studio & Explainability, Graph Investigation & Fund Journey, AI Investigator Workbench, and Supervisor Case Approvals.
4. **Redundant Tabular Baselines**:
   - *RUDRA*: Includes a separate IEEE-CIS dataset loader and baseline script disconnected from the main graph platform.
   - *PRISM Simplification*: Focuses deeply on the primary AML benchmark (IBM AML) and PaySim, eliminating disjointed side-projects.

---

## 4. Features to Implement Independently (PRISM Differentiators)

1. **Comprehensive ML Lifecycle & Studio**:
   - Systematic EDA dashboards displaying class imbalance ratios, transaction amount distributions, night/weekend transfer patterns, and correlation matrices.
   - Automated evaluation comparing Baseline Logistic Regression, Random Forest, XGBoost, and Graph Neural Networks across Precision, Recall, $F_1$, $F_2$, and AUPRC.
2. **Interactive SHAP Interpretability**:
   - Native integration of local waterfall plots and global summary beeswarm plots into the investigation UI, showing investigators exactly why a transaction was flagged.
3. **Dynamic Threshold Tuning**:
   - Interactive threshold simulator allowing risk officers to adjust the operating point ($\beta$) and immediately visualize the projected impact on alert volumes and recall.
4. **Enhanced Evidence Grounding**:
   - Strict citation checking where every claim made by the LLM is programmatically mapped to specific transaction IDs and verified against the database.
5. **Clean Modular Codebase**:
   - Independent implementation of all models, preprocessing pipelines, backend routes, and frontend views without copy-pasting reference code.

---

## 5. Summary Statement of Distinction

PRISM does not aim to reinvent the wheel where RUDRA established sound engineering patterns (such as $F_2$ thresholding, FalkorDB multigraph schemas, and deterministic policy rails). 

However, whereas RUDRA is fundamentally a **graph hackathon project centered on an LLM agent querying FalkorDB**, PRISM is an **enterprise-grade, ML-first financial crime intelligence platform** where machine learning rigor, data science experimentation, and explainable decision-making form the foundation upon which graph analytics and AI agents operate.

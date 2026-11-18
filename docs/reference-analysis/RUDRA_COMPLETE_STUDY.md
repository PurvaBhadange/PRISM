# Comprehensive Architectural Study of RUDRA

> **Reference System:** InnovAstra_Falkor (RUDRA Investigator)  
> **Repository:** `https://github.com/VedantMoghe16/InnovAstra_Falkor`  
> **Analyzed Version:** `data-v1` tag / commit baseline  
> **Author:** PRISM System Architecture & Research Team

---

## 1. Executive Overview & Problem Context

RUDRA is an anti-money laundering (AML) and financial crime intelligence platform engineered to replace slow, legacy T+1 batch fraud surveillance with real-time, graph-native, and ML-driven transaction monitoring.

### Regulatory and Operational Context
In traditional banking environments (notably Indian Public Sector Banks following Reserve Bank of India mandates and PMLA guidelines):
- Transaction monitoring runs via nightly batch SQL jobs, allowing illicit funds to be layered and cashed out within minutes of transfer.
- Rule-based detection systems generate overwhelming volumes of false positives (often >95% false alert rates), leading to investigator burnout.
- Disconnected alerts require manual tracing across disjointed relational tables, taking analysts up to 6 hours per Suspicious Transaction Report (STR).
- ML models deployed in production are often opaque black-boxes, failing regulatory requirements where the exact evidentiary chain of reasoning must be defended before the Financial Intelligence Unit (FIU).

### RUDRA's Solution
RUDRA addresses these bottlenecks by:
1. Performing **sub-millisecond edge-level transaction scoring** using an XGBoost gradient-boosted classifier combined with Graph Neural Networks (GraphSAGE, GAT, TGN).
2. Implementing an **ML-led, rule-corroborated detection tiered architecture** that elevates entity recall from ~17% to ~67%.
3. Modeling all counterparties and transfers inside a **FalkorDB property multigraph**, enabling sub-second multi-hop fund-flow tracing and cyclic cycle detection.
4. Deploying an **evidence-grounded Autonomous Investigator Agent** over the Model Context Protocol (MCP) that navigates the graph, cites concrete transaction IDs (`tid`), and is strictly governed by a deterministic, non-LLM policy engine (P0–P4).
5. Ensuring complete legal defensibility via a **SHA-256 hash-chained tamper-evident audit log** and one-click FIU reporting package generation.

---

## 2. End-to-End System Architecture & Data Flow

RUDRA is organized into three primary operational tiers:

```mermaid
flowchart TD
    subgraph Data Layer
        IBM[IBM AML Benchmark HI-Small 100k] --> Loader[real_data_loader.py]
        Synth[Synthetic Generator data_generator.py] --> Loader
        Identity[Synthetic Identity Generator identity_generator.py] --> CollusionLane[Collusion Rings]
    end

    subgraph Analytics & ML Engine
        Loader --> NxGraph[NetworkX DiGraph graph_engine.py]
        NxGraph --> FeatExt[30 Feature Extractors ml_model.py]
        FeatExt --> XGB[XGBoost Edge Classifier]
        NxGraph --> GNN[GraphSAGE & GAT gnn_model.py]
        XGB & GNN --> Ensemble[Stacked Ensemble ensemble_model.py]
        Loader --> TGN[Temporal Graph Network train_tgn.py]
        NxGraph --> RuleDetectors[6 Heuristic Rule Detectors]
    end

    subgraph Detection & Tiering
        XGB --> MLAlerts[ml_alert_generator.py]
        RuleDetectors --> RuleAlerts[fraud_detector.py]
        MLAlerts & RuleAlerts --> TieringFuse[Tier 1 / Tier 2 / Tier 3 Fuse]
        TieringFuse --> IncidentCluster[Union-Find Incident Clustering incident_clustering.py]
        IncidentCluster --> Recurrence[Recurrence Escalation recurrence.py]
    end

    subgraph Storage & Serving
        TieringFuse & IncidentCluster --> FalkorLoader[falkor_loader.py]
        FalkorLoader --> FalkorDB[(FalkorDB Graph 'rudra')]
        IncidentCluster --> SQLite[(SQLite 'rudra.db' + SHA-256 Audit Chain)]
        FalkorDB & SQLite --> FastAPIServer[FastAPI Backend main.py / agent_routes.py]
    end

    subgraph Investigation & AI Agent
        FastAPIServer --> MCPServer[MCP Server 19 Tools mcp_server/server.py]
        MCPServer --> Agent[Investigator Loop investigator.py / gemini_brain.py]
        Agent --> Policy[Deterministic Policy Gate policy.py P0-P4]
        Policy --> HumanReview[Human-in-the-Loop Review]
    end

    subgraph Frontend
        FastAPIServer --> ReactApp[React 19 + Tailwind 4 SPA]
    end
```

---

## 3. Deep Dive: Machine Learning & Data Science

### 3.1 Feature Engineering (`src/ml_model.py`)
RUDRA models fraud at the **directed edge level** $(u, v)$ representing counterparty relationships. This structural choice aggregates multiple transactions between two entities, providing rich behavioral statistics while avoiding single-transaction noise.

The feature set consists of **30 fixed-order features** (`FEATURE_COLUMNS`):
1. **Transaction Statistics**: `log_total_amount`, `log_avg_amount`, `log_max_amount`, `log_min_amount`, `txn_count`, `amount_cv` (coefficient of variation $\sigma / \mu$).
2. **Temporal Dynamics**: `time_span_hours`, `night_ratio` (txns between 22:00 and 06:00), `weekend_ratio`.
3. **Entity Types & Demographics**: One-hot indicators for sender/receiver (`is_individual`, `is_business`, `is_shell_company`), `same_branch` boolean.
4. **Graph Structural Topologies**: `sender_in_degree`, `sender_out_degree`, `sender_log_in_strength`, `sender_log_out_strength`, `receiver_in_degree`, `receiver_out_degree`, `receiver_log_in_strength`, `receiver_log_out_strength`.
5. **Rail & Channel Diversity**: `channel_diversity`, `rail_diversity`, `high_value_rail_share` (RTGS/Wire), `upi_share`.
6. **Domain Heuristics**:
   - `near_threshold_score`: Ramps to 1.0 when transfer amounts approach the ₹2,00,000 regulatory reporting threshold from below (structuring indicator).
   - `in_scc_3plus`: Binary flag indicating membership in a Strongly Connected Component (SCC) of size $\ge 3$ via Tarjan's algorithm.

> **Critical Empirical Findings in Reference Repository:**
> - `neighbor_fraud_density` was explicitly removed in v3: on synthetic and clustered graph data, it created severe target leakage and circular reasoning.
> - Transit-ratio and velocity-burst features were trialled in v4 and discarded: on real IBM AML data, they yielded negligible AUPRC lift ($0.661 \to 0.662$) due to extreme sparsity.
> - An unsupervised Isolation Forest anomaly detection lane was built and evaluated via `evaluate_detection.py`. It yielded $\Delta\text{recall} = +0.001$ while degrading precision from 0.302 to 0.290. An analysis of the "anomalous but supervised-missed" cohort showed **0% fraud (0/640)**; hence, the unsupervised lane was eliminated.

### 3.2 Supervised Learning & Stacked Ensemble
1. **XGBoost Classifier (`src/ml_model.py`)**:
   - Stratified 80/20 train/test split.
   - Evaluated on Area Under the Precision-Recall Curve (AUPRC).
   - Operating decision threshold chosen via `fbeta_optimal_threshold(beta=2.0)` to maximize $F_2$ score:
     $$F_\beta = (1 + \beta^2) \frac{\text{Precision} \cdot \text{Recall}}{\beta^2 \cdot \text{Precision} + \text{Recall}}$$
     At $\beta=2$, recall is weighted four times as heavily as precision, ensuring launderers are not dropped at the expense of an analyst review.
2. **Graph Neural Networks (`src/gnn_model.py`)**:
   - **GraphSAGE**: 3 `SAGEConv` layers (receptive field of 3 hops) with `max` pooling aggregation to prevent neighbor dilution.
   - **Edge Feature Fusion**: Rather than scoring solely on node embeddings, the edge head fuses the 30 XGBoost tabular edge features directly with the endpoint node embeddings:
     $$h_{uv} = \text{MLP}([z_u \mathbin{\Vert} z_v \mathbin{\Vert} x_{uv}])$$
     This architectural improvement increased validation AUPRC from $\sim 0.13$ to $0.623$.
3. **Stacked Ensemble (`src/ensemble_model.py`)**:
   - Base models: XGBoost + GraphSAGE + Graph Attention Network (GAT).
   - Meta-learner: Logistic Regression trained on 3-fold Out-Of-Fold (OOF) cross-validated predictions.
   - Attains AUPRC of 0.661 and recall of 0.703 on the IBM AML benchmark.
4. **Temporal Graph Network (TGN) (`src/tgn_model.py`, `src/train_tgn.py`)**:
   - Continuous-time dynamic graph model utilizing `TGNMemory` (GRU cell) + `TransformerConv` temporal attention.
   - Trained on strict chronological 70/15/15 train/val/test splits with zero look-ahead leakage.
   - Operates as supervised edge classification ($y = \text{is\_fraud}$ with `BCEWithLogitsLoss(pos_weight)`), achieving AUPRC of 0.615.

### 3.3 Explainability (`src/shap_explainer.py`)
- Employs TreeSHAP (`shap.TreeExplainer`) on the trained XGBoost model with a 100-sample background distribution.
- Returns local feature attributions per scored edge, translating raw weights into human-readable descriptions for investigators (e.g., `high_value_rail_share (+0.42)`, `near_threshold_score (+0.38)`).

---

## 4. Graph Analytics & FalkorDB Implementation

### 4.1 Graph Data Model
- **Database**: FalkorDB (Redis module graph engine executing Cypher).
- **Graph Name**: `rudra` (119,061 accounts, 100,000 `TXN` edges, $\sim 76$ MB in RAM).
- **Core Schema (`src/graphdb/schema.py`)**:
  - `(:Account)`: `id, name, type, branch, risk_score, pr (PageRank), community (WCC), lp_community`.
  - `(:Account)-[:TXN]->(:Account)`: Multi-edge per transfer: `tid, ts, amount, currency, amount_usd, rail, is_fraud, ml_score`.
  - `(:Alert)-[:FLAGS]->(:Account)`.
  - `(:Incident)-[:CONTAINS]->(:Alert)`.
  - Identity Subgraph: `(:Account)-[:USES]->(:Device)`, `(:Account)-[:FROM_IP]->(:IP)`, `(:Account)-[:HAS_KYC]->(:KYC)`.
  - Procedural Subgraph: `(:Playbook {typology, fatf_code, tool_sequence})`.
  - Memory Subgraph: `(:Investigation)-[:ABOUT]->(:Account)`, `(:Investigation)-[:STEP]->(:ToolCall)`, `(:Investigation)-[:FOUND]->(:Finding)`, `(:Decision)-[:CAUSED_BY]->(:Finding)`, `(:Decision {actor:'human'})-[:APPROVES|REJECTS]->(:Decision)`.

### 4.2 Key Cypher Patterns (`src/graphdb/queries.py`)
1. **Temporal-Causal Fund-Flow Tracing (`trace_funds`)**:
   Matches directed paths where each subsequent hop is chronologically later ($t_{i+1} > t_i$), occurs within a velocity window ($t_{i+1} - t_i \le \Delta t$), and preserves funds within an amount range ($0.50 \cdot A_i \le A_{i+1} \le 1.10 \cdot A_i$).
2. **Directed Cycle Detection (`find_cycles`)**:
   Detects round-tripping money loops `(a)-[*1..5]->(x)-[:TXN]->(a)` while maintaining chronological traversal order.
3. **Transitive Collusion Rings (`shared_identifier_ring`)**:
   Traverses shared entity identifiers: `(a)-[:USES|FROM_IP|HAS_KYC*1..6]-(b)` to uncover synthetic identity rings and mule networks without requiring financial transactions between them.
4. **In-Database Graph Analytics (`refresh_graph_analytics`)**:
   Executes native FalkorDB algorithms: `CALL algo.pageRank('Account', 'TXN')`, `CALL algo.WCC(...)`, and `CALL algo.labelPropagation(...)`.

---

## 5. Generative AI & Agent Architecture

### 5.1 Dual-Engine Architecture
RUDRA separates probabilistic natural language synthesis from deterministic rule execution:
- **LLM Engine (`src/agent/investigator.py`, `src/agent/gemini_brain.py`)**:
  - Connects to Gemini (`google-genai`) or Claude (`anthropic`).
  - Receives investigation questions (e.g., `Investigate incident INC-2749`).
  - Dynamically discovers 19 tools exposed via the Model Context Protocol (MCP).
  - Gathers findings, cites transaction IDs, and submits a structured verdict (`submit_verdict`).
- **Autopilot Fallback (`src/agent/autopilot.py`)**:
  - A deterministic graph-driven agent that queries `(:Playbook)` and executes the required tool sequence without requiring an external LLM API key.

### 5.2 Deterministic Policy Enforcement (`src/agent/policy.py`)
The LLM is **never** permitted to execute irreversible actions or dismiss cases autonomously. Every proposed action passes through a pure, deterministic policy gate:
- **P0 (Floor Safety)**: Actions like `close`, `clear`, `dismiss`, and `de_escalate` are strictly denied to the agent.
- **P1 (Escalate Basis)**: Escalation requires an empirical trigger: Tier 1 alert agreement, ML score $\ge 0.80$, fund cycle $\ge \$10,000$, or a shared-identity ring size $\ge 3$.
- **P2 (STR Filing Bar)**: Drafting an STR requires a verified `GRAPH` finding and either `CRITICAL` severity or confidence $\ge 85\%$.
- **P3 (Tiered Autonomy)**: Only low-impact, reversible actions (`monitor`, `request_edd`) execute automatically; everything else enters the human approval queue.
- **P4 (Precedent Conflict)**: If a human supervisor cleared or rejected a prior alert on the same account within 30 days, the agent cannot escalate and is held at `monitor`.

### 5.3 Grounding & Citation Verification (`src/agent/grounding.py`)
Every finding recorded by the agent (`record_finding`) must cite concrete transaction IDs (`evidence_tids`). The system queries FalkorDB to verify that each cited ID exists in the active graph; missing or fabricated IDs severely penalize the agent's confidence score. If no `GRAPH` tool was called, the verdict is capped at `REVIEW` with a maximum confidence of 0.50.

---

## 6. Backend & Case Management (`backend/main.py`)

- **Framework**: FastAPI application with ~62 REST endpoints and SSE streaming.
- **RBAC Matrix (`src/rbac.py`)**: Role-based access control with three roles: `INVESTIGATOR`, `SUPERVISOR`, and `ADMIN`, transmitted via `X-User-Role` headers.
- **Case Store & SHA-256 Hash Chain (`src/case_manager.py`)**:
  Cases are persisted in SQLite (`rudra.db`). Every state transition (note, status change, supervisor approval) writes an audit log entry containing:
  $$\text{this\_hash} = \text{SHA-256}(\text{prev\_hash} \mathbin{\Vert} \text{canonical\_json}(\text{entry}))$$
  Any out-of-band database tampering breaks the cryptographic chain and is detected via `GET /api/cases/{id}/verify`.
- **FIU Evidence Package (`src/fiu_package.py`)**:
  Packages the STR XML, ReportLab SAR PDF, subgraph JSON, transaction chain CSV, and hash-chain audit log into an exportable zip archive.

---

## 7. Frontend Architecture (`frontend/`)

- Built with **React 19**, **Vite**, and **Tailwind CSS 4**.
- 24 specialized pages covering alert queues, case workbenches, interactive force-directed network graphs (`react-force-graph-2d`), SVG Sankey fund journeys, collusion rings, model comparison dashboards, and supervisor approval portals.

---

## 8. Strengths and Architectural Limitations

### Strengths
1. **Realistic Operating Thresholds**: Operates at $F_2$ ($\beta=2.0$) rather than $F_1$, directly prioritizing fraud recall.
2. **Honest ML Benchmarking**: Evaluated on public, un-synthesized transaction benchmarks (IBM AML) with clear documentation of null results (rejection of isolation forests and sparse burst features).
3. **Graph-Backed Grounding**: Replaces vague RAG with verifiable graph traversals, citing exact transaction IDs.
4. **Governed AI Guardrails**: Strict policy enforcement (P0–P4) prevents hallucinations from affecting bank operations.

### Limitations & Areas for PRISM's Independent Evolution
1. **Secondary Role of Data Science**: In RUDRA, the ML models are treated as static precomputed artifacts used primarily to populate graph properties, rather than an interactive, experimental, self-contained ML pipeline.
2. **Limited Exploratory Data Analysis**: No comprehensive automated EDA or preprocessing lineage is exposed to the user.
3. **Hardcoded Feature Pipeline**: The 30 features are hardcoded in a single script without modular feature stores or transformation pipelines.
4. **Static Thresholding**: Operating thresholds are fixed globally rather than adapting dynamically to risk segmentations.
5. **Coupled Monolith Backend**: Backend state loads everything into an in-memory dictionary at startup, limiting horizontal scalability and independent module testing.

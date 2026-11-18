# PRISM — Phased Implementation Roadmap

> **Document Version:** 1.0.0  
> **Status:** APPROVED & LOCKED  
> **Estimated Phases:** 7 Sequential Phases  

---

## 1. Roadmap Overview & Phasing Strategy

In adherence to the **ML-first philosophy** (60% ML/DS, 25% AI/GenAI, 15% Graph), the implementation strategy begins with data ingestion, exploratory data analysis, and the complete predictive modeling lifecycle. Subsequent phases build upon this ML foundation to integrate graph topology analytics, governed AI investigation, backend API services, and the investigator user interface.

```mermaid
flowchart LR
    P1[Phase 1: Ingestion & EDA] --> P2[Phase 2: ML Pipeline & Models]
    P2 --> P3[Phase 3: Alert Tiering & Incident Clustering]
    P3 --> P4[Phase 4: Graph Analytics & FalkorDB]
    P4 --> P5[Phase 5: Governed AI Agent & MCP]
    P5 --> P6[Phase 6: Backend API & Case Store]
    P6 --> P7[Phase 7: Frontend & E2E Validation]
```

---

## 2. Phase-by-Phase Execution Plan

### Phase 1: Data Ingestion, Profiling & Exploratory Data Science
- **Objective**: Establish robust, leakage-safe data ingestion pipelines and conduct in-depth exploratory data analysis on the imported IBM AML 100k benchmark and synthetic datasets.
- **Components to Implement**:
  - `PRISM/ml/data/loader.py`: Ingestion module supporting CSV and Parquet with automatic schema mapping.
  - `PRISM/ml/preprocessing/cleaner.py`: Missing value handling, type normalization, and timestamp validation.
  - `PRISM/ml/preprocessing/currency.py`: Fixed USD reference rate normalization across all 15 currencies.
  - `PRISM/experiments/01_eda_and_profiling.ipynb`: Analysis of class imbalance ratios, transfer velocity distributions, amount distributions, and counterparty degree dynamics.
- **Dependencies**: Pandas, NumPy, PyArrow.
- **Expected Outcome**: Clean, normalized transaction datasets and an analytical report detailing the statistical characteristics of the IBM AML benchmark.
- **Verification Criteria**:
  - 100% schema validation pass on the 100k IBM AML sample.
  - Zero data loss or corrupted timestamps.
  - Formally documented EDA metrics in `docs/reports/EDA_REPORT.md`.

---

### Phase 2: Feature Engineering, Model Training & Explainability
- **Objective**: Build a modular, leakage-safe feature engineering pipeline, train supervised and deep graph models, optimize decision thresholds at $F_2$, and integrate SHAP explainability.
- **Components to Implement**:
  - `PRISM/ml/features/extractor.py`: Vectorized extraction of the 30 edge-level features.
  - `PRISM/ml/features/context.py`: In-memory graph context memoization (node strengths, SCC memberships).
  - `PRISM/ml/models/xgboost_classifier.py`: XGBoost training with stratified 80/20 train/test splits.
  - `PRISM/ml/models/gnn_sage.py`: GraphSAGE with 3 `SAGEConv` layers and edge-feature fusion.
  - `PRISM/ml/models/ensemble.py`: Stacked ensemble (XGBoost + SAGE + GAT + LR meta-learner).
  - `PRISM/ml/evaluation/threshold_tuner.py`: Operating threshold solver maximizing $F_2$ ($\beta=2.0$).
  - `PRISM/ml/explainability/shap_explainer.py`: TreeSHAP wrapper generating local feature attributions per scored edge.
- **Dependencies**: scikit-learn, XGBoost, SHAP, NetworkX (optional: PyTorch, PyG).
- **Expected Outcome**: Independently trained and saved model weights (`model.pkl`), validation metrics (`metrics.json`), edge scores, and SHAP explainers achieving competitive AUPRC on the IBM AML benchmark.
- **Verification Criteria**:
  - Model trains cleanly without target leakage.
  - Verification that $F_2$ threshold selection increases fraud recall to $\ge 65\%$.
  - Unit tests verifying deterministic feature order stability and SHAP explanation validity.

---

### Phase 3: Alert Tiering, Incident Clustering & Recurrence Escalation
- **Objective**: Transform raw edge scores into a multi-tiered alerting architecture corroborated by heuristic rule typologies, and cluster related alerts into investigable incidents.
- **Components to Implement**:
  - `PRISM/ml/pipelines/rule_detectors.py`: 6 core heuristic detectors (Cycle, Layering, Smurfing, Funnel, Dormant, Profile Mismatch).
  - `PRISM/ml/pipelines/tiering_fuse.py`: Confidence tiering logic:
    - **Tier 1**: ML + Rule agreement.
    - **Tier 2**: ML-only anomaly.
    - **Tier 3**: Clean rule typology.
  - `PRISM/ml/pipelines/clustering.py`: Union-Find clustering grouping alerts into Incidents, excluding high-degree hubs.
  - `PRISM/ml/pipelines/recurrence.py`: Recurrence-based triage escalation (L1 $\to$ L2 $\to$ L3).
- **Dependencies**: NetworkX, Pandas, NumPy.
- **Expected Outcome**: Structured `fraud_alerts.json` and `incidents.json` capturing both ML and structural fraud indicators.
- **Verification Criteria**:
  - End-to-end entity recall achieves $\ge 65\%$ on the benchmark dataset.
  - Clustering properly isolates separate laundering rings without super-incident snowballing.

---

### Phase 4: Graph Modeling & FalkorDB Analytics
- **Objective**: Ingest transactions, accounts, alerts, and incidents into FalkorDB; deploy optimized Cypher queries for multi-hop fund-flow tracing, cycle discovery, and collusion detection.
- **Components to Implement**:
  - `PRISM/graph/database/client.py`: FalkorDB connection manager with retry logic and query timeout controls.
  - `PRISM/graph/schema/builder.py`: Graph schema, constraints, and index definitions on `Account` and `TXN`.
  - `PRISM/graph/queries/traversals.py`: Parameterized Cypher queries for temporal-causal tracing (`trace_funds`).
  - `PRISM/graph/queries/cycles.py`: Round-trip directed cycle detection (`find_cycles`).
  - `PRISM/graph/queries/collusion.py`: Transitive identity ring discovery over shared device, IP, and KYC links.
  - `PRISM/graph/algorithms/native.py`: Execution of in-database PageRank, WCC, and community detection.
- **Dependencies**: FalkorDB Python client, Redis protocol.
- **Expected Outcome**: A fully indexed property graph in FalkorDB serving multi-hop traversals in $<50\text{ ms}$.
- **Verification Criteria**:
  - Idempotent loading of 100k transactions in $<25\text{ seconds}$.
  - Verified temporal causality on all traced paths ($t_{i+1} > t_i$).
  - Detection of all injected collusion rings in the synthetic identity dataset.

---

### Phase 5: Governed AI Agent & MCP Integration
- **Objective**: Build an evidence-grounded AI investigator agent adhering to the Model Context Protocol (MCP) and governed by strict deterministic policy guardrails.
- **Components to Implement**:
  - `PRISM/ai/mcp/server.py`: Standard MCP 2.x server exposing 19 graph and investigation tools over stdio.
  - `PRISM/ai/agents/investigator.py`: Agent execution loop with streaming events and forced verdict submission.
  - `PRISM/ai/agents/gemini_brain.py`: Google GenAI reasoning brain (`gemini-pro-latest`).
  - `PRISM/ai/agents/claude_brain.py`: Anthropic Claude reasoning brain (`claude-3-5-sonnet`).
  - `PRISM/ai/agents/autopilot.py`: Deterministic fallback agent for zero-API-key execution.
  - `PRISM/ai/workflows/policy.py`: Hardcoded policy gate enforcing P0 (floor safety), P1 (escalation basis), P2 (STR bar), P3 (tiered autonomy), and P4 (precedent memory).
  - `PRISM/ai/workflows/grounding.py`: Programmatic verification of cited transaction IDs.
- **Dependencies**: `mcp`, `google-genai`, `anthropic`.
- **Expected Outcome**: An autonomous investigator copilot capable of synthesizing findings, citing verified graph edges, and proposing policy-compliant actions.
- **Verification Criteria**:
  - Agent passes contract tests with zero hallucinated transaction IDs.
  - Policy engine strictly rejects unauthorized case closure attempts (P0).
  - Precedent memory correctly halts escalation when a human supervisor previously rejected an alert.

---

### Phase 6: Modular FastAPI Backend & Case Management
- **Objective**: Develop a clean, scalable FastAPI application with role-based access control, cryptographic case audit logging, and automated FIU package generation.
- **Components to Implement**:
  - `PRISM/backend/app/main.py`: Application entry point with CORS and ASCII serialization middleware.
  - `PRISM/backend/app/api/v1/`: Modular routers for Alerts, Cases, Incidents, Models, Graph, and Agent.
  - `PRISM/backend/app/services/case_service.py`: SQLite case management with SHA-256 hash-chain audit logging.
  - `PRISM/backend/app/services/fiu_service.py`: One-click export bundling STR XML, ReportLab SAR PDF, subgraph JSON, transaction chain CSV, and the audit log.
  - `PRISM/backend/app/core/rbac.py`: Role enforcement for Investigator, Supervisor, and Admin.
- **Dependencies**: FastAPI, Uvicorn, SQLite, ReportLab, HTTPX.
- **Expected Outcome**: High-performance REST and SSE API serving frontend requests and maintaining tamper-evident audit logs.
- **Verification Criteria**:
  - 100% of endpoints pass automated integration tests.
  - Cryptographic verification test detects any manual edits to SQLite case records.

---

### Phase 7: Investigator Frontend & End-to-End Validation
- **Objective**: Build a responsive React 19 single-page application connecting investigators and supervisors to real-time alerts, model explainability, interactive graph visualizations, and AI case reviews.
- **Components to Implement**:
  - Single-page application configured with React 19, Vite, and Tailwind CSS 4.
  - **Transaction Surveillance Dashboard**: Live monitoring with risk gauges.
  - **Model Diagnostics Workbench**: Visualizing Precision-Recall curves, AUPRC, and SHAP waterfall attributions.
  - **Graph Fund Journey**: Interactive 2D force-directed network and SVG Sankey diagrams.
  - **AI Investigator Workbench**: Live multi-step agent event stream, tool call transcripts, and decision traces.
  - **Supervisor Approval Portal**: Reviewing pending agent decisions, precedent conflicts, and FIU export downloads.
- **Dependencies**: React, Vite, Tailwind CSS, react-force-graph-2d, Recharts, React Router DOM.
- **Expected Outcome**: An intuitive, highly responsive user interface providing seamless AML investigation and supervisory oversight.
- **Verification Criteria**:
  - End-to-end user journey verified: from transaction ingestion to AI investigation, supervisor approval, and FIU package download.

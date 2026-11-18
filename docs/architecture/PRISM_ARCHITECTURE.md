# PRISM — System Architecture & Component Design

> **Document Version:** 1.0.0  
> **Target System:** PRISM (Predictive Risk Intelligence & Suspicious Transaction Monitoring)  
> **Status:** APPROVED & LOCKED  

---

## 1. Architectural Philosophy & Principles

PRISM is built around four core design principles:

1. **ML-First Priority**: Machine learning models and exploratory data science are first-class citizens, not auxiliary features attached to a database. Every risk score is backed by transparent feature attributions.
2. **Strict Component Decoupling**: Business logic, data ingestion, ML pipelines, graph operations, AI agents, and web APIs are isolated in modular packages.
3. **Evidence-Grounded AI with Deterministic Rails**: LLM agents are restricted to reasoning and evidence retrieval; all state-changing actions and case dispositions pass through deterministic, hardcoded policy gates (P0–P4) and require human supervisor sign-off.
4. **Sub-Millisecond Inference & Real-Time Analytics**: Streamlined vectorization and pre-warmed caching enable transaction scoring in $<1.0\text{ ms}$, ensuring real-time interception of suspicious fund flows.

---

## 2. High-Level System Architecture

```mermaid
flowchart TD
    subgraph Client Layer
        WebUI[React 19 + Tailwind SPA]
        CLI[PRISM Admin CLI & Scripts]
    end

    subgraph API & Gateway Layer
        FastAPIApp[FastAPI Modular Backend /api/v1]
        RBACMiddleware[RBAC & Auth Middleware]
        SSEEndpoint[Server-Sent Events Streaming]
    end

    subgraph Core Domain Services
        TxnService[Transaction Ingestion & Scoring Service]
        MLService[Model Serving & SHAP Explainability Service]
        GraphService[FalkorDB Cypher & Analytics Service]
        AgentService[Investigator Agent & MCP Orchestrator]
        CaseService[Case Management & SHA-256 Audit Store]
    end

    subgraph Data & Storage Engines
        FalkorDBNode[(FalkorDB Property Graph)]
        SQLiteNode[(SQLite Case & Threshold DB)]
        DiskArtifacts[(Parquet & Feature Store on Disk)]
    end

    subgraph Intelligence & Agent Layer
        MCPServer[PRISM MCP Server 19 Graph Tools]
        PolicyEngine[Deterministic Policy Engine P0-P4]
        LLM[Gemini Pro / Claude Haiku]
    end

    WebUI <-->|REST & SSE| FastAPIApp
    CLI <-->|Direct / Python| CoreDomainServices
    FastAPIApp --> RBACMiddleware
    RBACMiddleware --> TxnService & MLService & GraphService & AgentService & CaseService

    TxnService --> MLService
    TxnService --> GraphService
    MLService --> DiskArtifacts
    GraphService --> FalkorDBNode
    CaseService --> SQLiteNode

    AgentService --> MCPServer
    MCPServer --> GraphService
    AgentService --> LLM
    AgentService --> PolicyEngine
    PolicyEngine --> CaseService
```

---

## 3. Detailed Subsystem Breakdown

### 3.1 Machine Learning & Surveillance Pipeline Subsystem (`PRISM/ml/`)
The ML subsystem handles the entire predictive risk scoring and fraud intelligence lifecycle:

- **`ml/preprocessing/`**:
  - `cleaner.py`: Missing value handling, type casting, schema validation, zero-variance pruning (`purpose_code`, `sender_product`, `receiver_product`), and target leakage quarantine (`fraud_pattern`, `fraud_case_id`).
  - `currency.py`: Currency normalization to USD using verified reference exchange rates (`FX_USD`) with fallback logging.
  - `splitter.py`: Chronological data partitioning into strictly separated Train (70%), Validation (15%), and Test (15%) splits.
- **`ml/features/`**:
  - `context.py`: Precomputes in/out degrees, log strengths, and Strongly Connected Components ($\ge 3$) strictly from historical training transactions.
  - `extractor.py`: Extracts the complete 30-feature baseline across transaction amounts, temporal velocities, account activities, and counterparty relationships.
- **`ml/models/`**:
  - `baselines.py`: Logistic Regression (with `StandardScaler`) and Random Forest classifiers.
  - `xgboost_model.py`: Unweighted and cost-sensitive XGBoost edge classifiers with model bundle serialization.
- **`ml/evaluation/`**:
  - `metrics.py`: Computes Precision, Recall, $F_1$, $F_2$, AUPRC, ROC-AUC, and Confusion Matrices.
  - `threshold.py`: Scans Precision-Recall curves to solve for optimal decision thresholds at $F_2$ ($\beta=2.0$).
- **`ml/explainability/`**:
  - `shap_explainer.py`: Deploys TreeSHAP (`shap.TreeExplainer`) for global feature attributions and localized counterparty risk narratives.
- **`ml/pipelines/`**:
  - `rule_detectors.py`: Heuristic AML detection suite (Circular cycles, rapid layering, smurfing, funnels, dormant reactivation).
  - `alert_generator.py`: Converts ML edge probabilities to first-class alerts and fuses them into a 3-tier confidence hierarchy.
  - `clustering.py`: Disjoint-set Union-Find incident clustering with anti-snowball hub entity protection.
  - `recurrence.py`: Measures counterparty re-offense frequencies across discrete 24-hour rolling windows (L1, L2, L3).
  - `runner.py`: Master orchestrator executing the end-to-end Phase 2 & Phase 3 pipeline.

### 3.2 Graph Analytics Subsystem (`PRISM/graph/`)
The graph layer models transaction relationships in **FalkorDB**:

- **`graph/schema/`**:
  - Defines node labels (`:Account`, `:Alert`, `:Incident`, `:Device`, `:IP`, `:KYC`, `:Playbook`) and edge types (`:TXN`, `:FLAGS`, `:USES`, `:FROM_IP`, `:HAS_KYC`).
  - Creates indices on `Account(id)`, `TXN(tid)`, `TXN(amount_usd)`, and `TXN(ts)`.
- **`graph/queries/`**:
  - Modular Cypher repository: `traversals.py`, `cycles.py`, `rings.py`, `analytics.py`, and `audit.py`.
  - Enforces query safety: strictly parameterized queries, literal clamped hop limits, and read-only timeouts.
- **`graph/algorithms/`**:
  - Native FalkorDB PageRank (`algo.pageRank`), Weakly Connected Components (`algo.WCC`), and community detection (`algo.labelPropagation`).

### 3.3 Generative AI & Agent Subsystem (`PRISM/ai/`)
Provides evidence-grounded assistance to compliance officers:

- **`ai/mcp/`**:
  - Implements Model Context Protocol (MCP 2.x) standard server over stdio.
  - Exposes 19 categorized tools: 12 graph traversals, 4 entity lookups, and 3 action tools.
- **`ai/agents/`**:
  - `investigator.py`: Main investigation execution loop managing context, tool calls, and event streaming.
  - `gemini_brain.py`: Google GenAI SDK integration (`gemini-pro-latest` / `gemini-flash-latest`).
  - `claude_brain.py`: Anthropic SDK integration (`claude-3-5-sonnet` / `claude-3-haiku`).
  - `autopilot.py`: Deterministic fallback agent executing predefined FATF playbooks without external LLMs.
- **`ai/workflows/`**:
  - `policy.py`: Hardcoded, deterministic action policy gate evaluating rules P0 through P4.
  - `grounding.py`: Programmatic verification of cited transaction IDs against the FalkorDB graph.

### 3.4 Backend Subsystem (`PRISM/backend/`)
FastAPI application structured by domain responsibilities:

```text
PRISM/backend/
├── app/
│   ├── api/
│   │   ├── v1/
│   │   │   ├── alerts.py         # Alert triage & filtering
│   │   │   ├── cases.py          # Case workflow & audit verification
│   │   │   ├── incidents.py      # Clustered incidents & Forensic RCA
│   │   │   ├── ml.py             # Model inference, metrics & SHAP
│   │   │   ├── graph.py          # FalkorDB status & graph views
│   │   │   ├── agent.py          # Agent investigation & decision reviews
│   │   │   ├── streaming.py      # Kafka / live transaction scoring
│   │   │   └── fiu.py            # FIU package & SAR export
│   │   └── deps.py               # Dependency injection & RBAC checks
│   ├── core/
│   │   ├── config.py             # Environment settings
│   │   ├── security.py           # Role resolution & auth
│   │   └── database.py           # SQLite & FalkorDB connections
│   ├── services/
│   │   ├── scoring_service.py    # Sub-millisecond transaction scoring
│   │   ├── case_service.py       # Case store & SHA-256 hash chaining
│   │   └── rca_service.py        # Root Cause Analysis dossier generator
│   └── main.py                   # ASGI application entry point
└── requirements.txt
```

### 3.5 Frontend Subsystem (`PRISM/frontend/`)
React 19 single-page application configured with Vite and Tailwind CSS 4:

- **Workbenches**:
  - **Transaction Surveillance**: Live feed with sub-millisecond risk scores.
  - **Alert & Incident Triage**: Tiered alert list with recurrence badges (L1/L2/L3).
  - **Model Diagnostics & Explainability**: Model comparisons (XGBoost vs GNN vs Ensemble) and interactive SHAP waterfall plots.
  - **Graph Explorer & Fund Journey**: Interactive 2D force-directed network and SVG Sankey diagrams.
  - **Collusion Ring Workbench**: Transitive identity clusters (shared Device/IP/KYC).
  - **AI Investigator Console**: Live multi-step agent event stream, tool logs, and decision traces.
  - **Supervisor Approval Portal**: Pending decision reviews, precedent verification, and FIU package exports.

---

## 4. Data Flow & Communication Contracts

### 4.1 Ingestion & Scoring Flow
```text
Raw Transaction -> Feature Extraction (30 features) -> XGBoost/Ensemble Inference
  -> Risk Score (0.0 to 1.0)
  -> If Score >= F2 Threshold: Emit ML Alert
  -> Match with Heuristic Detectors -> Assign Confidence Tier (T1 / T2 / T3)
  -> Union-Find Clustering -> Group into Incidents
  -> Persist to FalkorDB multigraph
```

### 4.2 Investigation & Decision Flow
```text
Investigator triggers "Investigate INC-XXXX"
  -> Agent reads Incident and Playbook from FalkorDB
  -> Agent calls MCP Graph Tools (trace_funds, find_cycles, shared_identifier_ring)
  -> Tool outputs return verified transaction IDs (tids)
  -> Agent records Findings with cited tids
  -> Agent proposes Action (e.g., draft_str or escalate)
  -> Deterministic Policy Gate (policy.py) evaluates evidence:
       - Checks P0 floor safety
       - Checks P4 30-day human precedents
       - Checks P2 STR bar (GRAPH finding + CRITICAL or confidence >= 85)
       - Checks P1 escalation basis
  -> Action resolved to "EXECUTED" (low impact) or "PROPOSED" (high impact)
  -> Supervisor reviews and signs off
  -> Decision written to FalkorDB and SQLite SHA-256 audit chain
```

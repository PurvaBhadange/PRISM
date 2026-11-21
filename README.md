# PRISM: Predictive Risk Intelligence & Suspicious Transaction Monitoring

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.135.1-009688.svg)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19.3.1-61DAFB.svg)](https://react.dev/)
[![TailwindCSS v4](https://img.shields.io/badge/TailwindCSS-v4.3.5-38B2AC.svg)](https://tailwindcss.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**PRISM** is an evidentiary financial crime surveillance and triage platform engineered for high-velocity payment rails and compliance operations. It combines leak-free machine learning, graph topology analysis, regulatory heuristic typologies, and an auditable Human-in-the-Loop decision workstation.

---

## 1. Scope & Operating Philosophy

### What PRISM Is
- **An Analyst Decision-Support Workstation**: Fuses machine learning anomaly probabilities with deterministic AML typologies into an auditable 3-tier confidence hierarchy.
- **An Evidentiary Case-Clustering Engine**: Groups transaction-level alerts into multi-entity investigative Incidents using weakly connected component clustering (Union-Find).
- **A Leakage-Isolated Benchmark Platform**: Evaluated across an 18-day chronological window (100,000 transactions, 118,911 unique accounts) with strict cross-partition quarantine between Training (Days 1–7), Validation (Days 7.7–9.2), and Held-Out Test (Days 9.2–18.7).
- **A Chronological Audit Trail**: Records analyst dispositions in SQLite (`data/decisions.db`; not cryptographically tamper-proof) with ISO-8601 UTC timestamps.

### What PRISM Is Not
- **NOT an Automated SAR Filing System**: PRISM strictly enforces human compliance officer review; it does not and will never auto-file Suspicious Activity Reports (SARs) or close cases without human adjudication.
- **NOT a Trier of Fact**: PRISM outputs are calibrated probabilistic risk scores and structural indicators, not judicial determinations of guilt or criminal conduct.

---

## 2. System Architecture

```text
                               ┌────────────────────────────────────────────────────────┐
                               │       IBM AML Synthetic Transaction Stream             │
                               │        (100,000 Transactions / 18 Days)                │
                               └──────────────────────────┬─────────────────────────────┘
                                                          │
                               ┌──────────────────────────┴─────────────────────────────┐
                               │   Chronological Splitter & Ingestion Pipeline          │
                               │   Train: Days 1–7 | Val: 7.7–9.2 | Test: 9.2–18.7      │
                               └──────────┬───────────────────────────────┬─────────────┘
                                          │                               │
                ┌─────────────────────────┴─────────────┐   ┌─────────────┴─────────────┐
                │   Leak-Free Feature Extractor         │   │  NetworkX Directed Graph  │
                │   (24 Deployment-Valid Features)      │   │  (118,911 Accounts)       │
                └─────────────────────────┬─────────────┘   └─────────────┬─────────────┘
                                          │                               │
                               ┌──────────┴─────────────┐   ┌─────────────┴─────────────┐
                               │  Operational XGBoost   │   │  5 Typology Detectors     │
                               │  (Optimal F2 = 0.0094) │   │  (50 Alert Hard Cap)      │
                               └──────────┬─────────────┘   └─────────────┬─────────────┘
                                          │                               │
                                          └───────────────┬───────────────┘
                                                          ▼
                               ┌────────────────────────────────────────────────────────┐
                               │            3-Tier Surveillance Hierarchy               │
                               │  Tier 1: Dual Corroboration (888 ML + 162 Promoted)    │
                               │  Tier 2: ML Statistical Anomalies (Recall = ~95%)      │
                               │  Tier 3: Uncorroborated Rule Detections (30 Alerts)    │
                               └──────────────────────────┬─────────────────────────────┘
                                                          │
                               ┌──────────────────────────┴─────────────────────────────┐
                               │       Incident Clustering Engine (Union-Find)          │
                               │            25,683 Multi-Entity Cases                   │
                               └──────────────────────────┬─────────────────────────────┘
                                                          │
                               ┌──────────────────────────┴─────────────────────────────┐
                               │      FastAPI Serving Engine & SQLite Decision Store     │
                               │  Sub-millisecond queries | SHA-256 Audit Trails        │
                               └──────────────────────────┬─────────────────────────────┘
                                                          │
                               ┌──────────────────────────┴─────────────────────────────┐
                               │       PRISM Surveillance Workstation (React 19)        │
                               │  Dashboard | Alert Triage | Ego Graph | Case Audit     │
                               └────────────────────────────────────────────────────────┘
```

---

## 3. Benchmark Results & Verification

All figures reflect the frozen operational champion pipeline evaluated on the held-out test partition.

### A. Operational Model vs. Experimental Research Prototype

| Model Identifier | Architecture | Operational Status | Val AUPRC | Val ROC-AUC | Test AUPRC | Test ROC-AUC | Test Recall | Test Precision | Test $F_2$ |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`prism_xgb_notype_seed0`** | **XGBoost (24 Features)** | **Operational Champion** | **0.3242** | **0.8057** | **0.3473** | **0.8143** | **89.68%** | **19.81%** | **0.5259** |
| `graphsage_v2_best_model` | Direction-Preserving GNN | Experimental Prototype | 0.1736 | 0.7719 | 0.1983 | 0.7766 | N/A | N/A | N/A |

> [!NOTE]
> **Operational Designation**: `prism_xgb_notype_seed0.pkl` was selected because it is trained and evaluated strictly on 24 deployment-valid features with zero entity-type look-ahead leakage, sub-millisecond CPU inference, and 100% deterministic prediction outputs. GraphSAGE v2 is an experimental research model and is **strictly excluded from operational scoring**.

### B. Regulatory Typology Rule Detectors

Each heuristic detector runs over the in-memory directed transaction multigraph. Detectors are subject to an operational safety cap of 50 alerts per batch run to prevent queue flooding.

| Typology Detector | Eligible | Inspected / Examined | Qualified | Emitted | Alert Cap | Inspection Limit | Operational Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Circular Transaction** | 118,666 SCCs | 37 SCCs (183 cycles) | 50 (cap) | 50 | 50 | SCC [3, 150] | Active (Capped) |
| **Rapid Layering** | 24,336 | 500 | 18 | 18 | 50 | 500 nodes | Active (Search-bounded: 18 emitted) |
| **Smurfing / Structuring** | 118,911 | 118,911 | 24 | 24 | 50 | - | Active (Uncapped: all 24 emitted) |
| **Shell Company Funnel** | 118,911 (274 hubs) | 274 | 57 | 50 | 50 | - | Active (Capped) |
| **Dormant Activation** | 64,403 senders (1,557 accounts) | 1,557 | 389 | 50 | 50 | - | Active (Capped) |

> [!IMPORTANT]
> **Prevalence Caveat**: Rule detector counts reflect heuristic filter triggers under bounded operational caps; they do **not** represent true empirical crime prevalence. 118,629 single-node/trivial SCCs were excluded by size bound [3, 150] as documented in `docs/DETECTOR_AUDIT.md`.

### C. Confidence Tier Hierarchy & Corroboration Breakdown

Across the 18-day benchmark, PRISM generated **39,036 total alerts** across 25,683 clustered incidents:
- **Tier 1 (Dual Corroboration)**: **1,050 alerts**.
  - **888 model alerts** corroborated by at least one typology rule on a shared entity.
  - **162 rule alerts** promoted directly into Tier 1 due to high structural confidence.
  - *Note on multi-rule agreement*: The 888 ML alerts corroborate 1,021 rule instances across the 5 typologies; exactly **133 model alerts** are corroborated by more than one typology rule ($1,021 - 888 = 133$). Corroboration is established by **shared entity**, not necessarily by the same individual transaction.
- **Tier 2 (ML Anomaly Only)**: **37,956 alerts** across all periods (11,570 out-of-sample). Anomaly probabilities clearing the recall-calibrated threshold of `0.009403` (calibrated on validation data to capture ~95.1% of labeled fraud edges on the validation benchmark, accepting ~11.5% validation precision).
- **Tier 3 (Rule Typology Only)**: **30 alerts**. Deterministic heuristic rule detections uncorroborated by ML, preserved to prevent silent omission of known laundering mechanics.

---

## 4. Test Suite Inventory

The platform is guarded by a comprehensive testing harness with **64 automated tests** (all passing):

| Test Area | Scope | Test File | Test Count | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Authentication & RBAC** | Argon2id hashing, session lifecycle, CSRF tokens, role permissions | `tests/test_stage1_auth.py` | 16 | **PASS** |
| **Graph Database Abstraction** | GraphBackend ABC, NetworkX & FalkorDB Cypher, 20-node parity | `tests/test_stage2_graph.py` | 4 | **PASS** |
| **Extended GNN Evaluation** | Directional GraphSAGE, Directional GAT, paired bootstrap, fusion | `tests/test_stage3_gnn.py` | 5 | **PASS** |
| **Grounded Assistant & SAR** | Evidence pack, Suspicious activity report draft (generic, not a regulatory filing format), legal non-guilt, audit chain | `tests/test_stage4_assistant.py` | 6 | **PASS** |
| **Data Leakage & Priors** | Option B decoupling, torch-free priors, unknown cold-start handling | `tests/test_issue_019_regression.py` | 14 | **PASS** |
| **FastAPI Backend** | 16 route handlers, pagination, filters, TreeSHAP, audit logging, partitions | `tests/test_backend_api.py` | 20 | **PASS** |
| **ML Model Integrity** | XGBoost training, serialization, evaluation metrics, CPU determinism | `tests/test_models.py` | 3 | **PASS** |
| **Pipeline Runner** | End-to-end pipeline execution, feature alignment, output schema | `tests/test_pipelines.py` | 9 | **PASS** |
| **GNN Dataset & PyG** | Inductive dataset splitting, PyG snapshot construction, directionality | `tests/test_gnn_dataset.py` | 8 | **PASS** |
| **GraphSAGE v2 Architecture** | Inductive cold-start support, forward shape, training, scaler | `tests/test_graphsage.py` | 7 | **PASS** |
| **Data Cleaning & Splitter** | Cleaner, currency conversion, chronological leak-free splitter | `tests/test_preprocessing.py` | 3 | **PASS** |
| **End-to-End Smoke** | Macro summary parity, coherent chain linkage, isolated audit | `scripts/smoke_demo.py` | 9 Checks | **PASS** |

### Running the Test Suite
```powershell
# 1. Run all 95+ automated tests across the comprehensive test suite
python -m pytest tests/ -v

# 2. Run the high-concurrency 4,000-request load test
python scripts/load_test.py

# 3. Run the end-to-end smoke verification (requires running demo workstation)
python scripts/smoke_demo.py
```

---

## 5. Quick-Start Guide (Windows Local Demonstration)

### Prerequisites
- **Python 3.10+** (64-bit) with `pip`
- **Node.js 18+** with `npm`
- **Google Chrome** or **Microsoft Edge** (for automated UI verification)

### Step 1: Install Dependencies & Unpack Demonstration Bundle
```powershell
# Clone or navigate to PRISM root
cd PRISM

# Install Python requirements (using pinned dependencies)
pip install -r requirements.txt

# Install frontend dependencies cleanly from package-lock
cd frontend
npm ci
cd ..

# Unpack the portable demonstration bundle (contains git-ignored data and models)
# If creating the bundle from an existing environment:
#   ./scripts/export_demo_bundle.ps1
# On the destination machine, extract into project root:
Expand-Archive -Path prism_demo_bundle.zip -DestinationPath . -Force
```

### Step 2: Verify Prerequisites
```powershell
python scripts/check_demo_prereqs.py
```

### Step 3: Launch Demonstration Environment
```powershell
# Start FastAPI backend (port 8000) and React frontend (port 5173)
./start_demo.ps1
```

Once running, access:
- **Surveillance Workstation UI**: [http://localhost:5173](http://localhost:5173)
- **Interactive REST API Documentation**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Service Health Endpoint**: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

### Step 4: Run Smoke Test & Reset
```powershell
# In a separate terminal, execute end-to-end smoke verification
python scripts/smoke_demo.py

# To reset analyst audit database before a live presentation
./reset_audit_log.ps1

# To cleanly shut down all services
./stop_demo.ps1
```

---

## 6. Demonstration Walkthrough & Technical Reports

For a step-by-step 5-minute compliance demonstration script using verified live IDs (`ALERT_ML_00001`, `INC-0001`, `150240-812D22980`), see:
📄 **[`docs/DEMO_WALKTHROUGH.md`](docs/DEMO_WALKTHROUGH.md)**

For security architecture, threat model, and owner checklists:
📄 **[`docs/SECURITY.md`](docs/SECURITY.md)**  
📄 **[`docs/OWNER_SECURITY_CHECKLIST.md`](docs/OWNER_SECURITY_CHECKLIST.md)**  

For operational latency benchmarks and SLA verification:
📄 **[`docs/PERFORMANCE.md`](docs/PERFORMANCE.md)**  

For GNN evaluation, paired bootstrap tests, and rank-normalized fusion analysis:
📄 **[`docs/GRAPHSAGE_EVALUATION_REPORT.md`](docs/GRAPHSAGE_EVALUATION_REPORT.md)**  

High-resolution screenshots for 1440px desktop and 390px mobile viewports are archived in:
📁 **[`docs/screenshots/`](docs/screenshots/)**

---

## 7. Known Limitations & Methodological Constraints

1. **Prevalence Shift Dependency**: Benchmark fraud prevalence rises chronologically from 4.14% in Training to 4.91% in Validation and 10.27% in Test. Consequently, test precision (19.81%) is higher than validation precision (11.55%). On raw production rails where base fraud rates approximate ~0.1%, precision will be substantially lower.
2. **GraphSAGE v2 Metric Variance**: GraphSAGE v2 exhibits minor run-to-run differences across evaluation runs (validation AUPRC: 0.1736 stored, 0.1740, 0.1764 observed; test AUPRC: 0.1848 stored, 0.1850, 0.1852 observed). These run-to-run differences are unexplained; GraphSAGE v2 is strictly segregated as an experimental prototype and is not part of operational scoring.
3. **Synthetic Data Provenance**: Derived from the IBM AML synthetic dataset benchmark. Synthetic generators produce predictable topology that does not fully exhibit real-world adversarial obfuscation or cross-border jurisdictional friction.
4. **TreeSHAP Interpretability**: SHAP attribution values reflect conditional tree attributions on historical training distributions; they do not establish causation or physical intent.

---

## 8. Deferred Capabilities & Architectural Decisions

To preserve sub-millisecond query performance, determinism, and strict regulatory auditability, the following capabilities were deliberately deferred:

| Deferred Component | Architecture Substituted | Regulatory / Technical Justification |
| :--- | :--- | :--- |
| **Distributed FalkorDB / Neo4j** | In-memory NetworkX directed multigraph | Avoids external database latency and connection overhead during local review; subgraphs render in <5ms. |
| **Kafka Streaming Ingestion** | Vectorized chronological batch ingestion | Enables deterministic evaluation across fixed temporal partitions without race conditions or ingestion jitter. |
| **Real-Time GNN Embeddings** | Frozen 24-feature XGBoost champion | GraphSAGE edge MLPs incur higher inference latency and exhibit minor metric variance; XGBoost is faster and 100% deterministic. |
| **Automated SAR Filing** | Human-in-the-Loop decision logging | Automated filing violates regulatory compliance policies; human analyst review is mandatory. |
| **Unconstrained LLM Narratives** | Grounded deterministic template summaries | Eliminates LLM hallucination risks in compliance documentation; narrative templates anchor strictly to verified IDs. |

---

## 9. Compliance Policy & Legal Non-Guilt Language

PRISM strictly complies with regulatory guidelines governing the non-prejudicial treatment of financial actors:

> [!CAUTION]
> **Mandatory Non-Guilt Standard**: All system narratives, explanations, and visual interfaces are strictly bounded to non-prejudicial terminology.
> - **Approved Terminology**: *"suspicious transaction indicator"*, *"elevated anomaly score"*, *"corroborated typology"*, *"requires analyst review"*, *"escalated for compliance investigation"*.
> - **Prohibited Terminology**: The platform programmatically forbids the terms `"guilty"`, `"criminal"`, `"convicted"`, and `"proven"`.
> - Every narrative summary and explanation carries the mandatory disclaimer:  
>   `"Requires analyst review. Predictive correlations do not constitute causal proof of unlawful activity."`

---

## 10. Preserved Baseline Artifact Hashes (SHA-256)

PRISM enforces cryptographic defensibility by continuously verifying that core model artifacts and evaluation benchmarks remain bitwise identical to verified baselines:

```text
data/models/prism_best_model.pkl:          d4512bdfeff2fffab937e8f49cbf46bcee8b27fb91dff53fcb89a2b480ee2148
data/models/prism_best_model_metrics.json:  acaf123cb6c8c5fbcd74779f5d18cbcc07064ed23aa67b077ef6657b9a9021a0
data/models/graphsage_best_model.pt:        43034cf77c53c092897edaece2ae54c55ecbc5383f78268340b0bfac72300df5
data/models/graphsage_metrics.json:         20f34c760138d6937602f2771610b6060110fa795e41260aac920e229d21c6f2
data/models/graphsage_v2_best_model.pt:     f3ae2e1a6b1bf81874ef800785944922420752093381f7e5c2d63b8cce27029f
data/models/graphsage_v2_metrics.json:      8d5458b15fbedc462386ff7070b4695c087727c63ca5dc4c4527814b9d80f560
data/models/graphsage_v2_scaler.json:       8402edb2ce6ee05c9b30da5708d0ded1ce05b1c0bfe89381a67fbaa2c54cc9ea
```

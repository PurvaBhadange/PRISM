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
- **An Analyst Decision-Support Workstation**: Combines machine learning anomaly probabilities with deterministic AML typologies into an auditable 3-tier confidence hierarchy.
- **An Evidentiary Case-Clustering Engine**: Groups transaction-level alerts into multi-entity investigative Incidents using weakly connected component clustering (Union-Find).
- **A Leakage-Isolated Benchmark Platform**: Evaluated across an 18-day chronological window (100,000 transactions, 118,911 unique accounts) with strict cross-partition quarantine between Training (Days 1–7), Validation (Days 7.7–9.2), and Held-Out Test (Days 9.2–18.7).
- **A Chronological Audit Trail**: Records analyst dispositions in SQLite (`data/decisions.db`) with ISO-8601 UTC timestamps and cryptographic HMAC-SHA256 hash chaining (tamper-evident, with genesis head hash verification).

### What PRISM Is Not
- **NOT an Automated SAR Filing System**: PRISM strictly enforces human compliance officer review; it does not and will never auto-file Suspicious Activity Reports (SARs) or close cases without human adjudication.
- **NOT a Trier of Fact**: PRISM outputs are calibrated probabilistic risk scores and structural indicators, not judicial determinations of guilt or criminal conduct.

---

## 2. System Architecture

[![PRISM System Architecture](docs/prism-architecture.png)](https://purvabhadange.github.io/PRISM/)

> 🌐 **Interactive System Architecture**: Explore the live interactive architecture diagram with dark/light themes, signal-flow motion tracing, and component source code links at:  
> 👉 [**https://purvabhadange.github.io/PRISM/**](https://purvabhadange.github.io/PRISM/)

### Subsystem Breakdown & Architecture Topology

| Subsystem Layer | Core Component | Key Technologies | Architectural Role & Responsibilities |
| :--- | :--- | :--- | :--- |
| **Presentation Tier** | **Analyst Workstation UI** | React 19, Vite 8, Tailwind CSS v4 | Responsive surveillance workstation with role-based views (Viewer, Analyst, Admin), interactive SVG ego-graph topologies, and real-time triage queues. |
| **Security Perimeter** | **Hardening Middleware & AuthService** | Argon2id, Scrypt, Strict Cookies, CSRF | In-memory sliding-window rate limiting, HTTP-only SameSite=Strict cookies, cryptographic password hashing, and brute-force lockout safeguards. |
| **Application Core** | **FastAPI Asynchronous Gateway** | FastAPI, Starlette, Uvicorn (Port 8000) | High-performance REST routes (29 protected, 3 public) handling surveillance queries, evidence pack compilation, and audit trail verification. |
| **Audit & Governance** | **Decision Audit Service** | SQLite (`decisions.db`), HMAC-SHA256 | Tamper-evident cryptographic hash chaining across case management actions and AI assistant logs with genesis hash verification. |
| **Surveillance Store** | **In-Memory PRISMDataStore** | Pandas, NumPy, Parquet, NetworkX | Pre-indexes transactions and accounts at startup for sub-millisecond query latency and rapid multi-hop ego-graph extraction. |
| **ML & AI Analytics** | **XGBoost Operational Model** | XGBoost (24 Features), TreeSHAP | $F_2$-calibrated operational edge classifier (optimal threshold 0.0094) benchmarked against experimental Graph Neural Networks. |
| **Grounded Assistant** | **Investigation Assistant** | Python, Deterministic Natural Language Templates | Evidence-grounded Suspicious Activity Report (SAR) narrative drafting with programmatic non-guilt compliance safeguards. |

---

## 3. Data & Model Governance Notice

### Synthetic Benchmark Dataset
The surveillance dataset utilized in this benchmark is derived from the **IBM AML synthetic transaction dataset** (100,000 transactions across 118,911 unique accounts). Synthetic transaction generators produce structured graph patterns that serve as a reproducible benchmark; they do not fully exhibit real-world adversarial obfuscation or cross-border jurisdictional friction.

### Operational Model vs. Experimental GNNs
- **Operational Model: 24-Feature XGBoost Champion (`prism_xgb_notype_seed0.pkl`)**:
  Trained strictly on 24 deployment-valid features with zero entity-type look-ahead leakage, sub-millisecond CPU inference latency, and deterministic outputs. It achieves **0.3473 Test AUPRC** and **89.68% Test Recall** at the pre-registered $F_2$ threshold of `0.0094`.
- **Experimental Research Models: Graph Neural Networks (GraphSAGE & GAT)**:
  Directional GraphSAGE and Directional GAT models (6 checkpoints evaluated across seeds 0, 1, 2) remain **experimental research prototypes**. Under pre-registered fusion rules (requiring validation AUPRC gain $\ge 0.01$ and positive 95% bootstrap confidence interval), GNNs did not demonstrate statistically significant additive value over the operational XGBoost model and are **strictly excluded from operational scoring**.

### Repository Data Policy (Untracked Binaries)
To ensure repository security and lightweight version control, **data files, trained model binaries, and SQLite databases are NOT tracked in this git repository**. Specifically:
- `data/` directory contents (including `transactions.parquet`, `transactions.csv`, and pipeline outputs) are excluded by `.gitignore`.
- Binary model checkpoints (`*.pkl`, `*.pt`, `*.parquet`) are excluded by `.gitignore`.
- SQLite database files (`data/auth.db`, `data/decisions.db`) are excluded by `.gitignore`.

---

## 4. Obtaining the Dataset & Regenerating Artifacts

### Option A: Unpack the Demonstration Bundle
If you have received the portable demonstration archive `prism_demo_bundle.zip`:
```powershell
# Extract demo bundle into project root (populates data/ and data/models/)
Expand-Archive -Path prism_demo_bundle.zip -DestinationPath . -Force
```

### Option B: Regenerate from Source Data
To regenerate the processed pipeline outputs and verify model benchmarks using real repository scripts:
```powershell
# 1. Regenerate Phase 3 surveillance alerts and incidents using operational XGBoost:
python scripts/regenerate_phase3_v2.py

# 2. Run the live GNN benchmark reproduction across all 6 checkpoints:
python scripts/reproduce_gnn_comparison.py

# 3. Verify bitwise SHA-256 integrity of the 7 preserved baseline model artifacts:
python scripts/check_artifacts.py
```

---

## 5. Authentication & Role-Based Access Control (RBAC)

PRISM contains **no default hardcoded credentials**. All user accounts reside in local SQLite storage (`data/auth.db`) and are provisioned explicitly or generated per deployment environment.

### Supported Roles & Capabilities
| Role | Permissions & Operational Scope |
| :--- | :--- |
| **`analyst`** | Accesses triage queues, opens alerts and incidents, triggers the grounded compliance assistant, generates SAR narrative drafts, commits case dispositions (`escalate`, `dismiss`, `needs-info`), and marks investigations reviewed. |
| **`admin`** | Manages user accounts via `/api/auth/users` (create, delete, list), administers security configurations, and views high-level surveillance metrics. |
| **`viewer`** | Read-only surveillance access. Assistant generation controls and decision submission buttons are strictly hidden or disabled in the UI and rejected with HTTP 403 on the backend. |

### Provisioning User Accounts
Provision user accounts via the command-line utility:
```powershell
# Create an analyst user with an explicit password:
python scripts/create_user.py --username alice_analyst --role analyst --password "Correct-Horse-Battery-2026!"

# Create an administrator:
python scripts/create_user.py --username admin_ops --role admin --password "SecureAdminVaultKey#42"

# Create a read-only viewer:
python scripts/create_user.py --username auditor_bob --role viewer --password "AuditReviewerPassphrase$99"
```

### Security Architecture
- **Password Storage**: Passwords hashed using Argon2id with random 16-byte salt (or Scrypt fallback).
- **Session Tokens**: Signed cookies (`prism_session`) with `HttpOnly`, `SameSite=Strict`, `Path=/`, and `Max-Age=28800` (8 hours).
- **CSRF Defense**: State-mutating requests (POST, PUT, DELETE, PATCH) require an in-memory `X-CSRF-Token` header.
- **Rate Limiting**: Sliding-window rate limiter keyed strictly by client IP for unauthenticated routes, bounded to 10,000 entries with LRU eviction and hourly cleanup.
- **Brute-Force Lockout**: IP-based lockout after consecutive failed login attempts; `login_attempts` records pruned after 30 days.

---

## 6. Running the Local Demonstration

### Prerequisites
- **Python 3.10+** (64-bit) with `pip`
- **Node.js 18+** with `npm`
- **Google Chrome** or **Microsoft Edge** (for automated headless browser testing)

### Step 1: Install Dependencies
```powershell
# Clone repository
git clone https://github.com/PurvaBhadange/PRISM.git
cd PRISM

# Install Python requirements
pip install -r requirements.txt

# Install frontend dependencies cleanly
cd frontend
npm ci
cd ..
```

### Step 2: Automated Preparation & Launch
Run the automated preparation script to ensure clean ports, initialize fresh audit tables, provision demo credentials, and start all services:
```powershell
# Prepare demo environment, provision demo users, and launch services:
powershell -ExecutionPolicy Bypass -NoProfile -File scripts/prepare_demo.ps1
```
The script will output the provisioned demo credentials and verify system health.

Once running, access:
- **Surveillance Workstation UI**: [http://localhost:5173](http://localhost:5173)
- **Interactive REST API Documentation**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Service Health Endpoint**: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

### Step 3: Stopping the Demonstration
```powershell
# Cleanly shut down all backend and frontend services:
powershell -ExecutionPolicy Bypass -NoProfile -File stop_demo.ps1
```

---

## 7. Testing & Verification Suite

PRISM includes an automated verification harness and test suite:

### Full Verification Runner (9 Gates)
Run the consolidated verification runner with the demo stopped:
```powershell
powershell -ExecutionPolicy Bypass -NoProfile -File scripts/verify_all.ps1
```
The runner validates all 9 gates in sequence:
1. **Gate 1 - Reset Analyst Audit Log**: Recreates fresh `decisions` and `assistant_audit` ledgers and anchors genesis hashes.
2. **Gate 2 - Verify Initial Audit Log Count**: Confirms 0 records in fresh audit tables.
3. **Gate 3 - Full Pytest Test Suite**: Runs 109 test items (108 passed, 0 failed, 1 skipped).
4. **Gate 4 - Audit Log & Real Auth DB Isolation Check**: Verifies `auth.db` SHA-256 hash is preserved without mutation.
5. **Gate 5 - Frontend ESLint**: Runs ESLint across all frontend code (0 errors).
6. **Gate 6 - Frontend Production Build**: Compiles production bundle with Vite (0 errors).
7. **Gate 7 - End-to-End Smoke Test**: Boots backend on isolated port 8019 and runs 9 platform smoke checks.
8. **Gate 8 - Browser End-to-End Test (CDP)**: Executes headless Chrome DevTools Protocol automation across analyst login, alert explanation, audit chaining, SAR drafting, 3 decision dispositions, and viewer role restrictions.
9. **Gate 9 - Baseline Artifact Integrity**: Confirms bitwise SHA-256 matches across all 7 frozen baseline artifacts.

### Individual Test Commands
```powershell
# Run pytest test suite:
pytest tests/ -v

# Run browser end-to-end automation test:
python scripts/test_browser_e2e.py

# Run standalone platform smoke test:
python scripts/smoke_demo.py
```

---

## 8. Benchmark Metrics & Typology Detectors

All figures reflect the operational 24-feature XGBoost model evaluated on the held-out test partition.

### A. Operational Model vs. Research Prototype

| Model Identifier | Architecture | Operational Status | Val AUPRC | Val ROC-AUC | Test AUPRC | Test ROC-AUC | Test Recall | Test Precision | Test $F_2$ |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`prism_xgb_notype_seed0`** | **XGBoost (24 Features)** | **Operational Champion** | **0.3242** | **0.8057** | **0.3473** | **0.8143** | **89.68%** | **19.81%** | **0.5259** |
| `graphsage_v2_best_model` | Direction-Preserving GNN | Experimental Prototype | 0.1736 | 0.7719 | 0.1983 | 0.7766 | N/A | N/A | N/A |

### B. Regulatory Typology Rule Detectors

| Typology Detector | Eligible | Inspected / Examined | Qualified | Emitted | Alert Cap | Inspection Limit | Operational Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Circular Transaction** | 118,666 SCCs | 37 SCCs (183 cycles) | 50 (cap) | 50 | 50 | SCC [3, 150] | Active (Capped) |
| **Rapid Layering** | 24,336 | 500 | 18 | 18 | 50 | 500 nodes | Active (Search-bounded: 18 emitted) |
| **Smurfing / Structuring** | 118,911 | 118,911 | 24 | 24 | 50 | - | Active (Uncapped: all 24 emitted) |
| **Shell Company Funnel** | 118,911 (274 hubs) | 274 | 57 | 50 | 50 | - | Active (Capped) |
| **Dormant Activation** | 64,403 senders (1,557 accounts) | 1,557 | 389 | 50 | 50 | - | Active (Capped) |

### C. Confidence Tier Hierarchy & Corroboration Breakdown

Across the 18-day benchmark, PRISM generated **39,036 total alerts** across 25,683 clustered incidents:
- **Tier 1 (Dual Corroboration)**: **1,050 alerts**.
  - **888 model alerts** corroborated by at least one typology rule on a shared entity.
  - **162 rule alerts** promoted directly into Tier 1 due to high structural confidence.
  - Exactly **133 model alerts** are corroborated by more than one typology rule ($1,021 - 888 = 133$). Corroboration is established by **shared entity**, not necessarily by the same individual transaction.
- **Tier 2 (ML Anomaly Only)**: **37,956 alerts** across all periods (11,570 out-of-sample). Anomaly probabilities clearing the recall-calibrated threshold of `0.009403` (calibrated on validation data to capture ~95.1% of labeled fraud edges on the validation benchmark, accepting ~11.5% validation precision).
- **Tier 3 (Rule Typology Only)**: **30 alerts**. Deterministic heuristic rule detections uncorroborated by ML, preserved to prevent silent omission of known laundering mechanics.

---

## 9. Known Limitations & Methodological Constraints

1. **Prevalence Shift Dependency**: Benchmark fraud prevalence rises chronologically from 4.14% in Training to 4.91% in Validation and 10.27% in Test. Consequently, test precision (19.81%) is higher than validation precision (11.55%). On raw payment rails where base fraud rates approximate ~0.1%, precision will be substantially lower.
2. **GraphSAGE Metric Variance**: Graph Neural Networks exhibit run-to-run differences across seeds and evaluation runs. GraphSAGE models are segregated as experimental research prototypes and are not part of operational scoring.
3. **Synthetic Data Provenance**: Derived from the IBM AML synthetic dataset benchmark. Synthetic generators produce predictable topology that does not fully exhibit real-world adversarial obfuscation or cross-border jurisdictional friction.
4. **TreeSHAP Interpretability**: SHAP attribution values reflect conditional tree attributions on historical training distributions; they do not establish causation, physical intent, or legal determination.

---

## 10. Known Gaps & Operational Caveats

1. **Containerization & Live Graph Database Status**: Docker CLI is installed on the development host, but the Docker Desktop daemon service is inactive. Consequently, the multi-container Docker compose environment was not integration-tested against a live Docker daemon. The FalkorDB Cypher integration is verified via unit tests with mock clients.
2. **Reverse Proxy & Client IP Logging**: The rate limiter and lockout mechanisms track client IP addresses. In production deployments behind a reverse proxy (e.g., NGINX, Cloudflare, AWS ALB), trusted proxy middleware must be configured to extract the real client IP from `X-Forwarded-For`.
3. **Audit Ledger Tail-Truncation**: The SQLite audit trail (`data/decisions.db`) uses HMAC-SHA256 hash chaining to detect internal row modifications. To protect against tail-truncation (deleting recent rows), the head hash must be periodically anchored to an external append-only log or monitoring system.

---

## 11. Compliance Policy & Legal Non-Guilt Language

PRISM strictly complies with regulatory guidelines governing non-prejudicial terminology:
- **Approved Terminology**: *"suspicious transaction indicator"*, *"elevated anomaly score"*, *"corroborated typology"*, *"requires analyst review"*, *"escalated for compliance investigation"*.
- **Prohibited Terminology**: The platform programmatically forbids the terms `"guilty"`, `"criminal"`, `"convicted"`, and `"proven"`.
- Every narrative summary and explanation carries the mandatory disclaimer:  
  `"Requires analyst review. Predictive correlations do not constitute causal proof of unlawful activity."`

---

## 12. Preserved Baseline Artifact Hashes (SHA-256)

Core model artifacts and baseline evaluation files are continuously verified to match bitwise baseline hashes:

```text
data/models/prism_best_model.pkl:          d4512bdfeff2fffab937e8f49cbf46bcee8b27fb91dff53fcb89a2b480ee2148
data/models/prism_best_model_metrics.json:  acaf123cb6c8c5fbcd74779f5d18cbcc07064ed23aa67b077ef6657b9a9021a0
data/models/graphsage_best_model.pt:        43034cf77c53c092897edaece2ae54c55ecbc5383f78268340b0bfac72300df5
data/models/graphsage_metrics.json:         20f34c760138d6937602f2771610b6060110fa795e41260aac920e229d21c6f2
data/models/graphsage_v2_best_model.pt:     f3ae2e1a6b1bf81874ef800785944922420752093381f7e5c2d63b8cce27029f
data/models/graphsage_v2_metrics.json:      8d5458b15fbedc462386ff7070b4695c087727c63ca5dc4c4527814b9d80f560
data/models/graphsage_v2_scaler.json:       8402edb2ce6ee05c9b30da5708d0ded1ce05b1c0bfe89381a67fbaa2c54cc9ea
```

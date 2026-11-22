# PRISM Demonstration Walkthrough & Compliance Script

**Title**: Predictive Risk Intelligence & Suspicious Transaction Monitoring (PRISM)  
**Target Audience**: Head of Financial Crime Compliance, AML Model Risk Officers, Lead Fraud Analysts, and Independent Model Auditors.  
**Demonstration Runtime**: Exactly 5 Minutes.  
**Tone & Style**: Formal financial regulatory compliance, clear operational reasoning, zero ungrounded hype, and strict legal non-guilt language.

---

## Pre-Demo Checklist & Authentication Credentials

1. Execute the automated pre-flight checks:
   ```powershell
   python scripts/check_demo_prereqs.py
   ```
2. Reset the decision audit database for a clean demo state:
   ```powershell
   ./reset_audit_log.ps1
   ```
3. Start the demo environment:
   ```powershell
   ./start_demo.ps1
   ```
4. Verify both URLs:
   - **Surveillance Workstation**: `http://localhost:5173`
   - **Intelligence REST API**: `http://127.0.0.1:8000/docs`

### Demo Role Accounts & Permissions
| Role | Username | Password | Permitted Actions | Restricted Actions |
| :--- | :--- | :--- | :--- | :--- |
| **Viewer** | `viewer_demo` | `ViewerPassword123!` | View dashboards, alerts, incidents, ego graphs, model cards, audit trail | Cannot submit case decisions, draft SAR narratives, or manage users |
| **Analyst** | `analyst_1` | `AnalystPassword123!` | All Viewer actions + record case decisions, invoke Grounded Assistant, draft generic SARs | Cannot provision or disable user accounts |
| **Admin** | `admin_user` | `AdminPassword123!` | Full system access + User Management console (`/admin/users`), password resets | No operational restrictions |

---

## Step 0: Secure Authentication & Role Selection

1. Open browser to `http://localhost:5173/login`.
2. Enter username `analyst_1` and password `AnalystPassword123!`.
3. Click **Sign In**. The system establishes an `HttpOnly`, `SameSite=Strict` session and issues a double-submit `X-CSRF-Token`.
4. Observe the user pill in the top navigation indicating `analyst_1 (analyst)`.

---

## Minute 1: Macro Surveillance Overview & Out-of-Sample Integrity

### What to Click
- Navigate to `http://localhost:5173/` (Dashboard).

### What to Say
> *"Welcome. This is PRISM — our Predictive Risk Intelligence & Suspicious Transaction Monitoring workstation. PRISM is designed for high-velocity transaction rails to fuse predictive machine learning with deterministic regulatory typologies into an auditable triage workflow.*
>
> *Looking at our headline metrics, you'll immediately notice our governance-first design: PRISM displays the **out-of-sample surveillance view by default** (11,818 alerts, 9,926 clustered incidents, 248 Tier 1 alerts, and $5.44B in alerted transaction value). We intentionally avoid highlighting in-sample training figures as primary metrics, because evaluating models on historical training data gives an artificially optimistic view of detection capability.*
>
> *In the **Temporal Partition Distribution** table, our 18-day transaction window is cleanly partitioned into Training (Days 1–7.7; in-sample), Validation (Days 7.7–9.2; threshold calibration), and Held-Out Test (Days 9.2–18.7; quarantined evaluation).*
>
> *At the bottom, our **Regulatory Typology Detectors** table shows our five core heuristic rules. Notice the explicit audit metrics: Eligible, Inspected, Qualified, Emitted, Alert Cap, and Inspection Limit. These rule detections are contextual heuristic signals, not empirical prevalence metrics."*

---

## Minute 2: Tiered Alerts Triage & Dual Corroboration

### What to Click
- Click **Review Tier 1 Queue** button (or navigate to `/alerts?tier=1`).
- In the filter bar, select **Partition: Test Split (Held-Out)** (`/alerts?tier=1&partition=test`).

### What to Say
> *"Let's examine how PRISM manages analyst triage volume through our 3-tier triage hierarchy:*
>
> *- **Tier 1 (Critical Corroborated)**: Contains 1,050 total alerts across the benchmark. Exactly 888 model alerts are corroborated by a regulatory typology rule, and 162 high-priority rule detections are promoted directly into Tier 1.*
> *- **Important Architectural Caveat**: Corroboration is established by **shared entity**, not necessarily by the exact same transaction edge. Furthermore, 133 of our ML alerts are corroborated by more than one typology rule, producing 1,021 rule-corroboration instances in total.*
> *- **Tier 2 (ML Statistical Anomaly)**: Contains high-probability edge anomalies clearing our calibrated $F_2$ threshold of 0.0094 (~95% fraud recall).*
> *- **Tier 3 (Rule Typology Only)**: Preserves deterministic regulatory typologies uncorroborated by ML, guaranteeing zero silent omissions.*
>
> *Now, let's filter to the **Held-Out Test Partition** and inspect alert `ALERT_ML_00265` — the highest-ranked model alert for review."*

---

## Minute 3: Deep Alert Forensics & Grounded Assistant

### What to Click
- Click on **`ALERT_ML_00265`** in the alerts table (`/alerts/ALERT_ML_00265`).
- Scroll to the **Compliance Assistant** panel on the right.
- Click **Explain Alert (Grounded)**.
- Once generated, click **Mark Reviewed by Analyst**.

### What to Say
> *"Here in the Alert Forensics view for `ALERT_ML_00265`, we observe a transaction edge between Sender `241121-80F01B390` and Receiver `17863-810C289B0`.*
>
> *Beneath the metrics, PRISM provides **TreeSHAP Local Attributions** showing feature drivers: elevated transaction flow, abnormal sender velocity, and atypical payment rail concentration.*
>
> *Now observe our **Grounded Compliance Assistant** on the right. When we click 'Explain Alert', the assistant synthesizes a grounded briefing:*
> *1. **Strict Non-Guilt Policy**: The text contains mandatory neutral language ('requires analyst review') and strictly excludes prohibited legal terms like 'guilty', 'criminal', or 'convicted'.*
> *2. **Physical Data Grounding**: Every cited account ID and dollar amount is validated against the alert's immutable evidence pack.*
> *3. **Cryptographic Accountability**: Clicking 'Mark Reviewed' signs and appends this review to our tamper-evident audit ledger with an HMAC-SHA256 signature.*
>
> *Now, let's click on the parent case: **`INC-25610`**."*

---

## Minute 4: Incident Clustering & SAR Narrative Drafting

### What to Click
- Click the link to **`INC-25610`** (`/incidents/INC-25610`).
- Scroll to the **Compliance Assistant** panel.
- Click **Draft SAR Narrative (Generic Format)**.
- Click **Inspect Evidence Pack JSON** to view the underlying verified data payload.

### What to Say
> *"Isolated transaction alerts miss coordinated laundering syndicates. PRISM clusters alerts using **Union-Find connected components** into unified Incidents.*
>
> *In `INC-25610`, the system grouped 12 member alerts across 12 interconnected accounts with a deduplicated flow of $99,677.77.*
>
> *In the Compliance Assistant panel, clicking 'Draft SAR Narrative' produces a structured 5-part generic SAR narrative draft:*
> *1. **Summary of Suspicious Activity** (Incident ID, date span, total amount).*
> *2. **Subject & Entity Identification** (all participating accounts and institution IDs).*
> *3. **Chronological Transaction Flow** (exact edge transactions).*
> *4. **Detection Typology & Pattern Analysis** (fired rules and ML risk drivers).*
> *5. **Disposition & Recommendation** (preserves mandatory human review notice).*
>
> *Notice that every referenced entity and amount matches the raw JSON evidence pack exactly. There are zero hallucinated transaction numbers or phantom accounts."*

---

## Minute 5: Case Action, Audit Chain Verification & Model Governance

### What to Click
- Scroll to the **Record Analyst Decision** form on `INC-25610`.
- Select action: **Escalate for Senior AML Review**.
- In the rationale field, enter:
  `"Coordinated structuring activity confirmed across clustered network INC-25610. Escalating for formal SAR filing."`
- Click **Submit Case Decision**.
- Navigate to **Audit Trail** (`/audit`). Point to the cryptographic **Ledger Head Hash**.
- Navigate to **Model & Limitations** (`/model-card`). Scroll to the **Experimental GNN Research Models** table.

### What to Say
> *"To complete our triage, we submit our formal escalation disposition. The workstation cryptographically hashes the record, links it to the previous decision's HMAC signature, and persists it to the audit ledger.*
>
> *In the **Audit Trail** page, every supervisor, compliance officer, or regulatory examiner can verify the unbroken cryptographic hash chain from the Genesis block to the current Head Hash.*
>
> *Finally, on the **Model & Limitations** page, we observe our strict model governance:*
> *- **Operational Baseline**: The leak-free 24-feature XGBoost champion remains the sole operational scoring engine.*
> *- **Experimental GNN Research**: Under the amber governance banner, we document our Directional GraphSAGE and Directional GAT research benchmarks (AUPRC 0.1736 and 0.1691), along with our paired bootstrap test (+0.0648, 95% CI [0.0436, 0.0871]) and rank-fusion experiments.*
> *- **Governance Freeze**: In strict adherence to Model Risk Management (SR 11-7), experimental GNN models are quarantined from production triage queues until dual-running requirements are fulfilled.*
>
> *Thank you. I welcome any questions regarding our architecture, security controls, or detection algorithms."*

---

## Quick Q&A Reference for Demonstrators

| Question | Approved Plain-Spoken Compliance Answer |
| :--- | :--- |
| **"Why is GraphSAGE not used for live scoring?"** | *"GraphSAGE v2 is an experimental inductive GNN prototype. While it demonstrated promising graph representation, it has higher inference latency and minor run-to-run metric variance. XGBoost is faster, 100% deterministic, easier to explain to regulators via TreeSHAP, and leak-free."* |
| **"Why does Tier 1 show 1,050 and not 1,021?"** | *"1,050 is 888 model alerts corroborated by at least one rule plus 162 rule alerts promoted to Tier 1. The 1,021 number is the sum of rule instances; 133 model alerts matched more than one typology rule."* |
| **"Can the Assistant automatically file a SAR with financial regulators?"** | *"No. By regulatory policy, PRISM is strictly a decision-support workstation. It prepares structured evidence packages and standardized drafts, but filing requires human compliance officer review and cryptographic sign-off."* |
| **"How is the audit trail protected against tampering?"** | *"Each decision and assistant action is chained using HMAC-SHA256, where each record incorporates the cryptographic hash of the previous record. Any modification to historical records invalidates the entire chain up to the head hash."* |

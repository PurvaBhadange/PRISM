# PRISM Demonstration Walkthrough & Compliance Script

**Title**: Predictive Risk Intelligence & Suspicious Transaction Monitoring (PRISM)  
**Target Audience**: Head of Financial Crime Compliance, AML Model Risk Officers, Lead Fraud Analysts, and Independent Model Auditors.  
**Demonstration Runtime**: Exactly 5 Minutes.  
**Tone & Style**: Formal financial regulatory compliance, clear operational reasoning, zero ungrounded hype, and strict legal non-guilt language.

---

## Pre-Demo Checklist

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

---

## Minute 1: Macro Surveillance Overview & Out-of-Sample Integrity

### What to Click
- Open browser to `http://localhost:5173/` (Dashboard).

### What to Say
> *"Welcome. This is PRISM — our Predictive Risk Intelligence & Suspicious Transaction Monitoring workstation. PRISM is designed for high-velocity transaction rails to fuse predictive machine learning with deterministic regulatory typologies into an auditable triage workflow.*
>
> *Looking at our headline metrics, you'll immediately notice our governance-first design: PRISM displays the **out-of-sample surveillance view by default** (11,818 alerts, 9,926 clustered incidents, 248 Tier 1 alerts, and $5.44B in alerted transaction value). We intentionally avoid highlighting in-sample training figures as primary metrics, because evaluating models on historical training data gives an artificially optimistic view of detection capability.*
>
> *In the **Temporal Partition Distribution** table, our 18-day transaction window is cleanly partitioned into Training (Days 1–7.7; in-sample), Validation (Days 7.7–9.2; threshold calibration), and Held-Out Test (Days 9.2–18.7; quarantined evaluation).*
>
> *At the bottom, our **Regulatory Typology Detectors** table shows our five core heuristic rules. Notice the explicit audit metrics: Eligible, Inspected, Qualified, Emitted, Alert Cap, and Inspection Limit. For instance, Dormant Activation identified 389 qualifying accounts meeting the $5,000 post-gap flow threshold (from 1,557 accounts with >= 7-day dormancy among 64,403 senders), capped at 50 emitted. Rapid Layering inspected the first 500 of 24,336 eligible dual-degree nodes in graph order and emitted 18 qualifying chains. Circular Transaction inspected 37 non-trivial SCCs (183 cycles) with 118,629 single-node/trivial SCCs excluded by size bound [3, 150]. These rule detections are contextual heuristic signals, not empirical prevalence metrics."*

### Key Talking Points & Caveat Defenses
- **Why out-of-sample by default?** Prevents data science optimism; compliance committees require evaluation on unseen data.
- **Why are rule detectors capped at 50?** Heuristic detectors can flood triage queues. Capping enforces bounded triage queues while ML handles broad anomaly scoring.

---

## Minute 2: Tiered Alerts Triage & Dual Corroboration

### What to Click
- Click **Review Tier 1 Queue** button (or navigate to `/alerts?tier=1`).
- In the filter bar, select **Partition: Test Split (Held-Out)** (`/alerts?tier=1&partition=test`).

### What to Say
> *"Let's examine how PRISM manages analyst triage volume through our 3-tier triage hierarchy:*
>
> *- **Tier 1 (Critical Corroborated)**: Contains 1,050 total alerts across the benchmark. These are not arbitrary scores: exactly 888 model alerts are corroborated by a regulatory typology rule, and 162 high-priority rule detections are promoted directly into Tier 1.*
> *- **Important Architectural Caveat**: Corroboration is established by **shared entity**, not necessarily by the exact same transaction edge. Furthermore, 133 of our ML alerts are corroborated by more than one typology rule, producing 1,021 rule-corroboration instances in total.*
> *- **Tier 2 (ML Statistical Anomaly)**: Contains high-probability edge anomalies clearing our calibrated $F_2$ threshold of 0.0094. This threshold is specifically tuned on validation data to achieve ~95% fraud recall, accepting ~11.5% validation precision.*
> *- **Tier 3 (Rule Typology Only)**: Preserves deterministic regulatory typologies uncorroborated by ML, guaranteeing zero silent omissions.*
>
> *Now, let's filter to the **Held-Out Test Partition** and inspect alert `ALERT_ML_00265` — the highest-ranked model alert for review."*

### Key Talking Points & Caveat Defenses
- **Why not sum rule counts to get Tier 1?** Summing individual typology counts gives 1,021, not 888. The 133 difference represents multi-typology corroboration on the same entity.
- **Why is Tier 2 large?** AML detection prioritizes recall over precision; missing a laundering ring carries severe regulatory penalties, while false positives are triaged systematically.

---

## Minute 3: Deep Alert Forensics & TreeSHAP Explainability

### What to Click
- Click on **`ALERT_ML_00265`** in the alerts table (`/alerts/ALERT_ML_00265`).

### What to Say
> *"Here in the Alert Forensics view for `ALERT_ML_00265`, the highest-ranked model alert for review, we observe a transaction edge between Sender `241121-80F01B390` and Receiver `17863-810C289B0`. Benchmark labels are used only for evaluation; the alert detail does not show them.
>
> *Notice three critical surveillance signals:*
> *1. **ML Score**: Operational XGBoost evaluated this edge with a risk score of `0.9982` (well above our `0.0094` threshold).*
> *2. **Corroborating Typology**: Flagged by the **Smurfing / Structuring** heuristic detector.*
> *3. **Recurrence Level**: Tagged with neutral label `'Seen in 3+ windows'`.*
>
> *Beneath the metrics, PRISM provides **TreeSHAP Local Attributions**. Rather than a black-box score, analysts see exactly which feature values drove the escalation: elevated transaction flow, abnormal sender velocity, and atypical payment rail concentration.*
>
> *Crucially, note the mandatory compliance banner: `'SHAP attributions indicate predictive correlation on historical benchmark data, not causal confirmation of suspicious activity. Requires analyst review.'` In strict accordance with model governance policy, PRISM never asserts legal guilt; it surfaces calibrated evidence for human adjudication."*
>
> *Now, let's click on the parent case: **`INC-25610`**."*

### Key Talking Points & Caveat Defenses
- **Are benchmark labels visible to the analyst?** No. Benchmark labels are used only for evaluation; the alert detail does not show them, preventing confirmation bias during investigation.
- **Are SHAP values legal proof?** No. SHAP values explain model feature importance relative to the base margin; human analysts verify bank statements and business context.
- **Why neutral recurrence labels?** Prevents prejudicial bias before human verification.

---

## Minute 4: Incident Clustering & Graph Topology Analytics

### What to Click
- Click the link to **`INC-25610`** (`/incidents/INC-25610`).
- Scroll through the evidence summary markdown.
- Click on Sender account **`241121-80F01B390`** (`/accounts/241121-80F01B390`).
- Click **Explore Topology Subgraph** (`/accounts/241121-80F01B390/graph`).

### What to Say
> *"Isolated transaction alerts miss coordinated laundering syndicates. PRISM clusters alerts using **Union-Find connected components** into unified Incidents.*
>
> *In `INC-25610`, the system grouped 12 member alerts across 12 interconnected accounts into a single coherent investigation with deduplicated transaction flow of $99,677.77.
>
> *Some incidents are very large because entity overlap merges clusters (for example one with 431 alerts); analysts would split them.**
>
> *Review the **Evidence Summary**: this narrative is generated by a deterministic template engine that strictly references verified database IDs. Notice how every referenced Alert ID and Transaction ID is hyperlinked and grounded in physical data — eliminating AI hallucination risks completely.*
>
> *Let's navigate to the primary account `241121-80F01B390` and open the **Topology Subgraph**. Here we visualize the 1-hop ego network (3 nodes, 2 directed links). Nodes represent transacting accounts and directed links represent transaction edges. Red highlighted edges signify flagged suspicious flow.*
>
> *Analysts can inspect immediate counterparties, detect rapid layering passes, and verify cyclic return flows with sub-second responsiveness."*

### Key Talking Points & Caveat Defenses
- **How are incidents clustered?** Weakly connected component clustering via Union-Find algorithm over flagged alert entities.
- **Why not use an unconstrained LLM for incident summaries?** Hallucinated transaction IDs or amounts in regulatory filings create severe compliance liability. PRISM anchors narrative summaries strictly to deterministic database records.

---

## Minute 5: Human-in-the-Loop Case Action & Model Governance

### What to Click
- Scroll to the **Record Analyst Decision** form on `INC-25610` or `ALERT_ML_00265`.
- Select action: **Escalate for Senior AML Review**.
- In the notes field, enter:
  `"Coordinated structuring activity confirmed across clustered network INC-25610. Corroborated by smurfing typology. Escalating for formal Suspicious Activity Report (SAR) filing."`
- Click **Submit Case Decision**. Observe confirmation.
- Navigate to **Audit Trail** (`/audit`).
- Navigate to **Model & Limitations** (`/model-card`).

### What to Say
> *"To close the investigation loop, PRISM enforces strict Human-in-the-Loop governance. An AI or ML model cannot file a regulatory SAR or close an alert.*
>
> *We record our escalation decision. The workstation instantly logs the action into our append-only SQLite audit database with an immutable ISO-8601 UTC timestamp.*
>
> *In the **Audit Trail** page, every supervisor, external auditor, or FIU examiner can review the chronological record of analyst dispositions.*
>
> *Finally, let's look at the **Model & Limitations** page. Here we document full regulatory disclosures:*
> *- **Prevalence Dependency**: Fraud prevalence rises from 4.14% in training to 10.27% in test. Precision depends on prevalence; in raw bank rails with ~0.103% base rate, illustrative precision would be ~0.22% with the test FPR (41.13%) and TPR (89.68%).*
> *- **Uncalibrated Model Scores**: Model scores are uncalibrated and saturate near 1.00; ordering among top scores is not meaningful.*
> *- **Status of GraphSAGE v2**: GraphSAGE is documented as an **experimental research model and is NOT part of operational scoring**. While GraphSAGE achieves 0.1736 Val AUPRC, recomputed metrics exhibit minor run-to-run variance (unexplained; documented as a limitation). Our production pipeline relies exclusively on the leak-free 24-feature XGBoost champion.*
>
> *Thank you. I am ready to answer your questions or drill into any aspect of the codebase."*

---

## Quick Q&A Reference for Demonstrators

| Question | Approved Plain-Spoken Compliance Answer |
| :--- | :--- |
| **"Why is GraphSAGE not used for live scoring?"** | *"GraphSAGE v2 is an experimental inductive GNN prototype. While it demonstrated promising graph representation, it has higher inference latency and minor unexplained run-to-run metric variance. XGBoost is faster, 100% deterministic, easier to explain to regulators via TreeSHAP, and leak-free."* |
| **"Why does Tier 1 show 1,050 and not 1,021?"** | *"1,050 is 888 model alerts corroborated by at least one rule plus 162 rule alerts promoted to Tier 1. The 1,021 number is the sum of rule instances; 133 model alerts matched more than one typology rule."* |
| **"Can PRISM automatically file a SAR with the FIU?"** | *"No. By regulatory policy, PRISM is strictly a decision-support workstation. It prepares structured evidence packages and drafts, but filing requires human compliance officer review and sign-off."* |
| **"Why are rule detector counts capped at 50?"** | *"The rule detectors are heuristic graph filters designed to provide corroborating signals for prioritization. They are capped at 50 per run to prevent queue flooding; their emission counts must not be interpreted as empirical fraud prevalence."* |

# PRISM — Fraud Intelligence Layer Architecture

> **Document Type:** Fraud Intelligence Engineering Specification  
> **Status:** IMPLEMENTED & EMPIRICALLY VERIFIED  
> **Target Subsystem:** `PRISM/ml/pipelines/`  
> **Last Updated:** 2026-11-15  

---

## 1. Overview & Objectives

The Fraud Intelligence Layer bridges raw machine learning risk scores and high-level financial investigations. It performs three critical operations:
1. **Confidence Tiering**: Fuses statistical ML risk probabilities with deterministic rule typologies into a 3-tier triage hierarchy.
2. **Temporal Recurrence Analysis**: Measures entity re-offense frequencies across discrete 24-hour rolling windows to separate isolated anomalies from coordinated serial syndicates.
3. **Anti-Snowball Incident Clustering**: Uses disjoint-set Union-Find with high-degree hub filtering to group related alerts into actionable Incidents without collapsing independent laundering rings into unreadable super-clusters.

---

## 2. 3-Tier Alert Confidence Hierarchy

In production AML compliance, alert volume must be prioritized to prevent analyst fatigue while guaranteeing zero missed critical threats:

```mermaid
flowchart TD
    ML["ML Edge Scorer (Threshold = 0.0109)"] --> FUSE{"Confidence Tiering Fusion"}
    RULES["Heuristic Rule Suite (5 Typologies)"] --> FUSE
    
    FUSE -->|ML >= Threshold AND Rule Corroborated| T1["Tier 1: Critical (Dual Agreement)\nImmediate Analyst Queue"]
    FUSE -->|ML >= Threshold Only| T2["Tier 2: High (ML Anomaly)\nSecondary Automated Worklist"]
    FUSE -->|Rule Only (Uncorroborated Typology)| T3["Tier 3: Medium (Rule Typology Only)\nCompliance Narrative Review Queue"]
```

### Empirical Distribution on Benchmark (100k transactions):
- **Tier 1 (Weak Entity-Level Corroboration)**: **1,056 alerts** (877 ML edge alerts + 179 heuristic rule alerts sharing an account endpoint).
- **Tier 2 (High - ML Anomaly Only)**: **36,542 alerts** (Statistical edge anomalies clearing $F_2$ threshold 0.0109 without rule matches).
- **Tier 3 (Medium - Rule Typology Only)**: **29 alerts** (Deterministic rule typologies lacking statistical ML edge corroboration).
- **Total Operational Alerts**: **37,627 alerts** (Exactly $1,056 + 36,542 + 29 = 37,627$; **0 alerts suppressed**).

### 2.1 Complete Alert-Count Reconciliation & Audit
Tracing all alerts through each stage of the pipeline produces the following exact reconciliation:

| Pipeline Stage | ML Alerts | Rule Alerts | Total Alerts | Notes |
|---|---|---|---|---|
| **1. Raw Generated** | 37,419 | 208 | 37,627 | Scored edges $\ge 0.0109$ and rule suite outputs |
| **2. Filtered / Suppressed** | 0 | 0 | **0** | **Zero Suppression**: All valid rule typologies retained in Tier 3 |
| **3. Retained After Filtering** | 37,419 | 208 | 37,627 | Active alerts entering confidence tiering |
| **4. Tier 1 Corroborated** | **877** | **179** | **1,056** | Corroborated at entity level (shared account endpoint) |
| **5. Tier 2 (ML Only)** | **36,542** | 0 | **36,542** | $37,419 - 877 = 36,542$ uncorroborated ML alerts |
| **6. Tier 3 (Rule Only)** | 0 | **29** | **29** | $208 - 179 = 29$ uncorroborated rule typologies retained |
| **7. Final Persisted (`prism_alerts.json`)** | **37,419** | **208** | **37,627** | Exactly $1,056\text{ (T1)} + 36,542\text{ (T2)} + 29\text{ (T3)} = 37,627$ alerts |

### 2.2 Deep Investigation of Uncorroborated Rule Alerts & Retention Rationale
Prior to remediation, 27–30 rule alerts were suppressed under the assumption that heuristic rule alerts without ML corroboration were "low precision noise." An empirical audit of the underlying transaction records revealed this assumption to be dangerously flawed:
1. **Critical True-Fraud Rings Uncovered in Uncorroborated Alerts**:
   - `ALERT_RULE_LAYER_0013` (Rapid Layering): Contained **22 ground-truth fraudulent transactions** spanning an active laundering chain.
   - `ALERT_RULE_LAYER_0015` (Rapid Layering): Contained **6 ground-truth fraudulent transactions**.
   - `ALERT_RULE_FUNNEL_0006` (Shell Company Funnel): Contained **5 ground-truth fraudulent transactions** moving **$87,774,851.55** in pass-through volume!
2. **Why ML Failed to Corroborate These High-Impact Rings**:
   - The ML edge classifier operates on aggregate pairwise statistics (`txn_count`, `avg_amount`, `upi_share`, node degree).
   - Multi-hop structural typologies (such as 3-hop layering chains or rapid funneling across disparate intermediate nodes) involve individual transfer legs whose pairwise statistics appear indistinguishable from routine commercial payments.
   - The ML model missed these edges, but the deterministic rule engine correctly detected the multi-hop network geometry.
3. **Regulatory Compliance Principle**:
   - In anti-money laundering compliance, suppressing a deterministic rule detection simply because an experimental ML classifier did not confirm it is a regulatory violation.
   - All deterministic typologies are retained in **Tier 3 (Rule Typology Only - Uncorroborated by ML)**, tagged with an explicit advisory label: `"Rule-based structural detection without statistical ML corroboration."` This maintains auditability and prevents silent true-positive omissions.

### 2.2 Misleading Entity-Level Corroboration & Phase 3 Limitation
1. **Critical Assessment of Entity-Level Corroboration**:
   - **Weak Corroboration**: The current corroboration logic checks `any(e in ml_entities for e in rule_alert['entities'])`. This operates strictly at the **entity (account) level**, not at the directed counterparty edge $(u \to v)$ level.
   - **No Independent Evidence**: Sharing an account endpoint does *not* prove that the ML edge topology and the rule typology describe the same money laundering operation. Unrelated transfers touching high-degree accounts or active mules are automatically promoted to Tier 1.
   - **Formal Labeling**: All Tier 1 alerts have been updated with `tier_label: "Tier 1 (Weak Entity-Level Corroboration - Shared Account)"`, `corroboration_type: "weak_entity_level"`, and an explicit caveat. Entity-level corroboration must **not** be presented as independent corroborating evidence.
   - **Unresolved Phase 3 Limitation**: Establishing strict directed edge-level corroboration $(u \to v \in \text{Rule Edges})$ is designated as an unresolved limitation of Phase 3, with formal migration scheduled for Phase 4.

2. **False Discovery Rate (FDR) vs. False Positive Rate (FPR)**:
   - **86.6% was False Discovery Rate (FDR), NOT False Positive Rate (FPR)**:
     - The previously cited 86.6% figure was calculated across the entire 100k dataset edge pool:
       $$\text{FDR} = \frac{\text{False Positives}}{\text{Total Predicted Positives}} = \frac{32,423}{37,419} = 86.65\% = 1 - \text{Precision}$$
     - In clinical and statistical terminology, **FDR** measures the proportion of dispatched alerts that are false alarms ($1 - \text{Precision}$).
     - The true **False Positive Rate (FPR)** measures the proportion of actual negative entities incorrectly flagged:
       $$\text{FPR} = \frac{\text{FP}}{\text{FP} + \text{TN}} = \frac{5,041}{5,041 + 8,127} = 38.28\% \text{ (on Held-Out Test Edges)}$$
       $$\text{FPR} = \frac{5,144}{5,144 + 8,316} = 38.22\% \text{ (on Held-Out Test Transactions)}$$
   - **Scope of the 37,578-Alert Artifact**:
     - The persisted artifact `prism_alerts.json` represents **historical portfolio surveillance over the entire 100k transaction dataset** (`df_clean`), covering Train (70%), Validation (15%), and Test (15%) splits.
     - It serves as an operational back-testing simulation and graph visualization artifact, **not** a measure of held-out generalization performance (which is strictly documented on the 15% test partition in `MODEL_EVALUATION_REPORT.md`).

---

## 3. Heuristic Typology Suite

The rule detector suite (`ml/pipelines/rule_detectors.py`) scans the property graph for 5 classic financial crime patterns:
1. **Circular Transactions (Round-Tripping)**: Cycles of length $k \in [3, 6]$ where funds loop back to the originator.
2. **Rapid Layering**: Linear chains of $\ge 3$ sequential transfers occurring within rapid succession.
3. **Smurfing / Structuring**: Multiple transactions clustering just below the regulatory reporting threshold ($\$10,000$, typically in the $\$9,000$–$\$9,999$ range).
4. **Shell Company Funnels**: Accounts exhibiting an in/out flow ratio near $1.0$ ($0.90 \le \text{ratio} \le 1.10$) with negligible holding duration.
5. **Dormant Account Reactivation**: Accounts that remain inactive for $\ge 90$ days and suddenly process transactions exceeding $\$10,000$.

---

## 4. Anti-Snowball Incident Clustering via Union-Find

A known pathology in financial graph clustering is the **"Snowball Effect"**:
- High-degree utility accounts (crypto exchange deposit addresses, payment gateway settlement accounts, large commercial utility billers) interact with thousands of unrelated customers.
- Naive connected component clustering causes every distinct laundering ring touching that utility account to merge into a single, massive 10,000-node "super-incident" that no human analyst can investigate.

### PRISM Hub-Protection Algorithm:
1. Construct bipartite mapping from entities to alert occurrences.
2. Identify hub accounts exceeding frequency threshold ($>20\%$ of all alerts) or graph degree threshold ($>1.5\%$ of graph nodes).
3. In Union-Find execution, **hub entities are explicitly barred from creating component unions**. Only genuine non-hub counterparties merge alert components.

### Empirical Clustering Outcome:
- Total Alerts: **37,627**
- Clustered Incidents: **25,099 distinct Incidents**
- Average Incident Size: **1.5 alerts per incident** (clean, localized, and highly investigable).

---

## 5. Temporal Recurrence & Escalation Logic

Incidents are tracked across discrete 24-hour time windows ($W_1, W_2, \dots, W_k$):
- **Level 1 (Suspected)**: All alert activity confined to a single discrete 24-hour window ($k=1$).
- **Level 2 (Investigate)**: Activity observed across exactly 2 discrete 24-hour windows ($k=2$). Indicates persistent intent.
- **Level 3 (Recurring Pattern / Syndicate)**: Serial activity detected across $\ge 3$ distinct 24-hour windows ($k \ge 3$). Automatically escalated to highest priority and highlighted as a serial money laundering ring.

### 5.1 Technical Audit & Verification of Discrete Window Recurrence
1. **Insufficiency of `first_seen` and `last_seen` Timestamps**:
   - `first_seen` and `last_seen` capture at most two endpoints in time.
   - They cannot determine whether transactions occurred in intermediate windows (e.g. Day 1 and Day 5 with no Day 3 activity has 2 windows $\to$ Level 2, whereas Day 1, Day 3, and Day 5 has 3 windows $\to$ Level 3).
   - Assuming all intermediate days are active falsely promotes non-recurring gaps to Level 3.
   - Relying on `last_seen` alone falsely collapses multi-window series into Level 1.
2. **Implementation Fix Implemented**:
   - Updated `build_graph_context` in `ml/features/context.py` to aggregate the full list of distinct transaction timestamps (`timestamps`) directly onto every graph edge.
   - Updated `derive_alert_timestamps` in `ml/pipelines/recurrence.py` to collect all datetimes across an alert's constituent edges and connected incident edges for single-entity alerts (`Dormant Activation`, `Shell Company Funnel`).
   - Populated `entity_windows[e]` by mapping every transaction timestamp to its discrete 24-hour window index relative to $t_0 = \min(\text{valid\_times})$.
   - Evaluated `n_windows = len(entity_windows[e])` against exact discrete thresholds ($k \ge 3 \implies \text{L3}$, $k=2 \implies \text{L2}$, $k=1 \implies \text{L1}$).
3. **Empirical Recurrence Verification on Complete Portfolio (37,627 alerts)**:
   - **Level 3 (Serial Rings / $\ge 3$ windows)**: **12,702 alerts (33.76%)**
   - **Level 2 (Multi-Window Re-Offenders / 2 windows)**: **8,036 alerts (21.36%)**
   - **Level 1 (Suspected / Single-Window)**: **16,889 alerts (44.88%)**
   - **Missing Timestamp Count**: **0 alerts (0.00%)** — 100% discrete timestamp resolution.

---

## 6. Surveillance Paradigm Clarification: Batch Relationship Monitoring vs Real-Time Interception

PRISM is strictly a **batch counterparty relationship surveillance model**:
- The model extracts 30 features summarizing graph topology and aggregated transfer behavior over an observation window.
- It does **not** perform real-time, sub-millisecond payment stream interception.
- Alert generation and recurrence escalation represent periodic portfolio auditing (e.g. daily/weekly compliance batch runs). Real-time streaming interception with sliding historical windows is reserved for future architecture phases.

---

## 7. Persisted Artifacts

All outputs are serialized in `PRISM/data/processed/pipeline_outputs/`:
- `prism_alerts.json`: Full JSON list of all 37,627 alerts with confidence tiers, corroborated typologies, and discrete recurrence tags.
- `prism_incidents.json`: Full JSON list of all 25,099 clustered incidents with member alert IDs, involved counterparties, worst severity, and max ML score.
- `pipeline_summary.json`: Comprehensive execution metadata, timing, split statistics, and metric summaries.

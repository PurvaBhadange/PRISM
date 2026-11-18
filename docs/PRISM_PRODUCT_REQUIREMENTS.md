# PRISM — Product Requirements Document (PRD)

> **Project Name:** PRISM — Predictive Risk Intelligence & Suspicious Transaction Monitoring  
> **Product Category:** Financial Crime Intelligence & Anti-Money Laundering (AML) Surveillance Platform  
> **Target Release:** v1.0.0  
> **Status:** APPROVED & LOCKED  

---

## 1. Problem Statement

Financial crime and money laundering inflict trillions of dollars in annual global economic damages. Modern money launderers exploit banking rails through sophisticated multi-layered maneuvers:
- **Structuring (Smurfing)**: Splitting illicit funds into small transactions below regulatory cash reporting thresholds.
- **Rapid Layering**: Routing funds across dozens of intermediary accounts, payment rails, and shell corporations within minutes.
- **Round-Tripping (Cycles)**: Creating circular fund movements to fabricate business legitimacy.
- **Collusion & Synthetic Identities**: Creating networks of mule accounts sharing mobile devices, IP subnets, or forged identity credentials.

Conventional transaction monitoring architectures in commercial and public-sector banks fail against these topologies because:
1. They rely on **nightly batch SQL scripts** (T+1 latency), catching transactions long after funds have left the financial institution.
2. They generate **massive false-positive volumes (>95%)**, overwhelming compliance teams with redundant alerts.
3. They lack **transparent explainability**, deploying opaque models whose scoring logic cannot be defended in regulatory audits or FIU filings.
4. They treat Machine Learning as an afterthought or a black-box scoring service, divorcing it from deep exploratory data science, temporal validation, and investigative workflows.

---

## 2. Project Vision & Objectives

**PRISM** is an **ML-first financial crime intelligence and investigation platform** that merges rigorous data science, gradient-boosted and graph neural network modeling, dynamic graph topology analytics, and evidence-grounded generative AI.

### Core Objectives
1. **ML-First Integrity**: Establish an end-to-end, scientifically defensible machine learning lifecycle (leakage-safe feature engineering, class imbalance handling, temporal validation, $F_2$ threshold optimization, and SHAP local attributions).
2. **Sub-Millisecond Transaction Scoring**: Detect high-risk transfers at ingestion time with sub-millisecond inference latency.
3. **Multi-Hop Fund Flow & Topology Intelligence**: Model counterparties as an interactive property graph in FalkorDB, executing temporal-causal money tracing and cycle discovery.
4. **Governed, Evidence-Grounded AI Copilot**: Assist investigators with an autonomous agent that cites concrete graph evidence, operates under deterministic policy safety rails (P0–P4), and never acts without human approval.
5. **Regulatory Defensibility & Auditability**: Provide complete evidentiary provenance, cryptographically tamper-evident SHA-256 case audit trails, and automated Suspicious Activity Report (SAR) generation.

---

## 3. Target Users and Persona Roles

PRISM enforces strict Role-Based Access Control (RBAC) across three distinct user roles:

| Role | Persona | Key Responsibilities in PRISM |
|---|---|---|
| **Investigator** | Financial Crime Analyst / AML Investigator | Triages alerts, analyzes risk scores and SHAP feature attributions, runs multi-hop graph fund traces, commands the AI Investigator Copilot, records findings, and compiles SAR packages. |
| **Supervisor** | AML Compliance Officer / Team Lead | Reviews escalated cases, audits AI decision traces, approves or rejects high-impact actions (account watchlisting, EDD, STR filings), and oversees compliance SLAs. |
| **Admin** | Systems Administrator / Model Governance Lead | Manages detection thresholds, monitors model drift and inference latency, oversees FalkorDB and Kafka health, and inspects system audit logs. |

---

## 4. Architectural Priorities & Allocation

To preserve PRISM's distinct identity as an ML-first platform, technical development follows this strict weight allocation:

- **60% Machine Learning & Data Science**:
  - Systematic exploratory data analysis (EDA) and distribution profiling.
  - Strict leakage-safe temporal feature engineering.
  - Baseline model comparison (Logistic Regression, Random Forest, XGBoost, Graph Neural Networks).
  - Class imbalance strategies (cost-sensitive learning, scale_pos_weight).
  - Time-aware chronological cross-validation.
  - Operating decision threshold optimization using $F_2$ ($\beta=2.0$).
  - Full local and global SHAP interpretability.
- **25% Generative AI & Agent Architecture**:
  - Evidence-grounded investigator agent driven by Gemini and Claude.
  - Standardized tool integration via Model Context Protocol (MCP).
  - Deterministic policy enforcement (P0 floor safety, P1 escalation basis, P2 STR bar, P4 precedent memory).
  - Grounding validation and transaction citation checks.
- **15% Graph Analytics**:
  - FalkorDB property graph modeling (`Account`, `TXN`, `Device`, `IP`, `KYC`).
  - Optimized Cypher queries for temporal-causal tracing and cycle detection.
  - In-database PageRank, WCC, and Label Propagation analytics.

---

## 5. Functional Requirements

### 5.1 Ingestion & Preprocessing
- **FR-1.1**: Ingest heterogeneous transaction feeds (IBM AML, PaySim, synthetic streams) in CSV and Parquet formats.
- **FR-1.2**: Validate schema compliance, handle missing values, and normalize currency rates to USD equivalents using reference FX tables.
- **FR-1.3**: Support real-time message consumption via Kafka topic subscription with automatic in-process fallback when no broker is available.

### 5.2 Feature Engineering
- **FR-2.1**: Extract 30 edge-level behavioral, graph-topological, and temporal features without look-ahead target leakage.
- **FR-2.2**: Vectorize temporal calculations (night ratios, weekend ratios, velocity windows) to support sub-millisecond edge feature extraction.
- **FR-2.3**: Cache node-level graph metrics (in/out strengths, SCC memberships) to avoid redundant traversals during scoring.

### 5.3 ML Model Training, Evaluation & Explainability
- **FR-3.1**: Train and persist an XGBoost edge classifier with stratified cross-validation and hyperparameter tuning.
- **FR-3.2**: Support optional deep graph architectures (GraphSAGE with edge feature fusion, GAT, and continuous-time TGN) when PyTorch dependencies are present.
- **FR-3.3**: Evaluate all models across Precision, Recall, $F_1$, $F_2$, and AUPRC, enforcing $F_2$ threshold selection to maximize fraud recall.
- **FR-3.4**: Compute TreeSHAP explanations for any generated alert, exposing exact feature contributions to investigators.

### 5.4 Alert Generation & Incident Clustering
- **FR-4.1**: Generate first-class alerts from ML predictions meeting the $F_2$ threshold.
- **FR-4.2**: Corroborate ML alerts with heuristic rule typologies (cycles, layering, smurfing, funnels, dormant activation, profile mismatch) into Confidence Tiers:
  - **Tier 1**: ML and Rule Typology agree (highest priority).
  - **Tier 2**: ML-only detection (recall driver).
  - **Tier 3**: Clean Rule Typology (retained for structured narrative).
- **FR-4.3**: Cluster related alerts into cohesive Incidents using Union-Find on counterparty overlap, excluding high-degree hub accounts to prevent cluster snowballing.
- **FR-4.4**: Apply recurrence escalation (L1 $\to$ L2 $\to$ L3) for entities re-offending across multiple temporal windows.

### 5.5 Graph Analytics & FalkorDB Storage
- **FR-5.1**: Persist accounts and transactions into FalkorDB with indexed properties (`Account.id`, `TXN.tid`, `TXN.amount_usd`, `TXN.ts`).
- **FR-5.2**: Provide temporal-causal tracing that filters for chronological progression ($t_{i+1} > t_i$) and fund preservation ($0.5 \cdot A_i \le A_{i+1} \le 1.1 \cdot A_i$).
- **FR-5.3**: Surface non-financial collusion rings by traversing shared identifiers (`Device`, `IP`, `KYC`).

### 5.6 Generative AI Investigation
- **FR-6.1**: Expose 19 investigation tools over MCP, covering graph traversals, precedent lookups, finding recording, and action proposals.
- **FR-6.2**: Execute an LLM reasoning loop (Gemini / Claude) that cites verified `tid`s from tool outputs.
- **FR-6.3**: Fall back to a deterministic, graph-driven playbook autopilot when no LLM API key is configured.
- **FR-6.4**: Enforce deterministic policy rules (P0–P4): the AI can propose actions but can never close cases or bypass supervisor sign-off.

### 5.7 Case Management & FIU Reporting
- **FR-7.1**: Maintain case lifecycle states (`OPEN`, `IN_PROGRESS`, `PENDING_SUPERVISOR`, `ESCALATED`, `DISPOSED`, `CLOSED`).
- **FR-7.2**: Record every action, state mutation, and supervisor review in a cryptographically chained SHA-256 audit log.
- **FR-7.3**: Generate complete FIU filing packages containing STR XML, ReportLab SAR PDF, subgraph JSON, transaction chain CSV, and the audit log.

---

## 6. Non-Functional Requirements

- **NFR-1 (Latency)**: Transaction inference latency must be $< 1.0\text{ ms}$ per transaction in live scoring mode. Graph traversals must complete in $< 100\text{ ms}$ on standard 100k-node graphs.
- **NFR-2 (Defensibility & Auditability)**: Zero unexplained decisions. Every alert must provide SHAP attributions, every AI finding must cite verified graph edges, and all audit logs must be cryptographically verifiable.
- **NFR-3 (Modularity)**: Clean decoupling between the data science pipeline, backend services, graph database, and frontend interface.
- **NFR-4 (Security & Privacy)**: Strict role-based authorization; no plain-text credentials in logs or source files; safe masking of sensitive account identifiers.
- **NFR-5 (Resource Efficiency)**: The full stack must run locally on developer hardware (8–16 GB RAM, multi-core CPU) without requiring GPU clusters.

---

## 7. End-to-End User Investigation Workflow

```text
1. Transaction Stream / Dataset Ingested
                    │
2. Sub-Millisecond ML Scoring (XGBoost + Ensembles)
                    │
3. Alert Generation & Confidence Tiering (T1 / T2 / T3)
                    │
4. Incident Clustering (Union-Find) & Recurrence Escalation
                    │
5. Investigator opens Alert / Incident Queue
                    │
6. Investigator Reviews SHAP Attributions & Risk Features
                    │
7. Investigator Launches Multi-Hop Graph Trace (FalkorDB)
                    │
8. Investigator Activates AI Copilot (MCP Tool Loop)
                    │
9. Copilot Gathers Evidence & Proposes Action (Policy P0-P4 Gate)
                    │
10. Supervisor Reviews Proposed Action & Decision Trace
                    │
11. Supervisor Approves Action (Appended to SHA-256 Hash Chain)
                    │
12. One-Click FIU Evidence Package Exported (SAR PDF + STR XML)
```

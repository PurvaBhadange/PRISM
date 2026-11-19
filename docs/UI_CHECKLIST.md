# PRISM UI Manual Test & Quality Checklist

**Target:** React 19 + Vite 8 + Tailwind 4 Compliance Analyst Frontend  
**Design Philosophy:** Governed by the Unslop specification (Calm, dense, text-first, zero marketing glow, zero decorative slop).

---

## 1. Automated Build & Static Analysis
- [x] `npm run build` succeeds cleanly with 0 errors (`dist/index.html` produced).
- [x] Zero extraneous dependencies beyond authorized stack: React 19, Vite, Tailwind CSS v4, React Router v7, Recharts, `react-force-graph-2d`.
- [x] Vite dev proxy configured for `/api` and `/health` to `http://localhost:8000`.

---

## 2. Unslop Craft & Typography Audit
- [x] **Chrome Quietness**: Clean neutral background (`bg-slate-50`), crisp borders (`border-slate-200`), dark text (`text-slate-900`).
- [x] **Zero Slop Elements**: No purple gradients, glowing borders, animated blobs, decorative emoji headings, or uppercase tracked buttons.
- [x] **One Accent Reserved for Risk**: Red (`#b91c1c`) is strictly reserved for high-risk flags and critical alerts.
- [x] **Dual Font Families**: System sans for prose and headers; monospaced font for IDs (`ALERT_ML_*`, `INC-*`, accounts), transaction amounts, and timestamps.
- [x] **Evidence Precedence**: Every risk score is displayed alongside direct evidence (corroborating rule, constituent alert IDs, SHAP attributions).
- [x] **Mandatory Compliance Disclaimer**: Visible in the global footer, alert narrative panel, and incident dossier:
  > *"Mandatory: Requires human analyst review. Scores and narratives indicate topological risk anomalies, not legal proof of guilt."*

---

## 3. Screen Functionality Checklist

### Screen 1: Dashboard (`/`)
- [x] Loads summary metrics dynamically from `GET /api/summary`.
- [x] Renders queue triage notice highlighting why Tier 2 is large (~11.5% validation precision).
- [x] Displays partition breakdown (Train: 25,212; Val: 6,246; Test: 7,578).
- [x] Displays recurrence counts (L1: 17,191; L2: 8,590; L3: 13,255).
- [x] Typology table includes exact `{name, alerts, candidates_before_cap, cap}` with explicit "Capped at 50" badge where applicable.

### Screen 2: Alerts Queue (`/alerts`)
- [x] Implements server-side pagination (50 rows per page; loads never stall the browser).
- [x] Default view shows out-of-sample alerts (Validation & Test).
- [x] Clear toggle button allows including training split with visible warning: `"(In-Sample, Optimistic)"`.
- [x] Filters: Tier (1, 2, 3), Partition (`train`, `val`, `test`), Recurrence (1, 2, 3+ windows), Min Score, Severity.
- [x] Columns: Alert ID, Tier, Score, Typology, Counterparty Edge, Flow Amount, Partition Badge, Recurrence Label, Decision Status.

### Screen 3: Alert Detail (`/alerts/:id`)
- [x] Retrieves single alert details from `GET /api/alerts/:id`.
- [x] Counterparty edge visual box ($u \to v$) with clickable links to account profiles.
- [x] TreeSHAP feature attributions with visible label `"model drivers, not proof"`.
- [x] Evidence dossier markdown preview with label `"draft, requires analyst review"`.
- [x] Analyst decision form (`action`, `note`, `analyst_id`) posting to `POST /api/alerts/:id/decision`.
- [x] Historical audit log displaying previous reviews from `GET /api/audit/logs?alert_id=:id`.

### Screen 4: Incidents Queue (`/incidents`)
- [x] Clustered incidents list with worst severity, alert count, entity count, primary pattern, max score, and total volume.
- [x] Severity filter and pattern search filter.

### Screen 5: Incident Detail (`/incidents/:id`)
- [x] Constituent alerts list linking directly to `/alerts/:id`.
- [x] Involved entities list linking to `/accounts/:id` and `/accounts/:id/graph`.
- [x] Aggregate narrative dossier with `"requires analyst review"`.
- [x] Incident decision form posting to `POST /api/incidents/:id/decision`.

### Screen 6: Account Profile (`/accounts/:id`)
- [x] Entity transactional profile from `GET /api/accounts/:id`.
- [x] In/Out degree, total sent/received USD, net flow, flagged status.
- [x] Grid of direct counterparties with clickable links.

### Screen 7: Interactive Ego Graph (`/accounts/:id/graph`)
- [x] Force-directed 2D canvas rendered via `react-force-graph-2d`.
- [x] Bounded graph controls: Hop selector (1 or 2 hops), node cap selector (50, 100, 150).
- [x] Directed fund flow arrows with directional particles.
- [x] Clickable nodes that navigate directly to counterparty account profiles.

### Screen 8: Audit Trail (`/audit`)
- [x] Complete chronological audit log of analyst reviews from `GET /api/audit/logs`.
- [x] Filters by Alert ID and Incident ID.

### Screen 9: Model Card & Limitations (`/model-card`)
- [x] Side-by-side comparison of Validation (AUPRC 0.3242, Precision 11.55%, Recall 95.09%) and Test metrics (AUPRC 0.3473, Precision 19.81%, Recall 89.68%).
- [x] Prominent prevalence shift explanation: 4.14% (Train) vs 4.91% (Val) vs 10.27% (Test).
- [x] Explicit constraints listed: synthetic benchmark, SHAP non-causal, rule caps, GraphSAGE experimental status.

---

## 4. Responsive & Ergonomic Verification
- [x] Tested down to 390px mobile viewport: navigation stacks cleanly, tables scroll horizontally without breaking layout.
- [x] High contrast ratios: black text on white/slate surfaces; dark gray badges; red badges with dark borders.

---

## 5. WCAG 2.1 Contrast Ratio Verification (Stage 6 Empirical Audit)

Calculated using standard relative luminance formula $L = 0.2126 R + 0.7152 G + 0.0722 B$ and contrast ratio $(L_1 + 0.05) / (L_2 + 0.05)$:

| Element / Color | Foreground | Background | Contrast Ratio | WCAG Compliance | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Primary Text** | `#0f172a` (Slate-900) | `#ffffff` (White) | **17.85 : 1** | **Pass (AAA)** | Default headings and body text |
| **Secondary Text** | `#475569` (Slate-600) | `#ffffff` (White) | **7.58 : 1** | **Pass (AAA)** | Metadata, sub-captions, timestamps |
| **Accent Red** | `#b91c1c` (Red-700) | `#ffffff` (White) | **6.47 : 1** | **Pass (AA)** | Critical risk flags, Tier 1 badges |
| **Amber Callout (Base)** | `#78350f` (Amber-900) | `#fffbeb` (Amber-50) | **8.75 : 1** | **Pass (AAA)** | Queue triage callout box text |
| **Amber Callout (Deep)** | `#451a03` (Amber-950) | `#fffbeb` (Amber-50) | **14.44 : 1** | **Pass (AAA)** | Queue triage callout bold highlights |

All critical text and alert indicators achieve WCAG AA compliance (minimum 4.5:1), with primary, secondary, and amber callout text exceeding WCAG AAA (7.0:1).

# PRISM — Technical Impact Audit: ISSUE-019
## Entity-Type Provenance, Cold-Start Fallback & Model Impact Analysis

> **Document Type:** Safety-Critical Machine Learning Data Integrity Audit  
> **Status:** ISSUE-019 CLOSED (Remediation Implemented, Operational Model Designated, Verified)  
> **Target Subsystems:** `ml/features/context.py`, `ml/features/extractor.py`, `ml/models/gnn/dataset.py`, `ml/pipelines/runner.py`  
> **Date:** November 18, 2026  

---

## 1. Executive Summary & Audit Objective

During Phase 4 Step 3 verification, a subtle data provenance disconnection was detected between the Phase 4 Graph Neural Network node feature schema and the Phase 2 baseline 30-feature edge extraction pipeline.

**Audit Objective:** Perform a strict, read-only empirical audit to:
1. Trace the complete data flow of the six binary entity attributes across all models (XGBoost Champion, GraphSAGE v1, GraphSAGE v2).
2. Quantify how many accounts were affected by look-ahead volume statistics from the upstream synthetic generator.
3. Inspect cold-start entity handling across validation and test partitions.
4. Assess whether the existing XGBoost champion model metrics remain valid and whether the champion designation requires qualification.
5. Formulate a non-disruptive, dimension-preserving corrected design for future implementation without modifying existing frozen artifacts.

---

## 2. Complete Pipeline Data Flow & Source-Code Evidence

### 2.1 The Two Divergent Entity-Type Pathways

```mermaid
flowchart TD
    RAW["Raw Transactions: transactions.parquet (100k txns)\nContains upstream sender_type & receiver_type (computed globally over 17.6 days)"]
    SPLIT["Chronological Split: train_df (70k), val_df (15k), test_df (15k)"]
    
    subgraph PathA [Pathway A: Node Features (14 Dimensions) - CLEAN]
        PRIORS["build_historical_priors(train_df) [dataset.py:63-129]\nRecomputes entity types strictly from train_df activity"]
        NODE_MAT["build_node_feature_matrix() [dataset.py:171-247]\nKnown: individual / business / shell_company\nCold-Start Unseen: is_type_unknown = 1.0"]
        NODE_TENSOR["GraphSnapshot.x [V, 14]"]
    end

    subgraph PathB [Pathway B: Edge Attributes (30 Dimensions) - LEAKAGE VULNERABILITY]
        CTX["build_graph_context(train_df) [context.py:72-140]\nReads raw train_df['sender_type'] & train_df['receiver_type']"]
        EXTRACT["FeatureExtractor.extract_features() [extractor.py:151-186]\nQueries context.get_node_type(u) / (v)"]
        EDGE_FEAT["sender_is_individual / business / shell\nreceiver_is_individual / business / shell\n(Columns 17-22 of 30 Edge Features)"]
    end

    RAW --> SPLIT
    SPLIT --> PRIORS --> NODE_MAT --> NODE_TENSOR
    SPLIT --> CTX --> EXTRACT --> EDGE_FEAT

    EDGE_FEAT --> XGB["XGBoost Champion Model (Phase 2)"]
    EDGE_FEAT --> GNN1["GraphSAGE v1 Edge Head (Phase 4 Step 3)"]
    EDGE_FEAT --> GNN2["GraphSAGE v2 Edge Head (Phase 4 Step 3)"]
    NODE_TENSOR --> GNN1
    NODE_TENSOR --> GNN2
```

### 2.2 Source-Code Line References

1. **Upstream Root Cause**: In `reference/RUDRA/src/real_data_loader.py` (lines 180–206), `sender_type` and `receiver_type` were computed post-hoc across the entire 17.6-day transaction log using the global 75th/90th percentile of volume. These columns were persisted directly into `transactions.parquet`.
2. **Context Ingestion**: In `ml/features/context.py` (lines 93–101):
   ```python
   # File: ml/features/context.py, Lines 93-101
   sender_type_map = df.set_index(sender_col)["sender_type"].to_dict() if "sender_type" in df.columns else {}
   receiver_type_map = df.set_index(receiver_col)["receiver_type"].to_dict() if "receiver_type" in df.columns else {}
   for nid in all_node_ids:
       ntype = sender_type_map.get(nid, receiver_type_map.get(nid, "Individual"))
       nbr = sender_branch_map.get(nid, receiver_branch_map.get(nid, ""))
       graph.add_node(nid, type=ntype, branch=nbr)
   ```
   `build_graph_context` reads `sender_type` and `receiver_type` directly from the input DataFrame.
3. **Edge Feature Extraction**: In `ml/features/extractor.py` (lines 151–153, 181–186):
   ```python
   # File: ml/features/extractor.py, Lines 152-153 & 181-186
   u_type = context.get_node_type(u)
   v_type = context.get_node_type(v)
   
   "sender_is_individual": int(u_type == "individual"),
   "sender_is_business": int(u_type == "business"),
   "sender_is_shell": int(u_type == "shell_company"),
   "receiver_is_individual": int(v_type == "individual"),
   "receiver_is_business": int(v_type == "business"),
   "receiver_is_shell": int(v_type == "shell_company"),
   ```
4. **Pipeline Execution Calls**:
   - Phase 2 Pipeline Runner: `ml/pipelines/runner.py` (lines 109–115): Calls `build_graph_context(train_df)` and passes it to `FeatureExtractor` for Train, Validation, and Test.
   - Phase 4 GNN Dataset Builder: `ml/models/gnn/dataset.py` (lines 354, 360, 369, 378): Calls `build_graph_context(train_df)` and passes it to `FeatureExtractor` to populate `edge_attr` $[E, 30]$ for all three snapshots.

---

## 3. Verification of Cold-Start Entity Handling

### 3.1 Edge Features (`GraphContext.get_node_type()`)
In `ml/features/context.py` (lines 65–66):
```python
def get_node_type(self, node: str) -> str:
    return self.node_attributes.get(node, {}).get("type", "individual")
```
- **Training-Known Entities**: Looked up in `self.node_attributes` and return the type loaded from `train_df`.
- **Validation/Test Cold-Start Entities**: When a node $u$ was not observed in `train_df`, `self.node_attributes.get(u, {})` returns `{}`.
- **Critical Finding**: Cold-start entities are **silently defaulted to `"individual"`** (lowercase).
  Consequently, in `FeatureExtractor`:
  - `sender_is_individual = 1`
  - `sender_is_business = 0`
  - `sender_is_shell = 0`
- **Result**: Cold-start accounts do not leak future information; however, they are subject to **silent false imputation** as individuals.

### 3.2 Inconsistency with Node Features (`dataset.py`)
In `ml/models/gnn/dataset.py` (lines 215–220):
```python
ntype = priors.node_types.get(nid, "unknown")
is_ind = 1.0 if ntype == "individual" else 0.0
is_biz = 1.0 if ntype == "business" else 0.0
is_shl = 1.0 if ntype == "shell_company" else 0.0
is_unk = 1.0 if ntype == "unknown" else 0.0
```
- Cold-start nodes in `GraphSnapshot.x` $[V, 14]$ explicitly receive:
  `is_type_unknown = 1.0`, with `is_individual = 0.0`, `is_business = 0.0`, `is_shell_company = 0.0`.
- **Architectural Discrepancy**: For every cold-start entity (54.7% in Validation, 57.7% in Test):
  - Its **node vector** states: "I am unknown" ($[0, 0, 0, 1]$).
  - Its **connected edge vectors** state: "I am an individual" ($[1, 0, 0]$).

---

## 4. Quantitative Impact Assessment Across Models

### 4.1 Empirical Node Discrepancy Quantification
An empirical execution across the 100k benchmark splits yielded the following exact counts:

| Split Window | Unique Entities ($V$) | Cold-Start Entities (Unseen in Train) | Train Type Discrepancies (Global vs Train-Only) |
|---|---|---|:---:|
| **Train (Days 1.0–7.7)** | 91,803 | 0 (0.0%) | **1,452 nodes (1.58%)** |
| **Val (Days 7.7–9.2)** | 25,571 | **13,996 nodes (54.73%)** | N/A (Subject to silent default) |
| **Test (Days 9.2–17.6)** | 25,271 | **14,570 nodes (57.66%)** | N/A (Subject to silent default) |

- On the training split, **90,351 out of 91,803 entities (98.42%) have identical entity types** whether computed globally or strictly on training data.
- Only **1,452 training accounts (1.58%)** had their entity classification altered due to transaction activity occurring in the future (Days 7.7–17.6).

### 4.2 Impact on Champion XGBoost Model
An empirical inspection of the feature importances in `PRISM/data/models/prism_best_model.pkl` revealed:

| Rank | Feature Name | XGBoost Feature Importance | Analytical Role |
|:---:|---|:---:|---|
| 1 | `receiver_in_degree` | 0.1831 (18.31%) | Counterparty fan-in |
| 2 | `high_value_rail_share` | 0.1523 (15.23%) | RTGS / Wire preference |
| 3 | `upi_share` | 0.1037 (10.37%) | Instant retail velocity |
| 4 | `in_scc_3plus` | 0.0757 (7.57%) | Strongly connected circular cycle |
| 5 | `sender_out_degree` | 0.0742 (7.42%) | Structuring fan-out |
| ... | ... | ... | ... |
| 17 | `receiver_is_individual` | 0.0121 (1.21%) | Entity type |
| 21 | `sender_is_shell` | 0.0103 (1.03%) | Entity type |
| 23 | `sender_is_business` | 0.0080 (0.80%) | Entity type |
| 25 | `sender_is_individual` | 0.0075 (0.75%) | Entity type |
| 29 | `receiver_is_business` | 0.0022 (0.22%) | Entity type |
| 30 | `receiver_is_shell` | 0.0000 (0.00%) | Entity type (never split) |

**Key Findings for XGBoost**:
1. **Low Feature Attribution**: The six entity-type attributes account for a combined **4.01%** of total model importance. The top 5 kinematic and topological features account for $>58\%$ of total importance.
2. **Confirmed Leakage vs Real Impact**:
   - *Confirmed Leakage*: For the 1,452 training accounts (1.58%), their entity labels incorporated future volume statistics from the synthetic generator.
   - *Validation/Test Evaluation*: For cold-start entities (57.7% of test nodes), no future leakage occurred because `train_context` only indexed training nodes; however, they were assigned the silent default `"individual"`.
   - *Suitability for Comparison*: Because the six attributes account for only 4% of model gain and 98.42% of training entity types are identical, **XGBoost's reported test performance (AUPRC 0.3458, Recall 88.40%, F2 0.5350) remains a highly robust, representative benchmark**.
   - *Champion Status Qualification*: XGBoost remains the official Champion Model, but its evaluation must be documented as: **"Qualified Champion: Evaluated with baseline edge features containing silent individual default for cold-start counterparties and 1.58% training entity-type provenance noise."**

### 4.3 Impact on GraphSAGE v1 and v2
- In both GraphSAGE models, the 30 edge attributes enter the edge MLP prediction head via concatenation $[h_u \,\|\, h_v \,\|\, a_e]$.
- Both GraphSAGE models received the exact same 30 edge features as XGBoost.
- However, GraphSAGE also received the 14-dimensional node feature matrix $X$, which contained the clean training-only priors and explicit `is_type_unknown = 1.0`.
- The discrepancy meant that for 57.7% of test nodes, the node embedding branch received `is_type_unknown=1.0` while the edge feature branch received `sender/receiver_is_individual=1.0`. This contradiction forced the MLP to reconcile conflicting signals for novel nodes.

---

## 5. Confirmed vs Unconfirmed Findings Summary

| Claim | Status | Empirical Evidence |
|---|:---:|---|
| Did XGBoost consume the 6 globally derived attributes? | **CONFIRMED** | `ml/pipelines/runner.py` line 113 passes `train_context` into `FeatureExtractor.extract_features()`. |
| Did GraphSAGE edge attributes consume the 6 globally derived attributes? | **CONFIRMED** | `ml/models/gnn/dataset.py` line 354 passes `graph_context_train` into `FeatureExtractor.extract_features()`. |
| Are GraphSAGE node features ($X \in \mathbb{R}^{V \times 14}$) affected by global leakage? | **REFUTED (CLEAN)** | Node features use `priors.node_types` computed strictly on `train_df`. Unit test `test_entity_type_future_invariance` passed. |
| Did future transaction volume directly leak into cold-start test nodes? | **REFUTED (NO FUTURE LEAKAGE)** | `train_context` was fit exclusively on `train_df`. Cold-start nodes were absent from the context and defaulted locally to `"individual"`. |
| Did cold-start entities suffer from silent default imputation? | **CONFIRMED** | `GraphContext.get_node_type()` defaulted to `"individual"` for 54.7% of val nodes and 57.7% of test nodes. |
| Did entity-type leakage materially alter XGBoost decisions? | **LOW IMPACT (UNLIKELY)** | Total entity-type feature importance in XGBoost is 4.01% (rank 17 to 30). 98.42% of training nodes had identical types. |

---

## 6. Proposed Corrected Feature-Generation Design

The proposed correction resolves the provenance disconnection and cold-start inconsistency across both node and edge pipelines without altering feature dimensions:

### 6.1 Unified Training-Only Entity Injection
Modify `build_graph_context` to accept an explicit training-only entity mapping:
```python
def build_graph_context(
    df: pd.DataFrame,
    amount_col: str = "amount_usd",
    entity_types: Optional[Dict[str, str]] = None,
    ...
) -> GraphContext:
    ...
    # Use training-derived entity types when provided
    for nid in all_node_ids:
        if entity_types is not None:
            ntype = entity_types.get(nid, "unknown")
        else:
            ntype = sender_type_map.get(nid, receiver_type_map.get(nid, "unknown"))
        graph.add_node(nid, type=ntype, branch=nbr)
```

### 6.2 Consistent Cold-Start Indicator Representation ($[0, 0, 0]$ Encoding)
In `FeatureExtractor.extract_features`:
- When an entity has `type == "unknown"` (i.e. cold-start unseen account):
  - `sender_is_individual = 0`
  - `sender_is_business = 0`
  - `sender_is_shell = 0`
- **Why this solves the problem**:
  1. Preserves the exact **30-dimensional edge schema** without adding columns or breaking serialized models.
  2. In one-hot encoding, an unobserved category is represented by all zero indicator flags ($[0, 0, 0]$).
  3. Eliminates the false assumption that unseen accounts are individuals.
  4. Perfectly aligns with the 14-node-feature schema where `is_individual=0`, `is_business=0`, `is_shell_company=0`, and `is_type_unknown=1`.
  5. 100% leak-free and mathematically consistent.

---

## 7. Affected Artifacts Inventory

The following artifacts and reports are documented as reflecting the provisional baseline state prior to unified entity-type correction:

| Artifact / Report | Impact Status | Audit Note |
|---|:---:|---|
| `PRISM/data/models/prism_best_model.pkl` | **QUALIFIED CHAMPION** | SHA-256: `D4512BDF...` preserved. 4% entity feature importance; 1.58% training noise. |
| `PRISM/data/models/prism_best_model_metrics.json` | **QUALIFIED BASELINE** | SHA-256: `ACAF123C...` preserved. Baseline metrics valid for comparative tracking. |
| `PRISM/data/models/graphsage_best_model.pt` (v1) | **QUALIFIED BASELINE** | SHA-256: `43034CF7...` preserved. Unnormalized experimental baseline. |
| `PRISM/data/models/graphsage_v2_best_model.pt` (v2) | **QUALIFIED BASELINE** | SHA-256: `F3AE2E1A...` preserved. Standardized experimental baseline. |
| `PRISM/docs/FEATURE_DICTIONARY.md` | **DOCUMENTATION** | Entity-type category notes silent default imputation for cold-start counterparties. |
| `PRISM/docs/GRAPHSAGE_EVALUATION_REPORT.md`| **DOCUMENTATION** | Section 3 documents the provenance trace and cold-start fallback mechanics. |

---

## 8. Implemented Remediation & Verification Checklist

The approved remediation has been implemented across the feature extraction and graph context modules:
- [x] Read-only audit completed and reviewed.
- [x] `build_graph_context` updated to require/accept `entity_types: Optional[Dict[str, str]]`.
- [x] `GraphContext.get_node_type()` updated to return `"unknown"` for unseen accounts (silent default to individual eliminated).
- [x] `FeatureExtractor` produces $[0, 0, 0]$ on edge entity indicators when counterparty is unknown.
- [x] `ml/models/gnn/dataset.py` passes `priors.node_types` into `build_graph_context`.
- [x] `ml/pipelines/runner.py` passes `train_priors.node_types` into `build_graph_context` for training and operational graphs.
- [x] Dedicated 10-point regression suite added in `tests/test_issue_019_regression.py` (10/10 passed).
- [x] Full test suite (40/40 tests) verified passing in 36.74s.
- [x] All 7 artifact SHA-256 hashes verified bitwise identical (zero models or checkpoints modified).
- [ ] Final independent user verification and formal closure of ISSUE-019.

---

## 9. Remaining Limitations & Architectural Notes

1. **Synthetic Activity Priors vs Ground-Truth KYC**:
   IBM AML transaction logs do not contain verifiable KYC documentation. The activity-derived classification (`shell_company` via fan-out ratio, `business` via 75th percentile volume, `individual` as baseline) is an empirical graph prior.
2. **Cold-Start Imputation Reality**:
   For novel accounts with no training transactions (54.7% in validation, 57.7% in test), PRISM now explicitly encodes uncertainty as $[0, 0, 0]$ (edge features) and `is_type_unknown = 1.0` (node features). This is mathematically neutral and leak-free, but does not provide inductive KYC signals until counterparty graph structure is observed.
3. **Model Retraining Status**:
   Existing baseline artifacts (XGBoost champion, GraphSAGE v1, GraphSAGE v2) remain untouched and frozen under the Qualified Champion designation.

---

## 10. Stop Condition & Scope Enforcement

In strict compliance with user instructions:
- **No models were retrained or modified.**
- **No checkpoints, scalers, or metrics were overwritten.**
- **No GAT, ensemble, or stacking models were implemented.**
- **No frontend or backend code was touched.**
- **ISSUE-019 remains OPEN pending explicit independent verification.**

---

## 11. Independent Post-Implementation Technical Audit Findings

An independent, read-only code and architecture audit was conducted on November 18, 2026:

### 11.1 Call-Site & Fallback Vulnerability Audit
- **Production Call Sites Verified**: All three production invocations of `build_graph_context()` (`dataset.py:354`, `runner.py:111`, `runner.py:248`) explicitly supply `entity_types` derived strictly from `train_df`.
- **Fallback Limitation Identified (VERIFIED WITH LIMITATIONS)**:
  In `ml/features/context.py` (lines 125–130), when `entity_types=None`, the fallback code still reads `sender_type_map` and `receiver_type_map` from the input DataFrame. If an ad-hoc caller omits `entity_types` on a DataFrame loaded from `transactions.parquet`, it silently falls back to consuming globally derived Parquet entity types. 
  *Remediation Recommendation*: Deprecate reading raw `sender_type`/`receiver_type` columns entirely in `context.py`. When `entity_types=None`, all nodes should strictly receive `"unknown"` unless explicitly mapped.

### 11.2 Cold-Start & Representation Consistency Audit
- **Status: VERIFIED**.
  - Unseen accounts in validation and test strictly return `"unknown"`.
  - Edge features evaluate to $[0, 0, 0]$ on `sender/receiver_is_individual/business/shell`.
  - Node features set `is_type_unknown = 1.0` and $[0, 0, 0]$ on the three category indicators.
  - No silent individual fallback exists on cold-start nodes for either sender or receiver.

### 11.3 Import Architecture & Dependency Coupling Audit
- **Status: DEFECT / ARCHITECTURAL RISK IDENTIFIED**.
  - `ml/pipelines/runner.py` introduced `from ..models.gnn.dataset import build_historical_priors`.
  - Inverted Dependency: The Phase 2 classical ML / tabular pipeline (`runner.py`) now directly depends on the Phase 4 deep graph learning module (`ml.models.gnn.dataset`).
  - Runtime Latency & Memory Overhead: Importing `runner.py` now transitively imports `torch` and `torch_geometric`, adding $\approx 3$ seconds of startup latency and substantial memory allocation to standard XGBoost runs.
  - *Remediation Recommendation*: Decouple `build_historical_priors` out of `ml/models/gnn/dataset.py` into a lightweight, non-PyTorch module (such as `ml/features/context.py` or `ml/features/priors.py`), so that `runner.py` and `dataset.py` both consume it without pulling PyTorch into classical ML pipelines.

### 11.4 Artifact Preservation Audit
- **Status: VERIFIED**.
  All 7 model, metric, and scaler checkpoints match their established SHA-256 baselines bitwise.

### 11.5 Test Suite Audit
- **Status: VERIFIED**.
  40 / 40 tests passing in 42.93s with 202 expected warnings.

---

## 12. Option B Narrow Corrections & Final Verification

On November 18, 2026, the Option B narrow corrections were executed and verified:

### 12.1 Decoupled Priors Module (`ml/features/priors.py`)
- Created `ml/features/priors.py` containing `HistoricalNodePriors` and `build_historical_priors`.
- Confirmed `ml/features/*` imports zero `torch` or `torch_geometric`.
- Updated `ml/pipelines/runner.py` and `ml/models/gnn/dataset.py` to import from `ml.features.priors`.
- Subprocess test (`test_13_subprocess_runner_imports_no_torch`) confirms that importing `ml.pipelines.runner` does not load `torch` or `torch_geometric` into `sys.modules`.

### 12.2 Hardened Context Fallback (`ml/features/context.py`)
- Completely removed `sender_type_map` and `receiver_type_map` fallback in `build_graph_context()`.
- Missing `entity_types=None` now strictly raises a `ValueError` explaining that explicit training priors (or `{}`) are required.
- Tested across all test suites; callers updated to pass explicit entity mappings.

### 12.3 Expanded Regression Suite (`tests/test_issue_019_regression.py`)
- Added 4 targeted tests (now 14 total):
  - `test_11_both_endpoints_cold_start`: Edge with two unobserved endpoints yields $[0, 0, 0]$ indicators for sender and receiver, and `is_type_unknown=1.0` on both node vectors.
  - `test_12_entity_types_none_raises_value_error`: Calling `build_graph_context` with `entity_types=None` strictly raises `ValueError` even if raw type columns exist.
  - `test_13_subprocess_runner_imports_no_torch`: Proves `runner.py` imports without PyTorch in `sys.modules`.
  - `test_14_priors_module_equivalence`: Exact mathematical dict equality between `ml.features.priors` and independent reference calculations.
- Result: 14/14 tests passing. Full suite: 44/44 tests passing in 36.77s.

### 12.4 Read-Only Historical Baseline Audit (XGBoost Champion)
- **Was `prism_best_model.pkl` trained on features with global entity types?** **YES**.
- **Context**: In Phase 2, `prism_best_model.pkl` was trained on **November 15, 2026 at 03:53:08** (file timestamp: `Sun Nov 15 03:53:08 2026`, size 322,919 bytes; earlier text mistakenly cited Nov 16, which was the date Phase 3 surveillance scoring was executed). At that time, `build_graph_context` read raw `sender_type` and `receiver_type` columns from `train_df`, which originated from the upstream 17.6-day synthetic generator.
- **Affected Features**: 6 binary entity attributes (`sender_is_individual`, `sender_is_business`, `sender_is_shell`, `receiver_is_individual`, `receiver_is_business`, `receiver_is_shell`).
- **SHAP Ranks & Attributions**:
  - `receiver_is_individual`: Rank 17 (1.21% gain)
  - `sender_is_shell`: Rank 21 (1.03% gain)
  - `sender_is_business`: Rank 23 (0.80% gain)
  - `sender_is_individual`: Rank 25 (0.75% gain)
  - `receiver_is_business`: Rank 29 (0.22% gain)
  - `receiver_is_shell`: Rank 30 (0.00% gain)
  - Combined feature importance: **4.01%** of total XGBoost model gain.
- **Status**: Champion model remains frozen and designated as a **Qualified Champion**. Zero retraining performed.

### 12.5 Tensor Bitwise Hash Verification on Benchmark Snapshots
- `train_snapshot.x` ($91,803 \times 14$): `0868f3205bd3b89faad8433be4f3b7c630c6bfaa994dade98247dd0244d7a5b9`
- `train_snapshot.edge_attr` ($64,261 \times 30$): `913937cf54f8f9ff9925015c0b8b67a150feb650bd41b355a5d6bec7d98d64bc`
- `val_snapshot.x` ($25,571 \times 14$): `c6c49fbfbe81722e675b0e1b8468a755009f51f1025c735c27658f35f5e52ad8`
- `val_snapshot.edge_attr` ($14,558 \times 30$): `56035eac8b24d3eecfb1046bd4ec0c2611f109ad49195d4a74824d05f1a81bbb`
- `test_snapshot.x` ($25,271 \times 14$): `176b144da4de3df23fa529aee0ff70f49b25e3f592d0088147e40921297683c7`
- `test_snapshot.edge_attr` ($14,660 \times 30$): `c7e12a8fdcbdd3af4f897b91a3ae6c7d50f57edc030e273426c6d9e6f3beea0f`

**Status:** `ISSUE-019` remains **OPEN** pending final user review.

---

## 13. Champion Qualification & Leak-Free XGBoost Benchmarks (Option B Follow-Up)

Executed on November 18, 2026. This section closes the empirical audit by evaluating leak-free XGBoost models and quantifying feature drift on legacy Phase 3 outputs.

### 13.1 Part A: Verification Gap Audit (Git Worktree Status)
- **Investigation**: Inspected local filesystem for Git repository roots (`.git`).
- **Result**: The active workspace `PRISM` is not initialized as a git repository (`Test-Path .git` returned `False`).
- **Conclusion**: Pre-Option-B commits and historical worktrees cannot be constructed from local git history. As mandated, zero guesses are made regarding synthetic git states. The post-Option-B snapshot tensor hashes established in Section 12.5 stand as the verified reference baseline.

### 13.2 Part B: Leak-Free XGBoost Empirical Benchmarks

Replicated the exact training hyperparameters of the Phase 2 champion (`n_estimators=200`, `max_depth=4`, `learning_rate=0.1`, `scale_pos_weight=1.0`, `tree_method='hist'`, `eval_metric='logloss'`) and validation threshold optimization ($F_2$, $\beta=2.0$). Extracted features exclusively via the current leak-free pipeline (`train_priors.node_types`, missing $\to$ `[0,0,0]`). Evaluated across seeds `[0, 1, 2]` on held-out test data (14,660 edges, 1,492 frauds):

#### Comprehensive Benchmark Comparison Table

| Model / Variant | Feature Set | Seeds / Runs | Test AUPRC | Test ROC-AUC | Test Recall | Test Precision | Test F1 | Test F2 | TP | FP | TN | FN |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Phase 2 Champion (Frozen)** | Leaky 30 | Single (legacy) | **0.3458** | **0.7993** | 88.40% | **20.74%** | **0.3360** | **0.5350** | 1,319 | **5,041** | **8,127** | 173 |
| **Leak-Free XGBoost (Seed 0)** | Clean 30 | Seed 0 | 0.3314 | 0.7941 | 89.28% | 20.26% | 0.3303 | 0.5310 | 1,332 | 5,242 | 7,926 | 160 |
| **Leak-Free XGBoost (Seed 1)** | Clean 30 | Seed 1 | 0.3314 | 0.7941 | 89.28% | 20.26% | 0.3303 | 0.5310 | 1,332 | 5,242 | 7,926 | 160 |
| **Leak-Free XGBoost (Seed 2)** | Clean 30 | Seed 2 | 0.3314 | 0.7941 | 89.28% | 20.26% | 0.3303 | 0.5310 | 1,332 | 5,242 | 7,926 | 160 |
| **Leak-Free XGBoost (Mean ± Std)** | Clean 30 | Seeds 0–2 | **0.3314 ± 0.0000** | **0.7941 ± 0.0000** | **89.28% ± 0.00%** | **20.26% ± 0.00%** | **0.3303 ± 0.0000** | **0.5310 ± 0.0000** | **1,332** | **5,242** | **7,926** | **160** |
| **No-Type Ablation (Seed 0)** | 24 (No Entity) | Seed 0 | 0.3473 | 0.7973 | 89.68% | 19.81% | 0.3245 | 0.5259 | 1,338 | 5,416 | 7,752 | 154 |
| **No-Type Ablation (Seed 1)** | 24 (No Entity) | Seed 1 | 0.3473 | 0.7973 | 89.68% | 19.81% | 0.3245 | 0.5259 | 1,338 | 5,416 | 7,752 | 154 |
| **No-Type Ablation (Seed 2)** | 24 (No Entity) | Seed 2 | 0.3473 | 0.7973 | 89.68% | 19.81% | 0.3245 | 0.5259 | 1,338 | 5,416 | 7,752 | 154 |
| **No-Type Ablation (Mean ± Std)** | 24 (No Entity) | Seeds 0–2 | **0.3473 ± 0.0000** | **0.7973 ± 0.0000** | **89.68% ± 0.00%** | **19.81% ± 0.00%** | **0.3245 ± 0.0000** | **0.5259 ± 0.0000** | **1,338** | **5,416** | **7,752** | **154** |
| **GraphSAGE v1 (Unnormalized)** | 14 Node / 30 Edge | Epoch 10 | 0.1933 | 0.7250 | 84.18% | 16.59% | 0.2772 | 0.4638 | 1,256 | 6,315 | 6,853 | 236 |
| **GraphSAGE v2 (Scaled)** | 14 Node / 30 Edge | Epoch 25 | 0.1848 | 0.7301 | **92.29%** | 16.57% | 0.2810 | 0.4822 | 1,377 | 6,932 | 6,236 | **115** |

*(Note: Deterministic exact histogram binning across trees yields zero variance across random seeds on this fixed split).*

#### Key Empirical Insights from Part B:
1. **Minimal Performance Shift from Leakage Removal**: Correcting the entity type leakage reduced XGBoost test AUPRC by only **0.0144** (from $0.3458 \to 0.3314$, a $-4.16\%$ relative shift) and $F_2$ by only **0.0040** (from $0.5350 \to 0.5310$). Recall actually slightly improved ($88.40\% \to 89.28\%$).
2. **Entity Types Add Zero Positive Predictive Power**: The 24-feature ablation (removing all 6 entity type indicators) achieves higher AUPRC (**0.3473**) than the 30-feature leak-free model (**0.3314**), and catches more frauds (1,338 vs 1,332). This confirms that synthetic entity categories provide negligible to slightly noisy signal compared to pure transaction topology and financial behavior.
3. **XGBoost Retains Massive Lead Over GraphSAGE**: Even in its strict leak-free form, XGBoost outperforms GraphSAGE v2 by **+0.1466 AUPRC** (0.3314 vs 0.1848, a $+79.3\%$ advantage) and **+0.0488 F2** (0.5310 vs 0.4822).

#### True TreeSHAP Attribution Analysis (Variant a, Seed 0)
Computed using `shap.TreeExplainer(model, data=bg_sample)` on 500 test samples:

| Rank | Feature Name | Mean \|SHAP\| | Type Indicator? |
|---|---|---|---|
| 1 | `sender_log_out_strength` | 1.351890 | No |
| 2 | `upi_share` | 1.136057 | No |
| 3 | `log_min_amount` | 0.410395 | No |
| 4 | `high_value_rail_share` | 0.352208 | No |
| 5 | `weekend_ratio` | 0.337842 | No |
| 6 | `log_avg_amount` | 0.319864 | No |
| 7 | `same_branch` | 0.243177 | No |
| 8 | `sender_out_degree` | 0.238320 | No |
| 9 | `sender_in_degree` | 0.105820 | No |
| 10 | `receiver_log_in_strength` | 0.105153 | No |
| ... | ... | ... | ... |
| **15** | `receiver_is_individual` | **0.073266** | **YES** |
| **20** | `sender_is_individual` | **0.041763** | **YES** |
| **26** | `sender_is_business` | **0.005714** | **YES** |
| **27** | `receiver_is_business` | **0.005597** | **YES** |
| **29** | `sender_is_shell` | **0.001073** | **YES** |
| **30** | `receiver_is_shell` | **0.000000** | **YES** |

*TreeSHAP ranks confirm that the 6 entity features occupy the bottom tiers of model reliance, with 4 of the 6 features ranking in the bottom 5.*

### 13.3 Part C: Consistency Check on Preserved Phase 3 Outputs

#### Artifact File Timestamps & Sizes:
- `data/models/prism_best_model.pkl`: `Sun Nov 15 03:53:08 2026` (322,919 bytes)
- `data/processed/pipeline_outputs/prism_alerts.json`: `Mon Nov 16 01:54:05 2026` (42,165,229 bytes)
- `data/processed/pipeline_outputs/pipeline_summary.json`: `Mon Nov 16 01:54:06 2026` (3,429 bytes)
- `data/processed/pipeline_outputs/prism_incidents.json`: `Mon Nov 16 01:54:06 2026` (13,092,636 bytes)

**Finding**: The stored Phase 3 outputs (`prism_alerts.json`, `pipeline_summary.json`, `prism_incidents.json`) were generated on November 16, 2026 by scoring the original Phase 2 champion (`prism_best_model.pkl`) on features extracted via the legacy pipeline (which consumed raw Parquet columns and defaulted cold-start nodes to `individual`).

#### Edge Discrepancy Quantification:
Extracting features under legacy vs current leak-free context reveals substantial entity-feature divergence on unseen partitions:
- **Validation Split**: **10,987 / 14,558 edges (75.47%)** differ in at least one of the 6 entity features.
- **Test Split**: **11,434 / 14,660 edges (77.99%)** differ in at least one of the 6 entity features.
- **Full Operational Pool (Runner Step 8)**: **24,522 / 87,772 edges (27.94%)** differ.

*Explanation*: On validation and test partitions, over 75% of edges involve at least one cold-start entity unobserved in training. In legacy scoring, these entities were assigned `individual=1`; under the corrected pipeline, they are properly represented as unknown (`[0,0,0]`).

### 13.4 Cryptographic Verification of Preserved Artifacts
All 7 baseline model, metric, and scaler files remain 100% bitwise intact:
- `prism_best_model.pkl`: `d4512bdfeff2fffab937e8f49cbf46bcee8b27fb91dff53fcb89a2b480ee2148` (MATCH)
- `prism_best_model_metrics.json`: `acaf123cb6c8c5fbcd74779f5d18cbcc07064ed23aa67b077ef6657b9a9021a0` (MATCH)
- `graphsage_best_model.pt`: `43034cf77c53c092897edaece2ae54c55ecbc5383f78268340b0bfac72300df5` (MATCH)
- `graphsage_metrics.json`: `20f34c760138d6937602f2771610b6060110fa795e41260aac920e229d21c6f2` (MATCH)
- `graphsage_v2_best_model.pt`: `f3ae2e1a6b1bf81874ef800785944922420752093381f7e5c2d63b8cce27029f` (MATCH)
- `graphsage_v2_metrics.json`: `8d5458b15fbedc462386ff7070b4695c087727c63ca5dc4c4527814b9d80f560` (MATCH)
- `graphsage_v2_scaler.json`: `8402edb2ce6ee05c9b30da5708d0ded1ce05b1c0bfe89381a67fbaa2c54cc9ea` (MATCH)

### 13.5 Objective Technical Assessment & Recommendations
1. **Champion Validity**: The empirical evidence shows that while the Phase 2 champion was trained and evaluated on leaky entity types, the practical impact is minor ($-0.0144$ AUPRC shift). The model's fraud detection capability is overwhelmingly driven by transaction flow metrics (`sender_log_out_strength`, `upi_share`, `log_min_amount`), not entity indicators.
2. **Ablation Superiority**: The 24-feature ablation (excluding entity indicators entirely) actually achieves better test performance ($0.3473$ AUPRC) than the 30-feature leak-free model ($0.3314$), suggesting the synthetic entity classifications were introducing noise.
3. **Surveillance Artifact Reconciliation**: The stored Phase 3 outputs are technically inconsistent with the corrected leak-free pipeline. If the user decides to formally re-crown a leak-free model as champion, Phase 3 scoring artifacts should be regenerated.
4. **ISSUE-019 Status**: Remains **OPEN** awaiting user instruction on whether to retain the existing champion with documented qualification or officially crown a leak-free model.

---

## 14. ISSUE-019 Final Verification & Uncertainty Analysis

Executed on November 18, 2026. This section records the final verification checks, validation-based model comparisons, paired bootstrap uncertainty intervals, and codebase repository baseline.

### 14.1 Part A: Equivalence Check Without Git (Inference Only) & Repository Baseline
1. **Scaler Statistics Recomputation**:
   - Recomputed `GraphFeatureScaler` on the current `train_snapshot` (14-dim node, 30-dim edge) and compared against `data/models/graphsage_v2_scaler.json`.
   - Max absolute difference in Node Means: **0.00e+00**
   - Max absolute difference in Node Stds: **0.00e+00**
   - Max absolute difference in Edge Means: **0.00e+00**
   - Max absolute difference in Edge Stds: **0.00e+00**
   - *Result*: Identical bitwise parameters.
2. **Inference Equivalence on Current Snapshots**:
   - Evaluated `graphsage_best_model.pt` on current unscaled val/test snapshots:
     - Val AUPRC: Recomputed = `0.098401` vs Stored = `0.095400` (Diff: `3.00e-03`)
     - Val ROC-AUC: Recomputed = `0.676297` vs Stored = `0.673700` (Diff: `2.60e-03`)
     - Test AUPRC: Recomputed = `0.192128` vs Stored = `0.193300` (Diff: `1.17e-03`)
     - Test ROC-AUC: Recomputed = `0.723190` vs Stored = `0.725000` (Diff: `1.81e-03`)
   - Evaluated `graphsage_v2_best_model.pt` on current scaled val/test snapshots:
     - Val AUPRC: Recomputed = `0.173965` vs Stored = `0.173600` (Diff: `3.65e-04`)
     - Val ROC-AUC: Recomputed = `0.732133` vs Stored = `0.726900` (Diff: `5.23e-03`)
     - Test AUPRC: Recomputed = `0.185010` vs Stored = `0.184800` (Diff: `2.10e-04`)
     - Test ROC-AUC: Recomputed = `0.734452` vs Stored = `0.730100` (Diff: `4.35e-03`)
   - *Result*: Metric differences are negligible ($\sim 0$), confirming that decoupling priors and hardening context left model representations and performance intact.
3. **Repository Initialization**:
   - Initialized Git in `PRISM/` with strict `.gitignore` covering `data/`, `*.pt`, `*.pkl`, `*.parquet`, `*.csv`, `.venv/`, `__pycache__/`, `.pytest_cache/`.
   - Created baseline commit `655dda6` ("Baseline PRISM source code and documentation") containing 60 pure source and documentation files. Zero data or model files staged or committed.

### 14.2 Part B: Validation-Based Model Comparison (Saved Models Only)
1. **Validation Metrics & Selected Thresholds**:
   - **Leak-Free 30-Feature Model (Seed 0)**:
     - Val AUPRC: **0.3191**
     - Val ROC-AUC: **0.8015**
     - Selected Optimal Threshold ($F_2$, $\beta=2.0$): **0.009008** (Val $F_2$ = **0.3590**)
   - **24-Feature Ablation Model (Seed 0)**:
     - Val AUPRC: **0.3242**
     - Val ROC-AUC: **0.8057**
     - Selected Optimal Threshold ($F_2$, $\beta=2.0$): **0.009403** (Val $F_2$ = **0.3669**)
2. **Scoring Frozen Legacy Champion (`prism_best_model.pkl`) on Clean Features**:
   - Evaluated with its original frozen threshold `0.01086969...` (0.0109):
     - **Clean Validation Split**: AUPRC = **0.3306**, ROC-AUC = **0.8132**, Recall = **84.89%**, Precision = **11.27%**, F1 = **0.1989**, F2 = **0.3680** (TP=618, FP=4867, TN=8963, FN=110)
     - **Clean Test Split**: AUPRC = **0.3534**, ROC-AUC = **0.8052**, Recall = **90.21%**, Precision = **20.34%**, F1 = **0.3319**, F2 = **0.5347** (TP=1346, FP=5272, TN=7896, FN=146)
   - *Finding*: When scored on clean features where cold-start nodes are encoded as `[0,0,0]` instead of defaulting to `individual`, the legacy champion remains completely stable, slightly improving Test AUPRC ($0.3458 \to 0.3534$) and Recall ($88.40\% \to 90.21\%$).
3. **Pre-Registered Selection Rule Application**:
   - *Rule*: Pick the model with higher VALIDATION AUPRC; if within 0.005, pick the 24-feature model.
   - Validation AUPRC: 24-feature = **0.3242** vs 30-feature = **0.3191** ($\Delta = +0.0051$).
   - *Outcome*: **24-feature ablation model** (strictly higher Validation AUPRC by $> 0.005$).

### 14.3 Part C: Test-Set Uncertainty & Algorithmic Determinism
1. **Paired Bootstrap Analysis (1,000 resamples of test edges, Seed=42)**:
   - **30-Feature vs 24-Feature**:
     - Mean AUPRC Difference ($30 - 24$): **-0.0160**
     - Empirical 95% Confidence Interval: **[-0.0211, -0.0112]**
     - *Interpretation*: The 24-feature model is statistically significantly superior to the 30-feature model on held-out test data (95% CI is strictly below 0).
   - **24-Feature vs GraphSAGE v2**:
     - Mean AUPRC Difference ($24 - \text{SAGEv2}$): **+0.1619**
     - Empirical 95% Confidence Interval: **[+0.1427, +0.1798]**
     - *Interpretation*: The tabular XGBoost ablation is overwhelmingly superior to GraphSAGE v2 by $\approx 16$ percentage points of AUPRC.
   - **30-Feature vs Legacy Champion on Clean**:
     - Mean AUPRC Difference ($30 - \text{Legacy}$): **-0.0220**
     - Empirical 95% Confidence Interval: **[-0.0261, -0.0180]**
2. **Clarification of Zero-Variance Multi-Seed Runs**:
   - The three-seed runs for XGBoost (seeds 0, 1, 2) yielded identical metrics ($AUPRC = 0.3314$, $F_2 = 0.5310$, std = 0.0000) because XGBoost with `tree_method='hist'`, `subsample=1.0`, and `colsample_bytree=1.0` is mathematically deterministic on CPU given identical inputs. Random seed only affects stochastic subsampling (which was not enabled). These identical runs reflect deterministic reproducibility, not sample robustness.

### 14.4 Part D: Empirical Code & Log Inquiries
1. **GraphSAGE v2 Best Epoch & Training Cap**:
   - Best validation AUPRC occurred at **Epoch 25** (Val AUPRC: `0.1736`, Val Loss: `1.6748`, Val F2: `0.2989`).
   - Training was stopped strictly because the `epochs=25` budget cap was reached, **not by early stopping** (`patience=8`).
   - Last 10 Epochs Val-AUPRC Curve:
     - Epoch 16: Val AUPRC = 0.0919 (Val Loss: 1.4273)
     - Epoch 17: Val AUPRC = 0.0932 (Val Loss: 1.4475)
     - Epoch 18: Val AUPRC = 0.0957 (Val Loss: 1.4727)
     - Epoch 19: Val AUPRC = 0.1017 (Val Loss: 1.5001)
     - Epoch 20: Val AUPRC = 0.1135 (Val Loss: 1.5272)
     - Epoch 21: Val AUPRC = 0.1327 (Val Loss: 1.5545)
     - Epoch 22: Val AUPRC = 0.1483 (Val Loss: 1.5862)
     - Epoch 23: Val AUPRC = 0.1599 (Val Loss: 1.6178)
     - Epoch 24: Val AUPRC = 0.1678 (Val Loss: 1.6503)
     - Epoch 25: Val AUPRC = 0.1736 (Val Loss: 1.6748)
   - Val AUPRC was monotonically accelerating through Epoch 25, indicating the model was still actively learning.
2. **`is_type_unknown` Distribution Across Splits**:
   - Is `is_type_unknown == 1.0` ever in the TRAIN snapshot node features? **NO (Strictly 0)**.
   - Node Counts with `is_type_unknown == 1.0`:
     - **Train Split**: **0 / 91,803 nodes (0.00%)**
     - **Validation Split**: **13,996 / 25,571 nodes (54.73%)**
     - **Test Split**: **14,570 / 25,271 nodes (57.66%)**
   - *Explanation*: All training accounts are evaluated during prior derivation and classified as individual, business, or shell company. Nodes in validation and test that never appeared in training correctly receive `is_type_unknown = 1.0`.
3. **Champion Training Date Correction**:
   - File timestamp for `data/models/prism_best_model.pkl`: `Sun Nov 15 03:53:08 2026`.
   - Corrected earlier textual typo citing "Nov 16, 2026", which was the execution timestamp of the downstream Phase 3 surveillance pipeline (`Mon Nov 16 01:54:05 2026`).

### 14.5 Formal Resolution & Closure
- **Issue Status:** **CLOSED** (Formally resolved on November 18, 2026).
- **Designated Operational Model:** `prism_xgb_notype_seed0.pkl` (24 deployment-valid features, optimal validation threshold `0.009403`, SHA-256: `e48473fa5ca0e666a0fbe7381192b488f9da6d0305a7ff5be8ac39c8771ec9b4`). Registered in `data/models/OPERATIONAL_MODEL.json`.
- **Surveillance Pipeline Regeneration:** Phase 3 surveillance artifacts regenerated into `data/processed/pipeline_outputs_v2/` (Total alerts: 39,037; Tier 1: 1,073; Tier 2: 37,936; Tier 3: 28; Incidents: 25,680; Missing timestamps: 0).
- **All 7 Baseline Artifacts:** Bitwise intact and preserved with matching SHA-256 hashes.
- **Evidence Verification:** Full test suite passing (44/44 tests). Zero technology outside locked stack.






# PRISM — GNN Graph Representation & Temporal Isolation Specification

> **Document Type:** Graph Machine Learning Data Architecture Specification  
> **Status:** APPROVED & EMPIRICALLY VERIFIED (Phase 4 Steps 1 & 2 Approved)  
> **Target Subsystem:** `PRISM/ml/models/gnn/` (`dataset.py`, `models.py`)  
> **Last Updated:** 2026-11-16  

---

## 1. Executive Summary & Graph Data Contract

In Phase 4, PRISM introduces **inductive, direction-preserving deep graph representation learning** for edge-level money laundering surveillance. 

To benchmark GraphSAGE directly against the locked XGBoost champion model, the graph data pipeline (`ml/models/gnn/dataset.py`) transforms chronological transaction logs into PyTorch Geometric (PyG) `GraphSnapshot` objects.

```mermaid
flowchart TD
    subgraph Raw Partition [Chronological Partition Window D]
        TXN[Transaction Log: sender, receiver, amount_usd, timestamp, channels, rails]
    end

    subgraph Historical Context [Priors Strictly From Train: Days 1-7.7]
        PRIORS[Historical Node Priors: In/Out Degrees, In/Out Strengths, Branch Frequencies]
        CTX[GraphContext: Historical Graph Context From Train]
    end

    subgraph Feature Synthesis [ml/models/gnn/dataset.py]
        NODE_GEN["build_node_feature_matrix()\n(14 Exact Dimensions)"]
        EDGE_GEN["FeatureExtractor.extract_features()\n(30 Baseline Dimensions)"]
    end

    subgraph GraphSnapshot [PyG Data Object]
        X["x: Node Matrix [V, 14]"]
        EI["edge_index: Forward Flow [2, E] (u -> v)"]
        EIR["edge_index_rev: Reverse Flow [2, E] (v -> u)"]
        EA["edge_attr: Baseline Features [E, 30]"]
        EP["edge_pairs: Target Nodes [2, E]"]
        Y["y: Edge Labels [E] (0.0 or 1.0)"]
    end

    TXN & PRIORS --> NODE_GEN --> X
    TXN & CTX --> EDGE_GEN --> EA
    TXN --> EI & EIR & EP & Y
```

---

## 2. Graph Observation Protocol (Periodic Batch Surveillance)

PRISM models anti-money laundering monitoring under the **Periodic Batch Surveillance** operational paradigm (e.g. daily, weekly, or 24–48 hour surveillance cycles):

### 2.1 Surveillance Window Edge Participation
- **Training Graph Snapshot ($t \in [1.00, 7.70)$ days)**:
  - Message passing edges: **Training edges only** ($E_{\text{train}}$, 64,261 unique directed edges).
  - Node set: All 91,803 accounts transacting during the training period ($V_{\text{train}}$).
- **Validation Graph Snapshot ($t \in [7.70, 9.20)$ days)**:
  - Message passing edges: **Validation edges only** ($E_{\text{val}}$, 14,558 unique directed edges).
  - Training edges are **NOT** combined into the validation message passing graph. In periodic batch surveillance, message passing aggregates structural patterns (e.g. structuring bursts, fan-out/fan-in chains) occurring **within the active observation batch**. Historical context is supplied orthogonally via node feature priors and historical edge features.
  - Node set: All 25,571 accounts transacting within the validation window ($V_{\text{val}}$).
- **Held-Out Test Graph Snapshot ($t \in [9.20, 17.58]$ days)**:
  - Message passing edges: **Test edges only** ($E_{\text{test}}$, 14,660 unique directed edges).
  - Node set: All 25,271 accounts transacting within the test window ($V_{\text{test}}$).

### 2.2 Target Edge Participation in Message Passing
- **Target Edge Participation**: In periodic batch surveillance, when evaluating an edge $e = (u, v)$ within the active observation window, that edge **participates** in the structural message passing graph as an unlabeled topological conduit.
- **Reason**: The transaction $u \to v$ physically took place within the batch; therefore, receiver $v$ did receive funds from sender $u$ during this surveillance period. The GNN uses the presence of this transaction to compute the contextual node representations $h_u$ and $h_v$.
- **Strict Label Isolation**: The binary ground-truth label $y_e \in \{0, 1\}$ (`is_fraud`) is **strictly quarantined** to `snapshot.y`. Edge labels **never participate** in message passing, node feature construction, or edge attribute extraction.

### 2.3 Active-Window Node Features Scope
- Node features dimensions 10–13 (`win_in_degree_log`, `win_out_degree_log`, `win_in_strength_log`, `win_out_strength_log`) use **all transactions occurring within that specific observation window** (`window_df`).
- They measure the localized activity intensity and volume throughput of each account during the surveillance cycle.

---

## 3. Entity-Type Provenance & Training-Only Quantile Verification

### 3.1 Provenance Audit & Resolution
- **Upstream Flaw**: In reference RUDRA (`real_data_loader.py` lines 180–206), `sender_type` and `receiver_type` were computed post-hoc across all 100k transactions (all 17.6 days) using the 75th percentile of transaction activity. This was **synthetic metadata with forward temporal leakage**, not verified bank KYC records.
- **PRISM Resolution**: All entity classifications are recomputed strictly using the training partition (`train_df`, Days 1.0–7.7). No validation or test transactions contribute to entity-type assignments.

### 3.2 Exact Training-Only Quantile Calculation & Tie Handling
The training-only derivation in `build_historical_priors(train_df)` operates as follows:

1. **Transaction Count Aggregation**:
   ```python
   all_accounts = pd.concat([train_df["sender_id"], train_df["receiver_id"]])
   account_activity = all_accounts.value_counts().to_dict()
   ```
   Aggregates the total number of appearances in `train_df` across all 91,803 training accounts.
2. **75th Percentile Calculation**:
   ```python
   act_values = list(account_activity.values())
   activity_75th = float(np.percentile(act_values, 75))
   ```
   Computed via NumPy's default linear interpolation method over the training activity distribution.
3. **Priority & Tie Handling Hierarchy**:
   For each account $a$ observed in training:
   - **Priority 1 (`shell_company`)**: If $\text{out\_fan}(a) \ge 5$ and $\text{out\_fan}(a) \ge 3 \times \max(\text{in\_fan}(a), 1)$. (Identifies aggressive fan-out dispersion regardless of total volume).
   - **Priority 2 (`business`)**: If $\text{activity}(a) \ge \text{activity\_75th}$ AND $\text{activity}(a) \ge 5$.  
     *Tie Handling*: Evaluated using a weak inequality ($\ge$). Any account with transaction count strictly equal to $\text{activity\_75th}$ qualifies, provided $\text{activity}(a) \ge 5$.
   - **Priority 3 (`individual`)**: All remaining accounts present in `train_df` (baseline majority class).
4. **Cold-Start / Unseen Accounts (`is_type_unknown`)**:
   - Any account **not observed in `train_df`** (54.7% of validation accounts, 57.7% of test accounts) has zero training activity.
   - It is explicitly assigned `is_type_unknown = 1.0` with `is_individual = 0.0`, `is_business = 0.0`, and `is_shell_company = 0.0`.
   - It is **never** silently assumed to be an "individual".
5. **Empirical Invariance Proof**:
   Unit test `test_entity_type_future_invariance` validates that adding, mutating, or deleting transactions in the validation or test periods leaves training-derived entity types and priors bitwise identical.

---

## 4. Branch Feature Simplification & Collision Elimination

In the reference RUDRA implementation (`gnn_model.py`), branch strings were mapped via Python's built-in `hash(branch) % 8`:
1. **Critical Flaw 1 (Process Non-Determinism)**: In Python 3, `hash()` is randomized per process via SipHash (`PYTHONHASHSEED`). Restarting Python causes the identical branch to map to a different bucket, introducing arbitrary feature drift.
2. **Critical Flaw 2 (Massive Collision Rate)**: The dataset contains **5,266 unique branches** (`Bank-127593`, `Bank-11`, etc.). Hashing 5,266 branches into 8 buckets forces an average of **658.2 distinct branches into every bucket** (min 639, max 679). Two unrelated nodes sharing a bucket have only a $\approx 0.15\%$ probability of actually belonging to the same branch.
3. **PRISM Approved Simplification**:
   We removed arbitrary hash bits (`branch_hash_bit0`, `branch_hash_bit1`) and retain only:
   - `has_branch` (1 dim): 1.0 if branch string exists and is non-empty, else 0.0.
   - `branch_freq_log` (1 dim): $\log(1 + \text{freq}_{\text{train}}(\text{branch}))$, derived strictly from training data. Identifies commercial banking hubs vs low-volume branches. Unseen branches cleanly receive 0.0.

---

## 5. Approved 14-Dimensional Node Feature Schema

The exact approved 14-dimensional node feature schema (`NODE_FEATURE_DIM = 14`):

| Group | Dimension | Feature Name | Description | Value Range | Cold-Start Unseen Value |
|---|---|---|---|---|---|
| **Entity Type** | 0 | `is_individual` | Training activity prior: Individual | $\{0.0, 1.0\}$ | $0.0$ |
| | 1 | `is_business` | Training activity prior: Business | $\{0.0, 1.0\}$ | $0.0$ |
| | 2 | `is_shell_company` | Training activity prior: Shell Company | $\{0.0, 1.0\}$ | $0.0$ |
| | 3 | `is_type_unknown` | Cold-start unseen entity indicator | $\{0.0, 1.0\}$ | **$1.0$** |
| **Branch Density** | 4 | `has_branch` | Indicator for non-empty branch | $\{0.0, 1.0\}$ | Window value / $0.0$ |
| | 5 | `branch_freq_log` | $\log(1 + \text{freq}_{\text{train}}(\text{branch}))$ | $[0, \infty)$ | $0.0$ |
| **Historical Priors** | 6 | `hist_in_degree_log` | $\log(1 + d_{\text{in\_train}}(u))$ | $[0, \infty)$ | **$0.0$ (Zero Prior)** |
| *(From Training)* | 7 | `hist_out_degree_log` | $\log(1 + d_{\text{out\_train}}(u))$ | $[0, \infty)$ | **$0.0$ (Zero Prior)** |
| | 8 | `hist_in_strength_log` | $\log(1 + \sum \text{amt}_{\text{in\_train}}(u))$ | $[0, \infty)$ | **$0.0$ (Zero Prior)** |
| | 9 | `hist_out_strength_log`| $\log(1 + \sum \text{amt}_{\text{out\_train}}(u))$| $[0, \infty)$ | **$0.0$ (Zero Prior)** |
| **Observation Window**| 10 | `win_in_degree_log` | $\log(1 + d_{\text{in\_window}}(u))$ | $[0, \infty)$ | Active Window Value |
| *(From Batch)* | 11 | `win_out_degree_log` | $\log(1 + d_{\text{out\_window}}(u))$ | $[0, \infty)$ | Active Window Value |
| | 12 | `win_in_strength_log` | $\log(1 + \sum \text{amt}_{\text{in\_window}}(u))$ | $[0, \infty)$ | Active Window Value |
| | 13 | `win_out_strength_log`| $\log(1 + \sum \text{amt}_{\text{out\_window}}(u))$| $[0, \infty)$ | Active Window Value |

---

## 6. Direction-Preserving Graph Representation

In financial money laundering, transaction direction is paramount:
- A **Funnel Node** has high in-degree ($d_{\text{in}} \gg 1$) and small out-degree ($d_{\text{out}} = 1$). Collapsing the graph into an undirected graph destroys this funnel structure completely.
- A **Smurfing Node** has high out-degree ($d_{\text{out}} \gg 1$) and small in-degree ($d_{\text{in}} = 1$).

### PyG Dual-Index Contract:
In `GraphSnapshot`:
1. **`edge_index` $[2, E]$ (Fund Flow Direction)**:
   - `edge_index[0]` = sender account $u$
   - `edge_index[1]` = receiver account $v$
   - Represents the physical flow of money $u \to v$.
2. **`edge_index_rev` $[2, E]$ (Reverse Flow Direction)**:
   - `edge_index_rev[0]` = receiver account $v$
   - `edge_index_rev[1]` = sender account $u$
   - Represents the incoming counterparty relationship $v \leftarrow u$.
3. **Preservation Guarantee**:
   Opposing transactions ($A \to B$ and $B \to A$) are retained as distinct directed edges with their own unique edge feature vectors and labels.

---

## 7. Dependency Reproducibility & Package Installation Sources

All packages are pinned in `PRISM/requirements.txt` under Python 3.14.6 AMD64 on Windows 11:

| Package | Pinned Version | Installation Source / Index URL | Hardware Target |
|---|---|---|---|
| `torch` | `2.15.0+cpu` | PyTorch Official CPU Wheel Index (`https://download.pytorch.org/whl/cpu`) | CPU (x86_64) |
| `torch-geometric` | `2.8.1` | PyPI (`https://pypi.org/simple`) | Pure Python / Torch Native |
| `xgboost` | `3.2.0` | PyPI | Windows AMD64 |
| `scikit-learn` | `1.9.0` | PyPI | Windows AMD64 |
| `networkx` | `3.6.1` | PyPI | Universal |
| `pandas` | `3.0.5` | PyPI | Windows AMD64 |
| `pyarrow` | `25.0.1` | PyPI | Windows AMD64 |
| `shap` | `0.54.1` | PyPI | Windows AMD64 |

---

## 8. Inductive GraphSAGE Architecture Contract (Step 3)

The GraphSAGE model (`ml/models/gnn/models.py`) implements the following verified execution sequence per hop:
1. **Parallel Directional Message Passing**:
   $h_{\text{fwd}}^{(l)} = \text{SAGEConv}_{\text{fwd}}(h^{(l-1)}, \text{edge\_index})$ ($u \to v$)
   $h_{\text{rev}}^{(l)} = \text{SAGEConv}_{\text{rev}}(h^{(l-1)}, \text{edge\_index\_rev})$ ($v \to u$)
2. **Bidirectional Concatenation**:
   $h_{\text{cat}}^{(l)} = [h_{\text{fwd}}^{(l)} \,\|\, h_{\text{rev}}^{(l)}] \in \mathbb{R}^{V \times 64}$
3. **Pre-Activation Layer Normalization**:
   $h_{\text{norm}}^{(l)} = \text{LayerNorm}_{64}(h_{\text{cat}}^{(l)})$
4. **Non-Linearity & Dropout**:
   $h^{(l)} = \text{Dropout}_{0.2}(\text{ReLU}(h_{\text{norm}}^{(l)}))$
- **Edge Prediction Head**:
  For edge $e = (u, v)$ with attributes $a_e \in \mathbb{R}^{30}$:
  $$z_e = [h_u \,\|\, h_v \,\|\, a_e] \in \mathbb{R}^{64 + 64 + 30} = \mathbb{R}^{158}$$
  $$\hat{y}_e = \text{MLP}(z_e) \quad (\text{Linear}(158, 64) \to \text{ReLU} \to \text{Dropout}(0.2) \to \text{Linear}(64, 32) \to \text{ReLU} \to \text{Linear}(32, 1))$$
- **Model Selection & Quarantined Test Evaluation**:
  - Model trained on `train_snapshot` with class-weighted BCE loss (`pos_weight = 22.1488`).
  - Checkpoints and threshold tuned exclusively on `val_snapshot`.
  - `test_snapshot.y` remains strictly quarantined until final evaluation.

---

## 9. Feature Normalization & Warning Audit Findings (Step 3 Post-Evaluation Audit)

### 9.1 Feature Normalization Audit & v2 Experiment
- **Audit Result**: Continuous edge attributes span heterogeneous ranges (`[0, 1]` for payment rail shares up to `>1,000` for raw degrees).
- **v2 Feature Scaler Implementation (`ml/models/gnn/scaling.py`)**:
  - Continuous node features (9 dims) and continuous edge features (22 dims) are standardized via training-fitted mean and standard deviation.
  - Binary indicators (5 node dims, 8 edge dims) are preserved untouched.
  - Scaler configuration saved to `data/models/graphsage_v2_scaler.json`.
- **v2 Empirical Results**:
  - **Test Recall**: Jumped from $84.18\%$ (v1) to **$92.29\%$ (v2)**, reducing missed frauds from 236 to **115**.
  - **Validation AUPRC**: Rose from $0.0954$ (v1) to **$0.1736$ (v2)** (+81.9% relative gain).
  - **Test $F_2$**: Improved from $0.4638$ (v1) to **$0.4822$ (v2)**.
  - **XGBoost Retains Champion**: Due to superior precision ($20.74\%$ vs $16.57\%$) and test AUPRC ($0.3458$ vs $0.1848$). All v1 and v2 artifacts are independently persisted.

### 9.2 Pytest Warning Audit (202 Warnings)
- 1 `FutureWarning`: PyTorch JIT deprecation in Python 3.14 (`torch.jit.script`). Not invoked in PRISM runtime.
- 201 `DeprecationWarning`: PyG 2.8.1 `inspector.py` reflection inspection under Python 3.14 PEP 695 type parameter changes. Benign runtime notices without computational or gradient impact.

---

## 10. Remediation of ISSUE-019: Unified Entity-Type Provenance & Cold-Start Encoding

### 10.1 Provenance Resolution Contract
- **Root Cause**: Upstream Parquet columns `sender_type` and `receiver_type` were computed over all 17.6 days in the dataset generator.
- **Unified Training-Only Injection**:
  `build_graph_context` now requires/accepts `entity_types: Optional[Dict[str, str]]`. Both `ml/models/gnn/dataset.py` and `ml/pipelines/runner.py` supply `priors.node_types` derived strictly from `train_df`.
  Raw Parquet columns `sender_type` and `receiver_type` are completely ignored when `entity_types` is provided.
- **No Forward Contamination**: Validation and test transactions do not participate in entity-type derivations, and ground-truth fraud labels are never accessed.

### 10.2 Cold-Start [0, 0, 0] Indicator Contract
- **Explicit Unknown Representation**:
  In `GraphContext.get_node_type(node)`, accounts absent from `node_attributes` or `priors.node_types` strictly return `"unknown"`. The silent default to `"individual"` has been eliminated.
- **Edge Feature Encoding**:
  In `FeatureExtractor.extract_features()`, unknown accounts yield:
  $$\text{sender\_is\_individual} = 0, \quad \text{sender\_is\_business} = 0, \quad \text{sender\_is\_shell} = 0$$
  $$\text{receiver\_is\_individual} = 0, \quad \text{receiver\_is\_business} = 0, \quad \text{receiver\_is\_shell} = 0$$
- **Node-Edge Consistency**:
  - Node representation: $\text{is\_type\_unknown} = 1.0$, with individual/business/shell flags at $0.0$.
  - Edge representation: $[0, 0, 0]$ across the three entity indicator flags.
  - Node and edge feature representations are 100% mathematically aligned for all cold-start entities (54.7% in validation, 57.7% in test).

### 10.3 Schema Preservation & Regression Verification
- **Edge Schema**: Strictly preserved at 30 dimensions (`BASELINE_FEATURE_COLUMNS`).
- **Node Schema**: Strictly preserved at 14 dimensions (`NODE_FEATURE_NAMES`).
- **Regression Suite**: Tested in `tests/test_issue_019_regression.py` covering all 10 mandated criteria with 10/10 tests passing. Full suite: 40/40 tests passing.
- **Artifact Preservation**: All 7 model, metric, and scaler checkpoints remain strictly untouched and bitwise identical.



# PRISM — Direction-Preserving Inductive GraphSAGE Technical Evaluation & Audit Report

> **Document Type:** Model Evaluation, Architecture Specification & Technical Audit  
> **Status:** AUDITED & VERIFIED (Provisionally Accepted Baseline; Champion XGBoost Preserved)  
> **Artifact Targets:** 
> - v1: `PRISM/data/models/graphsage_best_model.pt`, `PRISM/data/models/graphsage_metrics.json`
> - v2: `PRISM/data/models/graphsage_v2_best_model.pt`, `PRISM/data/models/graphsage_v2_metrics.json`, `PRISM/data/models/graphsage_v2_scaler.json`  
> **Date:** November 17, 2026  

---

## 1. Executive Summary & Three-Way Benchmark Comparison

In Phase 4 Step 3, PRISM implemented and evaluated **Direction-Preserving Inductive GraphSAGE** for edge-level money laundering surveillance on the 100k IBM AML benchmark. Following the post-evaluation audit, a separate **GraphSAGE v2** experiment was conducted incorporating leak-free continuous feature standardization while preserving binary indicators.

### Comprehensive Benchmark: Champion XGBoost vs GraphSAGE v1 vs GraphSAGE v2

| Metric | Champion XGBoost (`prism_best_model.pkl`) | GraphSAGE v1 (Unnormalized) | GraphSAGE v2 (Feature-Scaled) | v2 vs v1 Delta | v2 vs XGBoost Delta |
|---|---|---|---|:---:|:---:|
| **Test Recall** | 88.40% (1,319 / 1,492) | 84.18% (1,256 / 1,492) | **92.29% (1,377 / 1,492)** | **$+8.11\%$** | **$+3.89\%$ (v2 leads)** |
| **Missed Fraud Edges (FN)** | 173 | 236 | **115** | **$-121$ fewer missed** | **$-58$ fewer missed** |
| **Test Precision** | **20.74%** | 16.59% | 16.57% | $-0.02\%$ | $-4.17\%$ (XGBoost leads) |
| **False Positives (FP)** | **5,041** | 6,315 | 6,932 | $+617$ | $+1,891$ (XGBoost leads) |
| **Test $F_2$ Score** | **0.5350** | 0.4638 | 0.4822 | **$+0.0184$** | $-0.0528$ (XGBoost leads) |
| **Test ROC-AUC** | **0.7993** | 0.7250 | 0.7301 | **$+0.0051$** | $-0.0692$ (XGBoost leads) |
| **Test AUPRC** | **0.3458** | 0.1933 | 0.1848 | $-0.0085$ | $-0.1610$ (XGBoost leads) |
| **Val AUPRC** | 0.3342 | 0.0954 | **0.1736** | **$+81.9\%$ relative** | $-0.1606$ |
| **Decision Threshold** | 0.0109 (scanned on Val PR) | 0.4781 (scanned on Val PR) | 0.1351 (scanned on Val PR) | — | — |

> **Terminology Note**: All sample counts represent **fraud-labelled counterparty edges / directed relationships** ($u \to v$) within the observation window. They do not denote confirmed multi-hop rings or full criminal syndicates.

---

## 2. Architecture Code Verification & Discrepancy Resolution

An inspection of `ml/models/gnn/models.py` (`DirectionalGraphSAGE`) resolves the discrepancy between the earlier theoretical formulation and the actual PyTorch code:

### Exact Execution Sequence per GNN Hop:
1. **Linear Neighborhood Aggregation**:
   - `h_fwd = self.conv_fwd(x, edge_index)` along forward flow $u \to v$.
   - `h_rev = self.conv_rev(x, edge_index_rev)` along reverse citation $v \to u$.
   *(Note: PyG `SAGEConv` applies linear transformations $W_1 x_i + W_2 \text{mean}(x_j)$ with no internal non-linearity).*
2. **Bidirectional Concatenation**:
   `h = torch.cat([h_fwd, h_rev], dim=-1)` $\implies [V, 64]$.
3. **Pre-Activation Layer Normalization**:
   `h = self.norm(h)` (`nn.LayerNorm(64)` applied directly to the concatenated linear projections).
4. **Non-Linearity**:
   `h = F.relu(h)`.
5. **Regularization**:
   `h = self.dropout(h)` (`nn.Dropout(p=0.2)`).

```mermaid
flowchart TD
    X["Input Representation h^(l-1) [V, d_in]"]
    EI["edge_index [2, E] (u -> v)"]
    EIR["edge_index_rev [2, E] (v -> u)"]

    X & EI --> CF["conv_fwd: SAGEConv(d_in, 32, aggr='mean')"]
    X & EIR --> CR["conv_rev: SAGEConv(d_in, 32, aggr='mean')"]

    CF & CR --> CAT["torch.cat([h_fwd, h_rev], dim=-1) [V, 64]"]
    CAT --> LN["LayerNorm(64) [Pre-Activation Normalization]"]
    LN --> ACT["F.relu() [Non-Linear Activation]"]
    ACT --> DO["nn.Dropout(p=0.2)"]
    DO --> OUT["Output Representation h^(l) [V, 64]"]
```

### Discrepancy Resolution:
The earlier mathematical sketch written in informal text ($h = \text{Dropout}(\text{LayerNorm}([\text{ReLU}(\text{SAGEConv})]))$) placed ReLU before concatenation. The actual implemented code places concatenation first, followed by **Pre-Activation LayerNorm**, ReLU, and Dropout. This Pre-Activation LayerNorm design provides superior numerical gradient stabilization across deep graph message passing.

---

## 3. Entity-Type Provenance Trace (Baseline Edge Features)

A targeted code trace was performed on the six binary edge attributes:
`sender_is_individual`, `sender_is_business`, `sender_is_shell`, `receiver_is_individual`, `receiver_is_business`, `receiver_is_shell`.

### Exact Trace & Identified Limitation:
1. **Extraction Source**: In `ml/features/extractor.py` (lines 151–153, 181–186):
   ```python
   u_type = context.get_node_type(u)
   v_type = context.get_node_type(v)
   "sender_is_individual": int(u_type == "individual"),
   "sender_is_business": int(u_type == "business"),
   "sender_is_shell": int(u_type == "shell_company"),
   ...
   ```
2. **Context Origin**: `context` is created via `build_graph_context(train_df)` in `ml/models/gnn/dataset.py` (line 354) and defined in `ml/features/context.py` (lines 93–101):
   ```python
   sender_type_map = df.set_index(sender_col)["sender_type"].to_dict() if "sender_type" in df.columns else {}
   receiver_type_map = df.set_index(receiver_col)["receiver_type"].to_dict() if "receiver_type" in df.columns else {}
   for nid in all_node_ids:
       ntype = sender_type_map.get(nid, receiver_type_map.get(nid, "Individual"))
       graph.add_node(nid, type=ntype, branch=nbr)
   ```
3. **Audit Finding**:
   - **Node features ($X \in \mathbb{R}^{V \times 14}$)** in `dataset.py` successfully use the training-derived `priors.node_types` recomputed strictly on training transaction volume.
   - **Edge features ($E_{\text{attr}} \in \mathbb{R}^{E \times 30}$)** in `extractor.py` query `GraphContext.get_node_type()`, which populated its node attributes from the raw `train_df["sender_type"]` and `train_df["receiver_type"]` columns loaded from `transactions.parquet`.
   - As audited in Phase 1 profiling, those underlying columns in the raw dataset were generated globally in RUDRA across all 17.6 days. While `build_graph_context` was called exclusively on `train_df` (preventing node set leakage), the categorical labels inside those training rows originated from the global calculation.
   - **Resolution Policy**: In accordance with project rules, we do not modify Phase 1–3 code or retrain existing models. This provenance disconnection is documented as an unresolved limitation of the 30 baseline edge features (logged as `ISSUE-019`).

---

## 4. Training Convergence Analysis (GraphSAGE v2)

Inspection of the full 25-epoch training log (`data/models/graphsage_v2_metrics.json`):

1. **Why the Best Checkpoint Occurred at Epoch 25**:
   `GraphSAGETrainer` explicitly evaluates `val_auprc > self.best_val_auprc` at each epoch. Throughout epochs 18–25, Validation AUPRC accelerated steadily:
   - Epoch 18: `0.0957`
   - Epoch 20: `0.1135`
   - Epoch 22: `0.1483`
   - Epoch 24: `0.1678`
   - Epoch 25: **`0.1736` (Peak)**
2. **Termination Reason**:
   Training terminated because it reached the **configured maximum epoch limit (25 epochs)**. Early stopping (`patience=8`) did not trigger because validation AUPRC improved every epoch from epoch 18 to 25.
3. **Loss vs Metric Divergence**:
   - Validation loss reached its minimum of **`1.3857` at Epoch 10/11** and subsequently drifted upward to `1.6748` at Epoch 25, while training loss declined monotonically ($1.33 \to 1.00$).
   - This divergence indicates that while probability calibration was beginning to overfit, the decision boundary's ranking separation was sharpening, pushing true positive edges into higher relative rank percentiles.
4. **Convergence Status**:
   The model had passed its cross-entropy loss optimum, but had not yet plateaued in Precision-Recall ranking performance.

---

## 5. Normalization Audit & Trade-Off Analysis

### 5.1 Verification Checklist
- **Binary Features**: Verified untouched. Node columns `[0, 1, 2, 3, 4]` and edge columns `[17, 18, 19, 20, 21, 22, 23, 24]` retain exact discrete $\{0.0, 1.0\}$ values before and after transformation (`test_scaler_preserves_binary_indicators_and_standardizes_continuous` PASSED).
- **Continuous Features**: Standardized to zero-mean and unit-variance (9 node columns, 22 edge columns).
- **Leakage Isolation**: `GraphFeatureScaler.fit` was executed exclusively on `train_raw.x` and `train_raw.edge_attr`. Zero validation or test statistics contaminated the scaler.
- **Zero-Variance Safety**: Confirmed active via epsilon floor ($\sigma < 10^{-7} \implies \sigma = 1.0$). No zero-variance columns were detected.

### 5.2 Why GraphSAGE v2 Achieves Higher Recall but Lower AUPRC than v1
1. **Operating Point vs Integrated Curve**:
   - **Recall** is evaluated at a single optimal threshold ($\tau = 0.1351$, scanned on validation PR to maximize $F_2$ with $\beta=2$). Standardizing continuous features allowed the edge MLP to capture fractional typologies that unscaled integer features previously masked, boosting operational recall from 84.18% to **92.29%**.
   - **AUPRC** integrates precision across all possible thresholds $[0, 1]$.
2. **Probability Distribution Compression**:
   - In v1, unscaled integer features caused extreme logit values and an optimal threshold of `0.4781`. In the top decile (very low recall), v1 had higher precision spikes because raw integer counts acted as a conservative filter.
   - In v2, continuous feature standardization compressed predicted probabilities into a narrower range ($[0.05, 0.35]$), lowering the optimal threshold to `0.1351`. While this drastically improved operational sensitivity across the entire batch, bidirectional message passing elevated connected benign neighbors into medium-risk probability bands, producing more false positives in high-confidence regions and slightly reducing integrated AUPRC ($0.1933 \to 0.1848$).

---

## 6. Reproducibility & Cryptographic Integrity

### 6.1 Configured vs Demonstrated Reproducibility
- **Configured Reproducibility**:
  Explicitly seeded `random.seed(42)`, `np.random.seed(42)`, `torch.manual_seed(42)`. Enforced deterministic node-to-index mapping via `sorted(list(...))`.
- **Demonstrated Reproducibility Boundary**:
  `torch.use_deterministic_algorithms(True)` was not enabled due to lack of strict deterministic CPU kernel guarantees in all PyG message-passing routines. We do **not** claim bitwise reproducibility across different hardware architectures, thread counts (`OMP_NUM_THREADS`), or PyTorch versions without experimental validation.

### 6.2 Recalculated SHA-256 Digest Audit
Every artifact in `PRISM/data/models/` was independently hashed via SHA-256:

| Artifact Path | Role | SHA-256 Digest | Status |
|---|---|---|:---:|
| `data/models/prism_best_model.pkl` | **XGBoost Champion Model** | `D4512BDFEFF2FFFAB937E8F49CBF46BCEE8B27FB91DFF53FCB89A2B480EE2148` | **UNMODIFIED (LOCKED)** |
| `data/models/prism_best_model_metrics.json` | **Champion Model Metrics** | `ACAF123CB6C8C5FBCD74779F5D18CBCC07064ED23AA67B077EF6657B9A9021A0` | **UNMODIFIED (LOCKED)** |
| `data/models/graphsage_best_model.pt` | **GraphSAGE v1 Model** | `43034CF77C53C092897EDAECE2AE54C55ECBC5383F78268340B0BFAC72300DF5` | **UNMODIFIED (PRESERVED)** |
| `data/models/graphsage_metrics.json` | **GraphSAGE v1 Metrics** | `20F34C760138D6937602F2771610B6060110FA795E41260AAC920E229D21C6F2` | **UNMODIFIED (PRESERVED)** |
| `data/models/graphsage_v2_best_model.pt`| **GraphSAGE v2 Model** | `F3AE2E1A6B1BF81874EF800785944922420752093381F7E5C2D63B8CCE27029F` | **VERIFIED (SEPARATE)** |
| `data/models/graphsage_v2_metrics.json` | **GraphSAGE v2 Metrics** | `8D5458B15FBEDC462386FF7070B4695C087727C63CA5DC4C4527814B9D80F560` | **VERIFIED (SEPARATE)** |
| `data/models/graphsage_v2_scaler.json` | **GraphSAGE v2 Scaler** | `8402EDB2CE6EE05C9B30DA5708D0DED1CE05B1C0BFE89381A67FBAA2C54CC9EA` | **VERIFIED (SEPARATE)** |

---

## 7. Scope Enforcement & Stop Condition

In strict accordance with audit instructions:
- **No GAT model was implemented.**
- **No model was retrained.**
- **No ensemble, stacking, or fusion was performed.**
- **No frontend or backend work was initiated.**
- **XGBoost champion remains untouched.**

**STOPPED. Audit complete. Awaiting explicit approval before proceeding to Phase 4 Step 4 (GAT).**

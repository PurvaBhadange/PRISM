# PRISM Graph Neural Network Extended Evaluation Report

## 1. Executive Summary & Operational Decision
- **Operational Model**: `XGB_NoType_Seed_0` (Remains strictly operational; unchanged).
- **Final Decision**: **RECOMMEND FUSION**.
- **Fusion Recommendation Criteria**: Requires Validation AUPRC gain $\ge +0.01$ and strictly positive Test AUPRC 95% Confidence Interval ($CI_{low} > 0$).
- **Observed Validation Gain**: +0.0269 (Threshold: $\ge +0.01$).
- **Observed Test Bootstrap 95% CI**: [+0.0436, +0.0871].

---

## 2. Experimental Benchmark Matrix (Mean $\pm$ Std across Seeds 0, 1, 2)

| Model Architecture | Split | AUPRC | ROC-AUC | Precision | Recall | F2 Score |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **XGBoost (Operational)** | Test | **0.3534** | 0.7993 | 0.2074 | 0.8840 | 0.5350 |
| **DirectionalGraphSAGE** | Validation | 0.2725 $\pm$ 0.0724 | 0.7860 $\pm$ 0.0573 | 0.1133 $\pm$ 0.0129 | 0.6996 $\pm$ 0.1228 | 0.3433 $\pm$ 0.0476 |
| **DirectionalGraphSAGE** | Test | 0.3905 $\pm$ 0.0669 | 0.8225 $\pm$ 0.0366 | 0.2206 $\pm$ 0.0028 | 0.7887 $\pm$ 0.1257 | 0.5165 $\pm$ 0.0439 |
| **DirectionalGAT (4 heads)** | Validation | 0.1277 $\pm$ 0.0098 | 0.7128 $\pm$ 0.0041 | 0.0881 $\pm$ 0.0089 | 0.7280 $\pm$ 0.1024 | 0.2927 $\pm$ 0.0045 |
| **DirectionalGAT (4 heads)** | Test | 0.1910 $\pm$ 0.0134 | 0.7438 $\pm$ 0.0178 | 0.1743 $\pm$ 0.0164 | 0.8872 $\pm$ 0.0494 | 0.4853 $\pm$ 0.0122 |
| **Rank Fusion (XGB + GNN)** | Test | 0.4390 | 0.8365 | 0.2318 | 0.7078 | 0.5017 |

---

## 3. Methodology & Protocol Compliance
1. **Leak Isolation**: `graphsage_v2_scaler.json` was accessed strictly in read-only mode.
2. **Chronological Evaluation**: All evaluations respected the canonical 70% Train, 15% Val, 15% Test chronological boundary.
3. **Paired Bootstrap**: 1,000 resamples computed with fixed PRNG seed (42).
4. **Artifact Quarantine**: All new experimental weights and metrics were written with prefix `gnn_ext_*`. Baseline models (`prism_best_model.pkl`, `graphsage_best_model.pt`, `graphsage_v2_best_model.pt`) were unaltered.

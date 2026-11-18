# PRISM — Predictive Risk Intelligence & Suspicious Transaction Monitoring

PRISM is an independent, **ML-first financial crime intelligence and investigation platform** designed to identify suspicious transactions, evaluate multi-dimensional financial risk, uncover complex laundering networks, and provide evidence-grounded AI assistance for financial crime investigators.

---

## Workspace Architecture

```text
PRISM-Workspace/
│
├── reference/
│   └── RUDRA/       # Original reference repository (read-only reference)
│
└── PRISM/           # Our independent project
    ├── backend/     # Independent FastAPI application
    ├── frontend/    # Independent React + Vite + Tailwind interface
    ├── ml/          # Complete ML lifecycle (EDA, features, models, evaluation, SHAP)
    ├── graph/       # Graph analytics, Cypher queries, topology algorithms
    ├── ai/          # Evidence-grounded AI agent, MCP server, policy enforcement
    ├── data/        # Raw, processed, synthetic, and reference data
    ├── experiments/ # Model experimentation notebooks and logs
    ├── tests/       # Unit, integration, and contract tests
    ├── scripts/     # Utility and automation scripts
    └── docs/        # Architectural, analytical, and requirement documentation
```

---

## Technical Pillars

1. **60% Machine Learning & Data Science**: Leakage-free feature engineering, temporal validation, class imbalance management, XGBoost, GraphSAGE, stacked ensembles, decision-threshold tuning at F2 ($\beta=2.0$), and SHAP-based local explainability.
2. **25% AI & Generative AI**: Evidence-grounded investigator agent driven by Gemini / Claude, MCP tool discovery, deterministic action policy gating (P0–P4), and Human-in-the-Loop approval workflows.
3. **15% Graph Analytics**: FalkorDB property graph, Cypher pattern matching, temporal-causal fund-flow tracing, cyclic round-tripping, and shared-identifier collusion detection.

---

## Documentation

Detailed specifications and architectural blueprints:
- [Technology Stack Lock](docs/TECH_STACK_LOCK.md)
- [Complete RUDRA Study](docs/reference-analysis/RUDRA_COMPLETE_STUDY.md)
- [PRISM Product Requirements](docs/PRISM_PRODUCT_REQUIREMENTS.md)
- [RUDRA vs PRISM Differentiation](docs/reference-analysis/RUDRA_VS_PRISM.md)
- [Data Inventory](docs/reference-analysis/DATA_INVENTORY.md)
- [PRISM System Architecture](docs/architecture/PRISM_ARCHITECTURE.md)
- [Implementation Roadmap](docs/IMPLEMENTATION_ROADMAP.md)

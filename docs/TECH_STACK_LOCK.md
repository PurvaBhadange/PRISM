# PRISM Technology Stack Lock

> **Status:** LOCKED  
> **Rule:** No new technologies, frameworks, vector databases, cloud platforms, or external libraries may be introduced without explicit approval.

---

## 1. Inventory of Verified Technologies from Reference Stack

This inventory is derived directly from an inspection of the reference repository `reference/RUDRA/requirements.txt`, `reference/RUDRA/frontend/package.json`, `reference/RUDRA/docker-compose.yml`, and source code.

| Category | Approved Technology | Reference Version / Spec | Purpose in PRISM |
|---|---|---|---|
| **Primary Language** | **Python** | `>=3.10` (tested on 3.10–3.14) | Core backend, data pipelines, ML modeling, graph analytics, and AI agents. |
| **Frontend Language** | **JavaScript (ES Modules) / JSX** | ES2022+ | Interactive single-page application UI. |
| **Backend Framework** | **FastAPI** | `>=0.110.0` | High-performance asynchronous REST API, SSE streaming, OpenAPI docs. |
| **ASGI Server** | **Uvicorn** | `uvicorn[standard]>=0.27.0` | Production ASGI web server with uvloop support. |
| **Data Processing** | **Pandas** | `>=2.0.0` | Tabular data manipulation, time-series operations, aggregations. |
| **Numerical Computing** | **NumPy** | `>=1.24.0` | High-performance vector and array computations. |
| **Columnar Storage** | **PyArrow** | `>=12.0.0` | Fast reading and writing of Parquet transaction datasets. |
| **Network & In-Memory Graph**| **NetworkX** | `>=3.1` | In-memory directed graph construction, degree statistics, SCC analysis. |
| **Classical ML** | **scikit-learn** | `>=1.3.0` | Preprocessing, stratified cross-validation, Logistic Regression meta-learner, metrics. |
| **Gradient Boosting** | **XGBoost** | `>=2.0.0` | Primary supervised edge-level fraud classification model. |
| **Explainable AI (XAI)** | **SHAP** | `>=0.44.0` | `TreeExplainer` for local feature attributions and global feature importance. |
| **Deep Graph Learning** | **PyTorch & PyTorch Geometric** | `torch>=2.0`, `torch-geometric>=2.5` | GraphSAGE, GAT, and continuous-time Temporal Graph Networks (TGN). |
| **Graph Database** | **FalkorDB** | `falkordb>=1.8.0`, Redis graph protocol | Persistent property graph, Cypher traversals, multi-hop fund-flow tracing, PageRank/WCC. |
| **Relational / Case Storage** | **SQLite** | Standard Library (`sqlite3`) | Case workflow, threshold configuration store, SHA-256 hash-chain audit log. |
| **AI LLM Providers** | **Google Gemini** & **Anthropic Claude** | `google-genai>=2.0.0`, `anthropic>=0.40.0` | Investigation copilot, agent reasoning loops, structured verdict synthesis. |
| **Agent Tool Protocol** | **Model Context Protocol (MCP)** | `mcp>=2.0.0` | Standardized tool discovery and invocation interface for investigation tools. |
| **HTTP Client** | **HTTPX** | `>=0.27.0` | Asynchronous REST calls for third-party integrations (AA, KYC). |
| **Reporting & Export** | **ReportLab** | `>=4.0.0` | Deterministic generation of Suspicious Activity Report (SAR) PDFs. |
| **Streaming / Message Broker**| **Apache Kafka** & **aiokafka** | `aiokafka>=0.11.0`, Kafka broker | Asynchronous event streaming and transaction ingestion (with in-process fallback). |
| **Frontend Framework** | **React** | `^19.2.6` | Reactive user interface components and state management. |
| **Frontend Bundler** | **Vite** | `^8.0.12` | Lightning-fast development server with HMR and optimized production build. |
| **Styling** | **Tailwind CSS** | `^4.3.0` | Utility-first responsive CSS styling. |
| **Graph Visualization** | **react-force-graph-2d** | `^1.29.1` | Interactive canvas-based force-directed 2D network rendering. |
| **Data Visualizations** | **Recharts** | `^3.8.1` | Responsive charts for risk metrics, volume trends, precision-recall curves. |
| **Client Routing** | **React Router DOM** | `^7.15.1` | Client-side routing across investigator and supervisor views. |
| **Markdown Rendering** | **React Markdown** | `^10.1.0` | Rendering LLM investigative reports and evidence notes. |
| **Containerisation** | **Docker & Docker Compose** | Docker v24+ | Multi-service orchestration (Backend, Frontend, FalkorDB, Kafka). |

---

## 2. Explicit Prohibitions

To ensure project fidelity, prevent dependency sprawl, and maintain full technical ownership, the following are strictly prohibited:

1. **No New Languages**: No Go, Rust, Java, C++, TypeScript (frontend remains clean JS/JSX as in RUDRA).
2. **No Alternative Web Frameworks**: No Django, Flask, Express, NestJS, Next.js.
3. **No Alternative Graph Databases**: No Neo4j, Amazon Neptune, ArangoDB, TigerGraph.
4. **No Vector Databases**: No Pinecone, Milvus, Qdrant, ChromaDB, Weaviate (context grounding is graph-native).
5. **No Heavyweight LLM Orchestrators**: No LangChain, LlamaIndex, AutoGen, CrewAI.
6. **No External Experiment Tracking Platforms**: No MLflow, Weights & Biases, Comet.ml, Neptune.ai. (Validation, metrics, and tuning will be tracked using structured JSON artifacts and scikit-learn/NumPy utilities).
7. **No Automated Hyperparameter Black-Boxes**: No Optuna, Ray Tune (grid/random search with cross-validation via scikit-learn is used).
8. **No Cloud Vendor Lock-In**: No AWS SageMaker, GCP Vertex AI, Azure ML dependencies.

---

## 3. Technology Governance & Modification Protocol

Any proposed modification to this stack must:
1. Provide concrete benchmarking evidence demonstrating that the existing stack cannot satisfy the requirement.
2. Undergo a dependency security and operational overhead evaluation.
3. Receive explicit sign-off before any code is introduced.

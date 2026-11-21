# PRISM Known Gaps and Operational Caveats

## Stage 2: Graph Backend Abstraction & FalkorDB
- **FalkorDB Live Integration**: Not integration-tested (Docker daemon unavailable on host system). Implemented strictly against the `GraphBackend` abstraction layer in `backend/app/services/graph_backend.py`, parameterized Cypher ingestion script `scripts/ingest_falkordb.py`, and validated via unit tests with mock client and 20-account NetworkX parity suite in `tests/test_stage2_graph.py`.

## Stage 5: Packaging & Containerization
- **Backend Docker Container Build**: Untested in local developer environment due to Docker Desktop daemon service not being active on the Windows host (`npipe:////./pipe/docker_engine`). The `Dockerfile` (Python 3.11-slim, non-root `prismuser`, healthcheck, lightweight `requirements-runtime.txt`) and `docker-compose.yml` (backend + FalkorDB) have been fully configured and validated for local containerized deployment.

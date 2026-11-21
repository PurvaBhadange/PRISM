# PRISM Known Gaps and Operational Caveats

## Stage 2: Graph Backend Abstraction & FalkorDB
- **FalkorDB Live Integration**: Not integration-tested (Docker daemon unavailable on host system). Implemented strictly against the `GraphBackend` abstraction layer in `backend/app/services/graph_backend.py`, parameterized Cypher ingestion script `scripts/ingest_falkordb.py`, and validated via unit tests with mock client and 20-account NetworkX parity suite in `tests/test_stage2_graph.py`.

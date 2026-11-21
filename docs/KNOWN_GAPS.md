# PRISM Known Gaps and Operational Caveats

## 1. Containerization & Live Graph Database Status
- **Docker Daemon & Image Build**: Docker CLI (v29.7.2) is installed on the host system, but the Docker Desktop daemon service (`//./pipe/docker_engine`) is inactive. Consequently, the Docker image build and live multi-container orchestration were **not integration-tested** against a running Docker engine.
- **FalkorDB Live Integration**: **Not integration-tested** against an active FalkorDB daemon due to the inactive Docker service. The `GraphBackend` abstraction (`backend/app/services/graph_backend.py`), batch Cypher ingestion script (`scripts/ingest_falkordb.py`), and 20-account NetworkX parity suite were verified via unit tests with mock connection clients.

## 2. CSRF Protection Architecture
- **Mechanism**: Double-submit cookie with HMAC verification (`prism_csrf` cookie matched against `X-CSRF-Token` header).
- **Rationale**: The PRISM backend uses a stateless cookie architecture with server-side SQLite session validation. A double-submit HMAC approach avoids maintaining separate in-memory CSRF tokens across multi-worker Uvicorn processes or server restarts while preventing cross-origin state-mutating requests (SameSite=Lax, HttpOnly session cookie, non-HttpOnly CSRF cookie readable only by same-origin JavaScript).

## 3. Audit Ledgers & Verification Scope
- **Dual Ledgers**: Compliance decisions (`escalate`, `dismiss`, `re-evaluate`) and administrative user events are recorded in the primary `decisions` table with HMAC-SHA256 hash chaining. Grounded investigation assistant events and SAR draft verifications are recorded in a separate `assistant_audit` ledger table with its own independent HMAC-SHA256 hash chain (`head_hash` / `prev_hash`).
- **Verification Endpoint Scope**: The `/api/audit/verify` endpoint currently evaluates and verifies the primary `decisions` hash chain. It does **not** traverse the secondary `assistant_audit` ledger chain.

## 4. Runtime Python Environment Differences
- **Development Environment**: Local development and verification were conducted on Windows under **Python 3.14.6**.
- **Container Environment**: The production `Dockerfile` is based on `python:3.11-slim` (Debian Bookworm) to ensure binary wheel stability for CFFI and PyTorch/PyG libraries which have universal upstream pre-compiled wheel support on Python 3.11.

# PRISM Known Gaps and Operational Caveats

## 1. Containerization & Live Graph Database Status
- **Docker Daemon & Image Build**: Docker CLI (v29.7.2) is installed on the host system, but the Docker Desktop daemon service (`//./pipe/docker_engine`) is inactive. Consequently, the Docker image build and live multi-container orchestration were **not integration-tested** against a running Docker engine.
- **FalkorDB Live Integration**: **Not integration-tested** against an active FalkorDB daemon due to the inactive Docker service. The `GraphBackend` abstraction (`backend/app/services/graph_backend.py`), batch Cypher ingestion script (`scripts/ingest_falkordb.py`), and 20-account NetworkX parity suite were verified via unit tests with mock connection clients.

## 2. Session Security & CSRF Protection Architecture
- **Session Cookie Attributes**: The primary authentication token is stored in the `prism_session` cookie with explicit enterprise security attributes: `HttpOnly=True`, `SameSite=Strict`, `Path=/`, and `Max-Age=28800` (8 hours). In production environments (`PRISM_ENV=production`), `Secure=True` is enforced.
- **CSRF Protection**: State-mutating requests (POST, PUT, DELETE, PATCH) require an in-memory CSRF token transmitted via the `X-CSRF-Token` header. The token is issued upon successful authentication and held strictly in client memory, preventing cross-site request forgery without persisting tokens in client-accessible cookies.

## 3. Audit Ledgers & Verification Scope
- **Dual Ledgers**: Compliance decisions (`escalate`, `dismiss`, `re-evaluate`) and administrative user events are recorded in the primary `decisions` table with HMAC-SHA256 hash chaining. Grounded investigation assistant events and SAR draft verifications are recorded in a separate `assistant_audit` ledger table with its own independent HMAC-SHA256 hash chain (`head_hash` / `prev_hash`).
- **Verification Endpoint Scope**: The `/api/audit/verify` endpoint comprehensively traverses and cryptographically validates both chains (`decisions` and `assistant_audit`) from their respective genesis records to current head hashes, confirming total record counts and independent ledger validity (`is_valid`, `decisions_valid`, `assistant_valid`).

## 4. Runtime Python Environment Differences
- **Development Environment**: Local development and verification were conducted on Windows under **Python 3.14.6**.
- **Container Environment**: The production `Dockerfile` is based on `python:3.11-slim` (Debian Bookworm) to ensure binary wheel stability for CFFI and PyTorch/PyG libraries which have universal upstream pre-compiled wheel support on Python 3.11.

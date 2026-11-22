# PRISM Security Specification & Threat Model

**Document Version:** 1.0.0  
**Classification:** Financial Crime Surveillance & Compliance Infrastructure  
**Last Audited:** 2026-11-21  

---

## 1. Executive Security Summary

The Predictive Risk Intelligence & Suspicious Transaction Monitoring (PRISM) platform is engineered to satisfy bank-grade security and defensibility standards for Anti-Money Laundering (AML) and Counter-Terrorist Financing (CTF) operations. 

Security controls are layered across the entire transaction processing and analyst triage lifecycle:
- **Zero-Trust Identity**: Strong Argon2id password hashing, cryptographically random server-side sessions, and role-based access control.
- **Defensible Decision Integrity**: Cryptographic HMAC-SHA256 audit chaining for all triage decisions and generative assistant actions, preventing repudiation or undetected tampering across both primary decisions and assistant audit chains.
- **Grounding & Regulatory Guardrails**: Strict compliance safety filters prohibiting legal/adjudicative terms (`guilty`, `criminal`, `convicted`, `proven`) and mandating neutral disclaimers (`requires analyst review`).
- **Defensive API Hardening**: In-memory CSRF token validation via `X-CSRF-Token` headers, strict `prism_session` cookie flags (`HttpOnly=True`, `SameSite=Strict`, `Path=/`, `Max-Age=28800`), defensive response headers, and multi-tier rate limiting.

---

## 2. Threat Model (STRIDE Assessment)

| Threat Category | Primary Risk in AML Context | Implemented Mitigation | Verification Mechanism |
| :--- | :--- | :--- | :--- |
| **Spoofing** | Attacker impersonates a compliance analyst to close alerts or modify SAR filings. | Argon2id password verification, 64-character session tokens stored hashed in SQLite, constant-time dummy verification on user not found, account lockout after 5 failed attempts. | `tests/test_stage1_auth.py` |
| **Tampering** | Rogue actor or insider modifies audit logs or alters historical triage outcomes to conceal illicit money flows. | Tamper-evident HMAC-SHA256 audit chaining over decisions and assistant actions. Any modified record breaks the cryptographic chain from that entry to the genesis head hash. | `tests/test_stage1_auth.py`, `tests/test_stage4_assistant.py` |
| **Repudiation** | Analyst denies filing or altering a suspicious activity report narrative. | Every mutating decision records `analyst_id`, immutable timestamp, client IP, user agent, previous record hash, and HMAC signature in the audit ledger. | `backend/app/services/decision_service.py` |
| **Information Disclosure** | Unauthorized users access sensitive financial graph topology, PII, or unreleased GNN weights. | Role-based access control (`viewer`, `analyst`, `admin`). Sensitive endpoints reject unauthenticated or under-privileged requests with 401/403. Session cookies set with `HttpOnly` and `SameSite=Strict`. | `backend/app/api/dependencies.py` |
| **Denial of Service (DoS)** | Malicious or automated requests saturate TreeSHAP explanation or LLM narrative generation endpoints. | `SecurityHardeningMiddleware` limits request bursts per IP; `assistant_rate_limiter` strictly caps assistant queries to 10 requests per minute per authenticated user. | `backend/app/core/middleware.py`, `load_test.py` |
| **Elevation of Privilege** | `viewer` role executes SAR draft generation or provisions administrative accounts. | Strict FastAPI dependency injection (`require_role("admin")`, `require_role("analyst")`) evaluated at route execution time before handler invocation. | `backend/app/api/endpoints.py` |

---

## 3. Implemented Security Controls Matrix

| Control Identifier | Security Function | Implementation File | Verification Status |
| :--- | :--- | :--- | :--- |
| **SEC-AUTH-01** | Argon2id Credential Hashing | `backend/app/core/security.py` | VERIFIED (16/16 tests pass) |
| **SEC-AUTH-02** | Constant-Time Password Verification | `backend/app/core/security.py` | VERIFIED |
| **SEC-AUTH-03** | Server-Side Session Lifecycle & Invalidation | `backend/app/services/auth_service.py` | VERIFIED |
| **SEC-AUTH-04** | Brute-Force Protection & Account Lockout | `backend/app/services/auth_service.py` | VERIFIED (5 attempts / 15 min lock) |
| **SEC-AUTH-05** | Role-Based Access Control (RBAC) | `backend/app/api/dependencies.py` | VERIFIED (`viewer`, `analyst`, `admin`) |
| **SEC-CSRF-01** | In-Memory CSRF Token Validation (`X-CSRF-Token` header) | `backend/app/core/middleware.py` | VERIFIED (mutating requests checked) |
| **SEC-HDR-01** | Defensive HTTP Response Headers & Strict Cookie Flags (`HttpOnly=True`, `SameSite=Strict`, `Path=/`, `Max-Age=28800`) | `backend/app/core/middleware.py`, `backend/app/api/endpoints.py` | VERIFIED (CSP, HSTS, X-Frame-Options) |
| **SEC-AUD-01** | Dual-Chain HMAC-SHA256 Audit Verification (`decisions` + `assistant_audit`) | `backend/app/services/decision_service.py`, `backend/app/api/endpoints.py` | VERIFIED (`/api/audit/verify` checks both chains) |
| **SEC-AUD-02** | Assistant SAR Audit Chain (`assistant_audit` ledger) | `backend/app/services/decision_service.py` | VERIFIED (`assistant_audit` ledger verified) |
| **SEC-AI-01** | Legal Adjudication Term Prohibition | `backend/app/services/assistant_service.py` | VERIFIED (0 banned words enforced) |
| **SEC-AI-02** | Mandatory Review Caveat Enforcement | `backend/app/services/assistant_service.py` | VERIFIED ("requires analyst review") |
| **SEC-AI-03** | Citation & Grounding Identifier Validation | `backend/app/services/assistant_service.py` | VERIFIED (exact entity/alert/txn match) |
| **SEC-RAT-01** | Assistant Rate Limiting (10 req/min) | `backend/app/services/assistant_service.py` | VERIFIED (HTTP 429 on exceed) |
| **SEC-RAT-02** | Global Request Rate Limiter | `backend/app/core/middleware.py` | VERIFIED (Configurable via ENV) |

---

## 4. Configuration & Environment Variables

| Variable Name | Default Value | Description / Security Guidance |
| :--- | :--- | :--- |
| `PRISM_ENV` | `development` | Set to `production` in live environments to enforce secure cookie flags (`Secure=True`). |
| `PRISM_SECRET_KEY` | *(Ephemeral Dev Key)* | Secret key used to sign HMAC-SHA256 audit ledger entries. Must be set to a high-entropy secret (>= 256 bits) in production. |
| `PRISM_AUTH_DB_PATH` | `data/auth.db` | File path for the authentication and user credential database. Should have restricted OS permissions (`chmod 600`). |
| `PRISM_DB_PATH` | `data/decisions.db` | File path for the operational analyst decisions and tamper-evident audit ledger. |
| `PRISM_GLOBAL_RATE_LIMIT` | `300` | Global per-IP request rate limit per minute. |
| `PRISM_GRAPH_BACKEND` | `networkx` | Graph engine selection (`networkx` for local in-memory execution, `falkordb` for graph database). |
| `GEMINI_API_KEY` | *(None / Optional)* | Google Gemini API key for external LLM inference. When unset, PRISM uses deterministic grounded heuristic template generation. |

---

## 5. Automated Vulnerability Audits

### 5.1 Python Backend Dependencies (`pip-audit`)
An automated vulnerability scan of the Python environment was performed on **2026-11-21** using `pip-audit`:
```text
$ python -m pip_audit
No known vulnerabilities found
```
- **Execution Date:** 2026-11-21
- **Audited Packages:** All packages in `requirements.txt` and `requirements-full.txt` (FastAPI, Uvicorn, Pydantic, Pandas, PyArrow, NetworkX, Argon2-cffi, Scikit-Learn, PyTorch, PyG, XGBoost; 74 total).
- **Vulnerabilities Identified:** **0** (Finding count: 0)
- **Action Required:** None.

### 5.2 Frontend JavaScript Dependencies (`npm audit`)
An automated vulnerability scan of the frontend client was performed on **2026-11-21** using `npm audit`:
```text
$ cd frontend && npm.cmd audit
found 0 vulnerabilities
```
- **Execution Date:** 2026-11-21
- **Audited Packages:** React 19, Vite, Tailwind CSS 4, Lucide React, and associated build tools (132 total packages).
- **Vulnerabilities Identified:** **0** (Finding count: 0)
- **Action Required:** None.

---

## 6. Known Security Gaps & Operational Caveats

1. **Local Mode HTTP (No TLS)**:  
   Local and demonstration deployments bind over unencrypted HTTP (`http://127.0.0.1:8000`). Production deployments must be placed behind a reverse proxy (e.g., NGINX, Cloudflare, AWS ALB, Envoy) terminating TLS 1.3 with automated certificate renewal.
2. **Reverse Proxy & Client IP Lockout Caveat**:  
   Authentication lockout (5 failed attempts per 15 minutes) is tracked per client IP (`request.client.host`). In production deployments behind a reverse proxy, load balancer, or API gateway, `request.client.host` reflects the upstream proxy IP unless trusted-proxy headers are handled. Operators must configure trusted-proxy middleware (`ProxyHeadersMiddleware` or inspecting validated `X-Forwarded-For` from known proxy CIDRs); otherwise, multiple failed login attempts could trigger a 15-minute IP lockout on the shared proxy IP, denying access to legitimate analysts.
3. **Audit Ledger Tail-Truncation Caveat & External Anchoring**:  
   Internal HMAC-SHA256 chaining across both `decisions` and `assistant_audit` ledgers guarantees cryptographic detection if an adversary alters, injects, or reorders records within the stored sequence starting from genesis. However, internal verification alone cannot detect deletion of the most recent $k$ records (tail truncation) if an attacker rolls back the database file to an earlier internally-consistent state. To ensure full non-repudiation, production deployments must anchor the head hash (`head_hash`) externally—such as by streaming audit records to write-once-read-many (WORM) storage, a signed external ledger, or an append-only enterprise SIEM system (Splunk / Google Cloud Logging).
4. **Single-Node SQLite Persistence**:  
   Authentication credentials (`auth.db`) and decision logs (`decisions.db`) are stored in single-node SQLite databases using WAL mode. While suitable for high single-node throughput, multi-node horizontal scaling requires migrating state to an enterprise relational store (PostgreSQL / Google Cloud Spanner).
5. **No Multi-Factor Authentication (MFA) / SSO**:  
   PRISM currently supports local username/password authentication with Argon2id. Enterprise single sign-on (SAML 2.0 / OIDC) and hardware-backed MFA are deferred capabilities.
6. **In-Memory Rate Limiting**:  
   Rate limiting buckets are maintained in process memory with LRU eviction and periodic cleanup. Restarting the backend process resets client rate limits. Multi-worker or distributed deployments should configure a shared Redis token bucket.
7. **LLM Evidence Pack Third-Party Disclosure**:  
   When `GEMINI_API_KEY` is provided, PRISM transmits structured transaction evidence packs to the Google Gemini API over TLS. Although evidence packs contain anonymized account IDs and synthesized transaction metadata from the benchmark dataset, compliance officers must review data residency policies before enabling LLM inference on proprietary customer data.

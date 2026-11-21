# PRISM System Owner Security Verification Checklist

**Audience:** System Owners, Compliance Auditors, SecOps Engineers  
**Scope:** PRISM Surveillance & Decisioning Workstation  
**Purpose:** Concrete, copy-pasteable verification commands to validate operational security controls in a running deployment.

---

## 1. Unauthenticated Request Rejection (SEC-AUTH-05)

Verify that protected API endpoints immediately reject requests lacking a valid session cookie.

```powershell
# Should return HTTP 401 Unauthorized
curl.exe -i -s http://127.0.0.1:8000/api/summary | Select-String -Pattern "HTTP/|detail"

# Expected Output:
# HTTP/1.1 401 Unauthorized
# {"detail":"Authentication required"}
```

---

## 2. Role-Based Access Control - Viewer Forbidden (SEC-AUTH-05)

Verify that a `viewer` account cannot execute mutating actions, provision users, or generate SAR narratives.

```powershell
# 1. Login as viewer
$loginResp = curl.exe -s -c viewer_cookies.txt -X POST http://127.0.0.1:8000/api/auth/login `
  -H "Content-Type: application/json" `
  -d '{\"username\": \"viewer_demo\", \"password\": \"ViewerPassword123!\"}'

$csrf = ($loginResp | ConvertFrom-Json).csrf_token

# 2. Attempt to draft a SAR narrative (requires analyst or admin role)
curl.exe -i -s -b viewer_cookies.txt -X POST http://127.0.0.1:8000/api/incidents/INC-0001/assistant/sar-draft `
  -H "Content-Type: application/json" `
  -H "X-CSRF-Token: $csrf" | Select-String -Pattern "HTTP/|detail"

# Expected Output:
# HTTP/1.1 403 Forbidden
# {"detail":"Insufficient permissions for this action"}
```

---

## 3. Cross-Site Request Forgery (CSRF) Defense (SEC-CSRF-01)

Verify that mutating requests without a valid `X-CSRF-Token` header are rejected with HTTP 403.

```powershell
# Login as analyst
curl.exe -s -c analyst_cookies.txt -X POST http://127.0.0.1:8000/api/auth/login `
  -H "Content-Type: application/json" `
  -d '{\"username\": \"analyst_1\", \"password\": \"AnalystPassword123!\"}'

# Attempt POST decision without X-CSRF-Token header
curl.exe -i -s -b analyst_cookies.txt -X POST http://127.0.0.1:8000/api/alerts/ALERT_ML_00001/decision `
  -H "Content-Type: application/json" `
  -d '{\"action\": \"escalate\", \"rationale\": \"Testing CSRF rejection\"}' | Select-String -Pattern "HTTP/|detail"

# Expected Output:
# HTTP/1.1 403 Forbidden
# {"detail":"CSRF token missing or invalid"}
```

---

## 4. Account Lockout on Brute-Force (SEC-AUTH-04)

Verify that 5 consecutive failed login attempts trigger an automatic account lockout for 15 minutes.

```powershell
# Attempt 5 incorrect passwords
1..5 | ForEach-Object {
  curl.exe -s -X POST http://127.0.0.1:8000/api/auth/login `
    -H "Content-Type: application/json" `
    -d '{\"username\": \"analyst_1\", \"password\": \"WrongPassword!\"}'
}

# 6th attempt should return 423 Locked
curl.exe -i -s -X POST http://127.0.0.1:8000/api/auth/login `
  -H "Content-Type: application/json" `
  -d '{\"username\": \"analyst_1\", \"password\": \"AnalystPassword123!\"}' | Select-String -Pattern "HTTP/|detail"

# Expected Output:
# HTTP/1.1 423 Locked
# {"detail":"Account is temporarily locked due to multiple failed login attempts. Try again later."}
```

---

## 5. Defensive Security Response Headers (SEC-HDR-01)

Verify that defensive security headers (`Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`) are emitted on all HTTP responses.

```powershell
curl.exe -i -s http://127.0.0.1:8000/health | Select-String -Pattern "X-Frame-Options|X-Content-Type-Options|Content-Security-Policy|Referrer-Policy"

# Expected Output:
# X-Frame-Options: DENY
# X-Content-Type-Options: nosniff
# Referrer-Policy: strict-origin-when-cross-origin
# Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline';
```

---

## 6. Secure Cookie Attributes (SEC-AUTH-03)

Verify that authentication cookies are set with `HttpOnly` and `SameSite=Strict`.

```powershell
curl.exe -i -s -X POST http://127.0.0.1:8000/api/auth/login `
  -H "Content-Type: application/json" `
  -d '{\"username\": \"analyst_1\", \"password\": \"AnalystPassword123!\"}' | Select-String -Pattern "Set-Cookie"

# Expected Output:
# Set-Cookie: prism_session=...; HttpOnly; Path=/; SameSite=strict
```

---

## 7. Baseline Model & Scaler Artifact Integrity Hashes

Verify that none of the 7 core baseline machine learning artifacts have suffered unauthorized modification.

```powershell
cd PRISM
Get-FileHash @(
  "data/models/prism_best_model.pkl",
  "data/models/prism_best_model_metrics.json",
  "data/models/graphsage_best_model.pt",
  "data/models/graphsage_metrics.json",
  "data/models/graphsage_v2_best_model.pt",
  "data/models/graphsage_v2_metrics.json",
  "data/models/graphsage_v2_scaler.json"
) -Algorithm SHA256 | Format-Table -AutoSize

# Expected Exact Hashes:
# d4512bdfeff2fffab937e8f49cbf46bcee8b27fb91dff53fcb89a2b480ee2148  prism_best_model.pkl
# acaf123cb6c8c5fbcd74779f5d18cbcc07064ed23aa67b077ef6657b9a9021a0  prism_best_model_metrics.json
# 43034cf77c53c092897edaece2ae54c55ecbc5383f78268340b0bfac72300df5  graphsage_best_model.pt
# 20f34c760138d6937602f2771610b6060110fa795e41260aac920e229d21c6f2  graphsage_metrics.json
# f3ae2e1a6b1bf81874ef800785944922420752093381f7e5c2d63b8cce27029f  graphsage_v2_best_model.pt
# 8d5458b15fbedc462386ff7070b4695c087727c63ca5dc4c4527814b9d80f560  graphsage_v2_metrics.json
# 8402edb2ce6ee05c9b30da5708d0ded1ce05b1c0bfe89381a67fbaa2c54cc9ea  graphsage_v2_scaler.json
```

---

## 8. Log Grep for Plaintext Secrets & Credentials

Scan application logs to ensure no plaintext passwords, secret keys, or authentication tokens leak into log streams.

```powershell
cd PRISM
Get-ChildItem -Recurse -Include *.log,*.txt | Select-String -Pattern "password=|secret_key=|Bearer |prism_session="

# Expected Output:
# (Empty / No matches in application logs)
```

---

## 9. Tamper-Evident Audit Ledger Cryptographic Verification (SEC-AUD-01)

Execute the audit chain verification script to cryptographically validate the HMAC-SHA256 signature chain across all recorded analyst triage decisions.

```powershell
cd PRISM
python -c "
from backend.app.services.decision_service import DecisionService
ds = DecisionService('data/decisions.db')
valid, err = ds.verify_chain()
print(f'Audit Chain Integrity: Valid={valid}, Error={err}')
assert valid, f'Audit chain validation failed: {err}'
"

# Expected Output:
# Audit Chain Integrity: Valid=True, Error=None
```

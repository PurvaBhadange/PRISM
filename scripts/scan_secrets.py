import subprocess
import re
import sys
from pathlib import Path

ROOT = Path("c:/Users/purva/OneDrive/Desktop/PROJECTS/PRISM/PRISM")
tracked = subprocess.check_output(['git', 'ls-files'], cwd=ROOT).decode().splitlines()

suspicious_patterns = [
    (re.compile(r'BEGIN (?:RSA|OPENSSH|DSA|EC|PGP)? PRIVATE KEY', re.I), 'Private Key'),
    (re.compile(r'(?:api[_-]?key|secret[_-]?key|auth[_-]?token|access[_-]?token)\s*[:=]\s*["\'][A-Za-z0-9_\-.]{16,}["\']', re.I), 'Hardcoded Secret/Token'),
    (re.compile(r'password\s*[:=]\s*["\'][^"\']{8,}["\']', re.I), 'Hardcoded Password'),
    (re.compile(r'ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{82}', re.I), 'GitHub Token'),
    (re.compile(r'AIza[0-9A-Za-z-_]{35}', re.I), 'Google API Key'),
    (re.compile(r'sk-[a-zA-Z0-9]{32,}', re.I), 'OpenAI API Key'),
]

exempt_files = {
    'tests/conftest.py',
    'backend/app/core/common_passwords.py',
    'docs/SECURITY.md',
    '.env.example',
    'docs/API_REFERENCE.md',
    'backend/app/schemas.py',
    'docs/OWNER_SECURITY_CHECKLIST.md'
}

findings = []
for rel_path in tracked:
    if rel_path in exempt_files or rel_path.endswith(('.png', '.svg', '.lock', '.ico')):
        continue
    p = ROOT / rel_path
    if not p.is_file():
        continue
    try:
        content = p.read_text(encoding='utf-8', errors='ignore')
        for idx, line in enumerate(content.splitlines(), 1):
            if any(term in line for term in ['example', 'placeholder', 'dummy', 'CHANGEME', 'FIXME', 'TODO', 'test_suite_secret_key']):
                continue
            for pat, desc in suspicious_patterns:
                if pat.search(line):
                    findings.append((rel_path, idx, desc, line.strip()[:100]))
    except Exception as e:
        print(f"Error reading {rel_path}: {e}")

if findings:
    print(f"Found {len(findings)} potential secret patterns:")
    for f, idx, desc, snippet in findings:
        print(f"  {f}:{idx} [{desc}] -> {snippet}")
    sys.exit(1)
else:
    print("PASS: Zero hardcoded secrets, private keys, or API tokens detected across all tracked files.")
    sys.exit(0)

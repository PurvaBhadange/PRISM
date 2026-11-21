"""
PRISM Screenshot Automation
Captures clean, pixel-perfect screenshots for all pages touched in Stage 13:
- Dashboard (1440px and 390px)
- Alerts Queue (1440px and 390px)
- Alert Detail with Assistant Panel (1440px and 390px)
- Account Profile (1440px and 390px)
- Ego Graph (1440px and 390px)
- Audit Trail (1440px and 390px)
- Model Page (1440px and 390px)
- Login (1440px)
- Admin Users (1440px)
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

OUTPUT_DIR = ROOT_DIR / "docs/screenshots"

CHROME_PATH = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
if not CHROME_PATH.exists():
    CHROME_PATH = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")

BASE_URL = "http://127.0.0.1:8000"

TARGETS = [
    ("dashboard_1440", "/", "1440,900"),
    ("dashboard_390", "/", "390,844"),
    ("alerts_1440", "/alerts", "1440,900"),
    ("alerts_390", "/alerts", "390,844"),
    ("alert_detail_assistant_1440", "/alerts/ALERT_ML_00001", "1440,900"),
    ("alert_detail_assistant_390", "/alerts/ALERT_ML_00001", "390,844"),
    ("account_profile_1440", "/accounts/150240-812D22980", "1440,900"),
    ("account_profile_390", "/accounts/150240-812D22980", "390,844"),
    ("ego_graph_1440", "/accounts/150240-812D22980/graph", "1440,900"),
    ("ego_graph_390", "/accounts/150240-812D22980/graph", "390,844"),
    ("audit_1440", "/audit", "1440,900"),
    ("audit_390", "/audit", "390,844"),
    ("model_page_1440", "/model-card", "1440,900"),
    ("model_page_390", "/model-card", "390,844"),
    ("login_1440", "/login", "1440,900"),
    ("admin_users_1440", "/admin/users", "1440,900"),
]


def capture_screenshot(url: str, output_path: Path, window_size: str) -> bool:
    cmd = [
        str(CHROME_PATH),
        "--headless=new",
        f"--window-size={window_size}",
        "--hide-scrollbars",
        "--virtual-time-budget=6000",
        f"--screenshot={output_path.resolve()}",
        url,
    ]
    try:
        subprocess.run(cmd, capture_output=True, timeout=20)
        return output_path.exists() and output_path.stat().st_size > 0
    except Exception as e:
        print(f"Error capturing {output_path.name}: {e}", flush=True)
        return False


def wait_for_url(url: str, timeout_sec: int = 40) -> bool:
    start = time.time()
    while time.time() - start < timeout_sec:
        try:
            with urllib.request.urlopen(url, timeout=1) as resp:
                if resp.status in (200, 304):
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def main():
    print("=" * 70, flush=True)
    print("PRISM STAGE 13 AUTOMATED SCREENSHOT CAPTURE", flush=True)
    print(f"Output Directory: {OUTPUT_DIR}", flush=True)
    print(f"Browser Binary:   {CHROME_PATH}", flush=True)
    print("=" * 70, flush=True)

    # 1. Clear old screenshots
    if OUTPUT_DIR.exists():
        for f in OUTPUT_DIR.glob("*.png"):
            try:
                f.unlink()
            except Exception:
                pass
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Cleaned old screenshot artifacts.", flush=True)

    # 2. Setup temporary DBs
    temp_auth_db = ROOT_DIR / "data/screenshots_temp_auth.db"
    temp_screen_db = ROOT_DIR / "data/screenshots_temp_decisions.db"
    for p in [temp_auth_db, temp_screen_db]:
        if p.exists():
            try:
                p.unlink()
            except Exception:
                pass

    from backend.app.services.auth_service import AuthService
    auth_svc = AuthService(db_path=str(temp_auth_db))
    try:
        auth_svc.create_user("admin_user", "AdminPassword123!", role="admin")
        auth_svc.create_user("analyst_1", "AnalystPassword123!", role="analyst")
    except Exception:
        pass

    # 3. Start Unified Server on port 8000
    print("\n[1/2] Launching unified backend + SPA server on port 8000...", flush=True)
    b_env = os.environ.copy()
    b_env["PRISM_DB_PATH"] = str(temp_screen_db)
    b_env["PRISM_AUTH_DB_PATH"] = str(temp_auth_db)
    b_env["PRISM_SERVE_FRONTEND"] = "1"
    b_env["PRISM_DEMO_AUTO_AUTH"] = "1"

    py_bin = sys.executable

    backend_proc = subprocess.Popen(
        [py_bin, "-m", "uvicorn", "backend.app.main:app", "--port", "8000", "--host", "127.0.0.1"],
        cwd=str(ROOT_DIR),
        env=b_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        print("Waiting for server to become healthy...", flush=True)
        if not wait_for_url(f"{BASE_URL}/health", timeout_sec=40):
            print("Server failed to respond on /health within timeout.", flush=True)
            return
        print("  Server is healthy and serving static SPA.", flush=True)

        # 4. Capture Pages
        print("\n[2/2] Capturing required application screenshots...", flush=True)
        captured_count = 0
        for name, route, size in TARGETS:
            out_file = OUTPUT_DIR / f"{name}.png"
            full_url = f"{BASE_URL}{route}"
            success = capture_screenshot(full_url, out_file, size)
            status_str = "[OK]" if success else "[FAILED]"
            size_kb = out_file.stat().st_size / 1024 if out_file.exists() else 0
            print(f"  {status_str} {out_file.name:32s} ({size_kb:6.1f} KB) -> {route} ({size})", flush=True)
            if success:
                captured_count += 1

    finally:
        print("\nTerminating server...", flush=True)
        try:
            backend_proc.terminate()
            backend_proc.wait(timeout=3)
        except Exception:
            try:
                backend_proc.kill()
            except Exception:
                pass

        for p in [temp_auth_db, temp_screen_db]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass

    print("\n" + "=" * 70, flush=True)
    print(f"Captured {captured_count}/{len(TARGETS)} screenshots in: {OUTPUT_DIR}", flush=True)
    print("=" * 70, flush=True)


if __name__ == "__main__":
    main()

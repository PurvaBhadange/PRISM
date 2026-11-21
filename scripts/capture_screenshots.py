"""
PRISM Screenshot Automation
Launches the FastAPI backend and React frontend, waits for readiness,
and captures high-resolution screenshots at 1440px and 390px using installed Google Chrome.
Generates:
- login (both 1440px and 390px)
- admin users (1440px)
- alert detail with assistant panel (1440px)
- Model page experimental table (1440px)
- Audit page with head hash (1440px)
Saves into docs/screenshots/.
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
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CHROME_PATH = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
if not CHROME_PATH.exists():
    CHROME_PATH = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")

FRONTEND_URL = "http://localhost:5173"
BACKEND_URL = "http://127.0.0.1:8000"

TARGETS = [
    # Required Stage 5 screenshots
    ("login_1440", "/login", "1440,900"),
    ("login_390", "/login", "390,844"),
    ("admin_users_1440", "/admin/users", "1440,900"),
    ("alert_detail_assistant_1440", "/alerts/ALERT_ML_00001", "1440,900"),
    ("model_page_experimental_1440", "/model-card", "1440,900"),
    ("audit_page_head_hash_1440", "/audit", "1440,900"),

    # Baseline operational pages
    ("dashboard_1440", "/", "1440,900"),
    ("dashboard_390", "/", "390,844"),
    ("alerts_default_1440", "/alerts", "1440,900"),
    ("incidents_list_1440", "/incidents", "1440,900"),
    ("incident_detail_1440", "/incidents/INC-25610", "1440,900"),
    ("account_profile_1440", "/accounts/150240-812D22980", "1440,900"),
    ("ego_graph_1440", "/accounts/150240-812D22980/graph", "1440,900"),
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
        subprocess.run(cmd, capture_output=True, timeout=25)
        return output_path.exists() and output_path.stat().st_size > 0
    except Exception as e:
        print(f"Error capturing {output_path.name}: {e}")
        return False


def wait_for_url(url: str, timeout_sec: int = 25) -> bool:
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
    print("=" * 70)
    print("PRISM AUTOMATED SCREENSHOT CAPTURE SUITE")
    print(f"Output Directory: {OUTPUT_DIR}")
    print(f"Browser Binary:   {CHROME_PATH}")
    print("=" * 70)

    # Pre-provision demo users in auth db for auto-auth
    temp_auth_db = ROOT_DIR / "data/screenshots_temp_auth.db"
    temp_screen_db = ROOT_DIR / "data/screenshots_temp_decisions.db"
    from backend.app.services.auth_service import AuthService
    auth_svc = AuthService(db_path=str(temp_auth_db))
    try:
        auth_svc.create_user("admin_user", "AdminPassword123!", role="admin")
        auth_svc.create_user("analyst_1", "AnalystPassword123!", role="analyst")
        auth_svc.create_user("viewer_demo", "ViewerPassword123!", role="viewer")
    except Exception:
        pass

    # 1. Start Backend
    print("\n[1/3] Launching backend server on port 8000...")
    b_env = os.environ.copy()
    b_env["PRISM_DB_PATH"] = str(temp_screen_db)
    b_env["PRISM_AUTH_DB_PATH"] = str(temp_auth_db)
    b_env["PRISM_DEMO_AUTO_AUTH"] = "1"

    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--port", "8000"],
        cwd=str(ROOT_DIR),
        env=b_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 2. Start Frontend
    print("[2/3] Launching frontend Vite server on port 5173...")
    frontend_proc = subprocess.Popen(
        ["cmd", "/c", "npm.cmd", "run", "dev", "--", "--port", "5173"],
        cwd=str(ROOT_DIR / "frontend"),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        print("Waiting for servers to become ready...")
        if not wait_for_url(f"{BACKEND_URL}/health", timeout_sec=30):
            print("Backend failed to respond on /health within timeout.")
        else:
            print("  Backend is healthy.")

        if not wait_for_url(FRONTEND_URL, timeout_sec=25):
            print("Frontend failed to respond on port 5173 within timeout.")
        else:
            print("  Frontend is ready.")

        # 3. Capture Active Pages
        print("\n[3/3] Capturing required application screenshots...")
        captured_count = 0
        for name, route, size in TARGETS:
            out_file = OUTPUT_DIR / f"{name}.png"
            full_url = f"{FRONTEND_URL}{route}"
            success = capture_screenshot(full_url, out_file, size)
            status_str = "[OK]" if success else "[FAILED]"
            size_kb = out_file.stat().st_size / 1024 if out_file.exists() else 0
            print(f"  {status_str} {out_file.name} ({size_kb:.1f} KB) -> {route} ({size})")
            if success:
                captured_count += 1

    finally:
        print("\nTerminating background dev servers...")
        try:
            backend_proc.terminate()
            backend_proc.wait(timeout=3)
        except Exception:
            pass
        try:
            frontend_proc.terminate()
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(frontend_proc.pid)], capture_output=True)
        except Exception:
            pass

        # Clean up temporary screenshot databases
        for p in [temp_auth_db, temp_screen_db]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass

    print("\n" + "=" * 70)
    print(f"Screenshots successfully stored in: {OUTPUT_DIR}")
    print("=" * 70)


if __name__ == "__main__":
    main()

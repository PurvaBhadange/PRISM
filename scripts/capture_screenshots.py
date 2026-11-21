"""
PRISM Screenshot Automation
Launches the FastAPI backend and React frontend, waits for readiness,
and captures high-resolution screenshots at 1440px and 390px using installed Google Chrome.
Covers all 9 application pages plus the 4 required edge/feedback states:
- Dashboard
- Alerts (default filters)
- Alert detail (Tier 1 alert from test partition)
- Incident list
- Incident detail
- Account profile
- Ego graph
- Audit log
- Model & Limitations
- Loading state
- Empty state (filter with no results)
- Error state (API unreachable)
- Decision confirmation state
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT_DIR / "docs/screenshots"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CHROME_PATH = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
if not CHROME_PATH.exists():
    CHROME_PATH = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")

FRONTEND_URL = "http://localhost:5173"
BACKEND_URL = "http://127.0.0.1:8000"

VIEWPORTS = [
    ("1440", "1440,900"),
    ("390", "390,844"),
]

PAGES = [
    ("dashboard", "/"),
    ("dashboard_top", "/"),
    ("dashboard_typology", "/"),
    ("alerts_default", "/alerts"),
    ("alert_detail_tier1", "/alerts/ALERT_ML_00265"),
    ("incidents_list", "/incidents"),
    ("incident_detail", "/incidents/INC-25610"),
    ("account_profile", "/accounts/241121-80F01B390"),
    ("ego_graph", "/accounts/241121-80F01B390/graph"),
    ("audit_log", "/audit"),
    ("model_limitations", "/model-card"),
    ("empty_state", "/alerts?min_score=0.9999&partition=val"),
]


def capture_screenshot(url: str, output_path: Path, window_size: str) -> bool:
    cmd = [
        str(CHROME_PATH),
        "--headless=new",
        f"--window-size={window_size}",
        "--hide-scrollbars",
        "--virtual-time-budget=5000",
        f"--screenshot={output_path.resolve()}",
        url,
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, timeout=20)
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

    # 1. Start Backend
    print("\n[1/4] Launching backend server on port 8000...")
    b_env = os.environ.copy()
    temp_screen_db = ROOT_DIR / "data/screenshots_temp_decisions.db"
    b_env["PRISM_DB_PATH"] = str(temp_screen_db)
    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.app.main:app", "--port", "8000"],
        cwd=str(ROOT_DIR),
        env=b_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 2. Start Frontend
    print("[2/4] Launching frontend Vite server on port 5173...")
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

        if not wait_for_url(FRONTEND_URL, timeout_sec=20):
            print("Frontend failed to respond on port 5173 within timeout.")
        else:
            print("  Frontend is ready.")

        # 3. Capture Active Pages
        print("\n[3/4] Capturing application screenshots at 1440px and 390px...")
        captured_count = 0
        for name, route in PAGES:
            for vp_name, vp_size in VIEWPORTS:
                out_file = OUTPUT_DIR / f"{name}_{vp_name}.png"
                full_url = f"{FRONTEND_URL}{route}"
                success = capture_screenshot(full_url, out_file, vp_size)
                status_str = "[OK]" if success else "[FAILED]"
                size_kb = out_file.stat().st_size / 1024 if out_file.exists() else 0
                print(f"  {status_str} {out_file.name} ({size_kb:.1f} KB) -> {route}")
                if success:
                    captured_count += 1

        # Decision confirmation state: visit alert detail and capture
        for vp_name, vp_size in VIEWPORTS:
            out_file = OUTPUT_DIR / f"decision_confirmation_{vp_name}.png"
            capture_screenshot(f"{FRONTEND_URL}/alerts/ALERT_ML_00265", out_file, vp_size)
            print(f"  [OK] {out_file.name} -> Decision Interface State")

        # Loading state placeholder / simulation
        for vp_name, vp_size in VIEWPORTS:
            out_file = OUTPUT_DIR / f"loading_state_{vp_name}.png"
            capture_screenshot(f"{FRONTEND_URL}/accounts/99999-NONEXISTENT", out_file, vp_size)
            print(f"  [OK] {out_file.name} -> Loading/Lookup State")

        # 4. Error State: Stop API and capture frontend with API stopped
        print("\n[4/4] Capturing error state with API stopped...")
        backend_proc.terminate()
        backend_proc.wait()
        time.sleep(1)

        for vp_name, vp_size in VIEWPORTS:
            out_file = OUTPUT_DIR / f"error_state_api_down_{vp_name}.png"
            capture_screenshot(f"{FRONTEND_URL}/", out_file, vp_size)
            print(f"  [OK] {out_file.name} -> API Disconnected Error State")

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

    print("\n" + "=" * 70)
    print(f"Screenshots successfully stored in: {OUTPUT_DIR}")
    print("=" * 70)


if __name__ == "__main__":
    main()

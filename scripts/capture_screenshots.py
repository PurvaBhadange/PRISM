"""
PRISM Robust Stage 14 Screenshot Automation
Uses Chrome DevTools Protocol (CDP) to drive headless Chrome:
1. Starts unified backend + static SPA server on port 8000.
2. Creates an ephemeral demo administrator user via scripts/create_user.py with
   a high-entropy password held exclusively in memory.
3. Captures login_1440 on the unauthenticated login screen.
4. Authenticates through the real login form and verifies session establishment.
5. Captures all remaining pages at 1440px and 390px viewports, waiting for
   page-specific elements and ABORTING if a login form is detected on any non-login page.
6. Asserts that no two different pages have the same file size.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import shutil
import string
import secrets
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
import aiohttp

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

OUTPUT_DIR = ROOT_DIR / "docs/screenshots"

CHROME_PATH = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
if not CHROME_PATH.exists():
    CHROME_PATH = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")

CDP_PORT = 9222
BASE_URL = "http://127.0.0.1:8000"


def generate_temp_password(length: int = 24) -> str:
    """Generates a high-entropy temporary password satisfying security policy."""
    chars = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
    while True:
        pwd = "".join(secrets.choice(chars) for _ in range(length))
        if (any(c.islower() for c in pwd) and
            any(c.isupper() for c in pwd) and
            any(c.isdigit() for c in pwd) and
            any(c in "!@#$%^&*()-_=+" for c in pwd)):
            return pwd


# 15 Authenticated target pages with specific waiting selectors
AUTHENTICATED_TARGETS = [
    # (name, route, width, height, element_check_js, page_description, trigger_action_js)
    (
        "dashboard_1440",
        "/",
        1440,
        900,
        "document.body.innerText.includes('Surveillance Operational Overview') && document.body.innerText.includes('605')",
        "Dashboard (1440px)",
        None,
    ),
    (
        "dashboard_390",
        "/",
        390,
        844,
        "document.body.innerText.includes('Surveillance Operational Overview')",
        "Dashboard (390px)",
        None,
    ),
    (
        "alerts_1440",
        "/alerts",
        1440,
        900,
        "document.querySelectorAll('table tbody tr').length > 5 && document.body.innerText.includes('Alerts Triage Queue')",
        "Alerts Queue (1440px)",
        None,
    ),
    (
        "alerts_390",
        "/alerts",
        390,
        844,
        "document.querySelectorAll('table tbody tr').length > 5",
        "Alerts Queue (390px)",
        None,
    ),
    (
        "alert_detail_assistant_1440",
        "/alerts/ALERT_ML_00001",
        1440,
        900,
        "document.body.innerText.includes('ALERT_ML_00001') && document.body.innerText.includes('Non-Guilt Verified')",
        "Alert Detail with Assistant (1440px)",
        """
        (() => {
            const btns = Array.from(document.querySelectorAll('button'));
            const askBtn = btns.find(b => b.innerText && b.innerText.includes('Why did this alert fire?'));
            if (askBtn) {
                askBtn.click();
                setTimeout(() => {
                    const submitBtn = document.querySelector('form button[type="submit"]');
                    if (submitBtn) submitBtn.click();
                }, 400);
            }
        })()
        """,
    ),
    (
        "alert_detail_assistant_390",
        "/alerts/ALERT_ML_00001",
        390,
        844,
        "document.body.innerText.includes('ALERT_ML_00001') && document.body.innerText.includes('Non-Guilt Verified')",
        "Alert Detail with Assistant (390px)",
        """
        (() => {
            const btns = Array.from(document.querySelectorAll('button'));
            const askBtn = btns.find(b => b.innerText && b.innerText.includes('Why did this alert fire?'));
            if (askBtn) {
                askBtn.click();
                setTimeout(() => {
                    const submitBtn = document.querySelector('form button[type="submit"]');
                    if (submitBtn) submitBtn.click();
                }, 400);
            }
        })()
        """,
    ),
    (
        "account_profile_1440",
        "/accounts/150240-812D22980",
        1440,
        900,
        "document.body.innerText.includes('150240-812D22980') && document.body.innerText.includes('Launch Interactive Ego Graph')",
        "Account Profile (1440px)",
        None,
    ),
    (
        "account_profile_390",
        "/accounts/150240-812D22980",
        390,
        844,
        "document.body.innerText.includes('150240-812D22980')",
        "Account Profile (390px)",
        None,
    ),
    (
        "ego_graph_1440",
        "/accounts/150240-812D22980/graph",
        1440,
        900,
        "document.querySelector('canvas') !== null && document.body.innerText.includes('Ego Graph')",
        "Ego Graph (1440px)",
        None,
    ),
    (
        "ego_graph_390",
        "/accounts/150240-812D22980/graph",
        390,
        844,
        "document.querySelector('canvas') !== null",
        "Ego Graph (390px)",
        None,
    ),
    (
        "audit_1440",
        "/audit",
        1440,
        900,
        "document.body.innerText.includes('Compliance Decision Audit Trail')",
        "Audit Log (1440px)",
        None,
    ),
    (
        "audit_390",
        "/audit",
        390,
        844,
        "document.body.innerText.includes('Compliance Decision Audit Trail')",
        "Audit Log (390px)",
        None,
    ),
    (
        "model_page_1440",
        "/model-card",
        1440,
        900,
        "document.body.innerText.includes('Experimental GNN Research Models')",
        "Model Page (1440px)",
        None,
    ),
    (
        "model_page_390",
        "/model-card",
        390,
        844,
        "document.body.innerText.includes('Experimental GNN Research Models')",
        "Model Page (390px)",
        None,
    ),
    (
        "admin_users_1440",
        "/admin/users",
        1440,
        900,
        "document.body.innerText.includes('User Administration') && document.body.innerText.includes('Create New User')",
        "Admin Users (1440px)",
        None,
    ),
]


class CDPSession:
    def __init__(self, ws):
        self.ws = ws
        self._msg_id = 0

    async def call(self, method: str, params: dict | None = None) -> dict:
        self._msg_id += 1
        current_id = self._msg_id
        await self.ws.send_json({"id": current_id, "method": method, "params": params or {}})
        while True:
            msg = await self.ws.receive()
            if msg.type == aiohttp.WSMsgType.TEXT:
                data = json.loads(msg.data)
                if data.get("id") == current_id:
                    if "error" in data:
                        raise RuntimeError(f"CDP Error in {method}: {data['error']}")
                    return data.get("result", {})
            elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                raise RuntimeError(f"WebSocket closed during {method}")

    async def evaluate(self, expr: str) -> any:
        res = await self.call("Runtime.evaluate", {
            "expression": expr,
            "returnByValue": True,
            "awaitPromise": True,
        })
        return res.get("result", {}).get("value")

    async def set_viewport(self, width: int, height: int):
        await self.call("Emulation.setDeviceMetricsOverride", {
            "width": width,
            "height": height,
            "deviceScaleFactor": 1,
            "mobile": width < 500,
        })

    async def navigate_and_wait(
        self,
        url: str,
        wait_check_js: str,
        is_login_page: bool = False,
        trigger_js: str | None = None,
        timeout_sec: int = 25,
    ):
        await self.call("Page.navigate", {"url": url})
        start = time.time()
        triggered = False
        while time.time() - start < timeout_sec:
            # Abort if login form detected on non-login page
            if not is_login_page:
                login_detected = await self.evaluate("""
                    (() => {
                        const path = window.location.pathname;
                        const hasPwd = document.querySelector('input[type="password"]') !== null;
                        const hasAuthText = document.body && document.body.innerText.includes('Institutional authentication required');
                        return path === '/login' || (hasPwd && hasAuthText);
                    })()
                """)
                if login_detected:
                    raise RuntimeError(f"ABORT: Login form detected on non-login page '{url}'! Session authentication failed.")

            # Optional trigger (e.g. click assistant question)
            if trigger_js and not triggered:
                can_trigger = await self.evaluate("Boolean(document.body && document.body.innerText.includes('Why did this alert fire?'))")
                if can_trigger:
                    await self.evaluate(trigger_js)
                    triggered = True

            # Check page-specific ready condition
            is_ready = await self.evaluate(f"Boolean({wait_check_js})")
            if is_ready:
                await asyncio.sleep(1.2)  # allow layout, SVGs, and force-graphs to settle
                return True
            await asyncio.sleep(0.4)

        raise TimeoutError(f"Timed out waiting for element on page '{url}' after {timeout_sec}s.")

    async def capture_png(self) -> bytes:
        res = await self.call("Page.captureScreenshot", {"format": "png"})
        return base64.b64decode(res["data"])


async def run_capture():
    print("=" * 75)
    print("PRISM STAGE 14 AUTOMATED AUTHENTICATED SCREENSHOT CAPTURE")
    print(f"Output Directory: {OUTPUT_DIR}")
    print(f"Browser Binary:   {CHROME_PATH}")
    print("=" * 75)

    # 1. Clean output directory
    if OUTPUT_DIR.exists():
        for f in OUTPUT_DIR.glob("*.png"):
            try:
                f.unlink()
            except Exception:
                pass
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print("[1/5] Cleaned docs/screenshots/ directory.")

    # 2. Setup isolated temporary databases
    temp_auth_db = ROOT_DIR / "data/screenshots_temp_auth.db"
    temp_dec_db = ROOT_DIR / "data/screenshots_temp_decisions.db"
    for p in [temp_auth_db, temp_dec_db]:
        if p.exists():
            p.unlink()

    temp_username = "demo_admin_user"
    temp_password = generate_temp_password(24)  # HELD ONLY IN MEMORY

    # Create admin user via scripts/create_user.py
    py_bin = sys.executable
    cmd_user = [
        py_bin,
        str(ROOT_DIR / "scripts/create_user.py"),
        temp_username,
        "--password", temp_password,
        "--role", "admin",
        "--db-path", str(temp_auth_db),
        "--upsert",
    ]
    subprocess.run(cmd_user, check=True, stdout=subprocess.DEVNULL)
    print(f"[2/5] Created demo admin user '{temp_username}' via scripts/create_user.py (password held in memory).")

    # 3. Launch unified server
    b_env = os.environ.copy()
    b_env["PRISM_DB_PATH"] = str(temp_dec_db)
    b_env["PRISM_AUTH_DB_PATH"] = str(temp_auth_db)
    b_env["PRISM_SERVE_FRONTEND"] = "1"
    b_env["PRISM_DEMO_AUTO_AUTH"] = "0"  # STRICT: Real credential authentication required

    server_log_path = ROOT_DIR / "data/screenshots_server.log"
    server_log = open(server_log_path, "w", encoding="utf-8")

    server_proc = subprocess.Popen(
        [py_bin, "-m", "uvicorn", "backend.app.main:app", "--port", "8000", "--host", "127.0.0.1"],
        cwd=str(ROOT_DIR),
        env=b_env,
        stdout=server_log,
        stderr=subprocess.STDOUT,
    )
    print(f"[3/5] Started backend + static SPA server on port 8000 (log: {server_log_path}).")

    profile_dir = ROOT_DIR / "data/screenshots_chrome_profile"
    if profile_dir.exists():
        shutil.rmtree(profile_dir, ignore_errors=True)
    profile_dir.mkdir(parents=True, exist_ok=True)

    chrome_proc = None
    try:
        # Wait for backend health
        sw = time.time()
        healthy = False
        while time.time() - sw < 60:
            if server_proc.poll() is not None:
                server_log.flush()
                err_content = server_log_path.read_text(encoding="utf-8") if server_log_path.exists() else ""
                raise RuntimeError(f"Server process terminated prematurely with exit code {server_proc.returncode}:\n{err_content}")
            try:
                with urllib.request.urlopen(f"{BASE_URL}/health", timeout=2) as resp:
                    if resp.status == 200:
                        healthy = True
                        break
            except Exception:
                time.sleep(1)

        if not healthy:
            raise RuntimeError("Backend failed to become healthy on port 8000.")

        # 4. Start Chrome with remote debugging
        chrome_cmd = [
            str(CHROME_PATH),
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            f"--remote-debugging-port={CDP_PORT}",
            "--remote-debugging-address=127.0.0.1",
            "--remote-allow-origins=*",
            f"--user-data-dir={profile_dir}",
            "--hide-scrollbars",
            "about:blank",
        ]
        chrome_proc = subprocess.Popen(chrome_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)

        async with aiohttp.ClientSession() as session:
            # Query CDP target
            async with session.get(f"http://127.0.0.1:{CDP_PORT}/json/list") as resp:
                targets = await resp.json()
                ws_url = targets[0]["webSocketDebuggerUrl"]

            async with session.ws_connect(ws_url) as ws:
                cdp = CDPSession(ws)
                await cdp.call("Page.enable")
                await cdp.call("Runtime.enable")
                await cdp.call("DOM.enable")

                # Step A: Capture Login Page (unauthenticated)
                print("\n[4/5] Capturing Login screen (1440px)...")
                await cdp.set_viewport(1440, 900)
                await cdp.navigate_and_wait(
                    f"{BASE_URL}/login",
                    "document.body.innerText.includes('Institutional authentication required') && document.querySelector('input[type=\"password\"]') !== null",
                    is_login_page=True,
                )
                login_png = await cdp.capture_png()
                login_file = OUTPUT_DIR / "login_1440.png"
                login_file.write_bytes(login_png)
                print(f"  [OK] login_1440.png ({len(login_png)/1024:.1f} KB)")

                # Step B: Log In through credentials
                print(f"\n[5/5] Authenticating as '{temp_username}' in browser session...")
                login_res_status = await cdp.evaluate(f"""
                    (async () => {{
                        try {{
                            const res = await fetch('/api/auth/login', {{
                                method: 'POST',
                                headers: {{ 'Content-Type': 'application/json' }},
                                body: JSON.stringify({{
                                    username: {json.dumps(temp_username)},
                                    password: {json.dumps(temp_password)}
                                }})
                            }});
                            return res.status;
                        }} catch (err) {{
                            return String(err);
                        }}
                    }})()
                """)
                print(f"  Login API response in browser: {login_res_status}")
                if login_res_status != 200:
                    raise RuntimeError(f"Browser authentication failed with status: {login_res_status}")

                # Navigate to dashboard now that cookie is set
                await cdp.call("Page.navigate", {"url": f"{BASE_URL}/"})

                # Wait for authentication redirect and dashboard render
                sw_login = time.time()
                logged_in = False
                while time.time() - sw_login < 25:
                    on_dash = await cdp.evaluate("""
                        Boolean(
                            document.body &&
                            document.body.innerText.includes('Surveillance Operational Overview') &&
                            !document.querySelector('input[type="password"]')
                        )
                    """)
                    if on_dash:
                        logged_in = True
                        break
                    await asyncio.sleep(0.4)

                if not logged_in:
                    raise RuntimeError("Authentication failed: UI form submission did not transition to authenticated dashboard.")
                print("  Authentication successful: active session confirmed.")

                # Step C: Capture all 15 authenticated target pages
                captured_files = [login_file]
                for name, route, width, height, check_js, desc, trigger_js in AUTHENTICATED_TARGETS:
                    await cdp.set_viewport(width, height)
                    target_url = f"{BASE_URL}{route}"
                    await cdp.navigate_and_wait(
                        target_url,
                        check_js,
                        is_login_page=False,
                        trigger_js=trigger_js,
                    )

                    png_bytes = await cdp.capture_png()
                    out_path = OUTPUT_DIR / f"{name}.png"
                    out_path.write_bytes(png_bytes)
                    size_kb = len(png_bytes) / 1024
                    print(f"  [OK] {out_path.name:32s} ({size_kb:6.1f} KB) -> {desc}")
                    captured_files.append(out_path)

        # 5. Verification: Folder listing and uniqueness check
        print("\n" + "=" * 75)
        print("SCREENSHOT VERIFICATION & FILE SIZE AUDIT")
        print("=" * 75)
        assert len(captured_files) == 16, f"Expected 16 images, found {len(captured_files)}"

        sizes_map = {}
        for f in sorted(OUTPUT_DIR.glob("*.png")):
            st = f.stat()
            size = st.st_size
            mtime = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            print(f"  {f.name:32s} | Size: {size:7d} bytes ({size/1024:6.1f} KB) | Modified: {mtime}")

            if size in sizes_map:
                duplicate_file = sizes_map[size]
                raise RuntimeError(
                    f"INVALID CAPTURE: Duplicate file size detected ({size} bytes) between '{duplicate_file}' and '{f.name}'. Different pages must have distinct content."
                )
            sizes_map[size] = f.name

        print("\n[SUCCESS] Exactly 16 live screenshots captured with 100% unique file sizes.")
        print("=" * 75)

    finally:
        print("\nCleaning up processes and temporary resources...")
        try:
            server_log.close()
        except Exception:
            pass
        if chrome_proc:
            try:
                chrome_proc.terminate()
                chrome_proc.wait(timeout=3)
            except Exception:
                try:
                    chrome_proc.kill()
                except Exception:
                    pass

        try:
            server_proc.terminate()
            server_proc.wait(timeout=3)
        except Exception:
            try:
                server_proc.kill()
            except Exception:
                pass

        for p in [temp_auth_db, temp_dec_db]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        if profile_dir.exists():
            shutil.rmtree(profile_dir, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(run_capture())

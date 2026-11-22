"""
PRISM End-to-End Headless Browser Test (Chrome DevTools Protocol)
Executes complete analyst and viewer triage verification:
1. Analyst logs in with random per-run credentials
2. Opens an alert -> generates explanation -> marks reviewed -> verifies audit row
3. Opens an incident -> generates SAR draft -> submits each of 3 decision actions (all succeed)
4. Viewer logs in -> verifies assistant panel hidden and decision controls disabled
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import string
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import aiohttp

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

CHROME_PATH = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
if not CHROME_PATH.exists():
    CHROME_PATH = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")

def find_free_port() -> int:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def generate_secure_password(length: int = 24) -> str:
    chars = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
    while True:
        first = secrets.choice(string.ascii_letters)
        pwd = first + "".join(secrets.choice(chars) for _ in range(length - 1))
        if (any(c.islower() for c in pwd) and
            any(c.isupper() for c in pwd) and
            any(c.isdigit() for c in pwd) and
            any(c in "!@#$%^&*()-_=+" for c in pwd)):
            return pwd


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
        try:
            res = await self.call("Runtime.evaluate", {
                "expression": expr,
                "returnByValue": True,
                "awaitPromise": True,
            })
            return res.get("result", {}).get("value")
        except Exception:
            return None

    async def set_viewport(self, width: int = 1440, height: int = 900):
        await self.call("Emulation.setDeviceMetricsOverride", {
            "width": width,
            "height": height,
            "deviceScaleFactor": 1,
            "mobile": False,
        })

    async def wait_for(self, wait_expr: str, timeout_sec: int = 30):
        start = time.time()
        while time.time() - start < timeout_sec:
            val = await self.evaluate(wait_expr)
            if val:
                return True
            await asyncio.sleep(0.4)
        raise TimeoutError(f"Timeout waiting for expression: {wait_expr}")

    async def navigate_and_wait(self, url: str, wait_expr: str, timeout_sec: int = 30):
        print(f"  Navigating to {url}...", flush=True)
        await self.call("Page.navigate", {"url": url})
        start = time.time()
        while time.time() - start < timeout_sec:
            val = await self.evaluate(wait_expr)
            if val:
                print(f"  Condition met on {url}!", flush=True)
                return True
            await asyncio.sleep(0.4)
        raise TimeoutError(f"Timeout waiting for expression: {wait_expr} on {url}")


async def run_browser_e2e() -> None:
    print("=" * 70)
    print("PRISM BROWSER END-TO-END GATE TEST (CHROME DEVTOOLS PROTOCOL)")
    print("=" * 70)

    temp_dir = Path(tempfile.mkdtemp(prefix="prism_e2e_"))
    temp_auth_db = temp_dir / "e2e_auth.db"
    temp_dec_db = temp_dir / "e2e_decisions.db"
    profile_dir = temp_dir / "chrome_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)

    py_bin = str(ROOT_DIR / ".venv/Scripts/python.exe") if (ROOT_DIR / ".venv/Scripts/python.exe").exists() else "python"

    analyst_user = "e2e_analyst_" + secrets.token_hex(4)
    analyst_pwd = generate_secure_password()
    viewer_user = "e2e_viewer_" + secrets.token_hex(4)
    viewer_pwd = generate_secure_password()

    test_port = find_free_port()
    cdp_port = find_free_port()
    base_url = f"http://127.0.0.1:{test_port}"

    # Pre-provision users in isolated test database
    for u, p, r in [(analyst_user, analyst_pwd, "analyst"), (viewer_user, viewer_pwd, "viewer")]:
        subprocess.run(
            [py_bin, str(ROOT_DIR / "scripts/create_user.py"), u, f"--password={p}", "--role", r, "--db-path", str(temp_auth_db)],
            check=True,
            stdout=subprocess.DEVNULL,
        )
    print(f"Created isolated test users: {analyst_user} (analyst), {viewer_user} (viewer) [Ports: app={test_port}, cdp={cdp_port}]", flush=True)

    # Launch isolated backend on dynamic port
    b_env = os.environ.copy()
    b_env["PRISM_DB_PATH"] = str(temp_dec_db)
    b_env["PRISM_AUTH_DB_PATH"] = str(temp_auth_db)
    b_env["PRISM_SERVE_FRONTEND"] = "1"
    b_env["PRISM_COOKIE_SECURE"] = "0"
    b_env["PRISM_ENV"] = "test"

    server_log_file = open(temp_dir / "server.log", "w", encoding="utf-8")
    server_proc = subprocess.Popen(
        [py_bin, "-m", "uvicorn", "backend.app.main:app", "--port", str(test_port), "--host", "127.0.0.1"],
        cwd=str(ROOT_DIR),
        env=b_env,
        stdout=server_log_file,
        stderr=subprocess.STDOUT,
    )

    chrome_proc = None
    try:
        # Wait for backend health
        import urllib.request
        healthy = False
        for _ in range(60):
            try:
                with urllib.request.urlopen(f"{base_url}/health", timeout=1) as resp:
                    if resp.status == 200:
                        healthy = True
                        break
            except Exception:
                time.sleep(0.5)

        if not healthy:
            server_log_file.flush()
            if (temp_dir / "server.log").exists():
                print("Server Log:", (temp_dir / "server.log").read_text(encoding="utf-8"))
            raise RuntimeError(f"Backend failed to become healthy on port {test_port}")
        print(f"Isolated backend healthy on port {test_port}", flush=True)

        # Start headless Chrome
        chrome_cmd = [
            str(CHROME_PATH),
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-extensions",
            "--disable-default-apps",
            f"--remote-debugging-port={cdp_port}",
            "--remote-debugging-address=127.0.0.1",
            "--remote-allow-origins=*",
            f"--user-data-dir={profile_dir}",
            "--hide-scrollbars",
            "about:blank",
        ]
        chrome_proc = subprocess.Popen(chrome_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        
        # Wait for Chrome CDP endpoint to be ready
        import socket
        ws_url = None
        for _ in range(30):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json/list", timeout=1) as resp:
                    targets = json.loads(resp.read().decode("utf-8"))
                    if targets:
                        page_target = next((t for t in targets if t.get("type") == "page"), targets[0])
                        ws_url = page_target.get("webSocketDebuggerUrl")
                        if ws_url:
                            break
            except Exception:
                time.sleep(0.5)

        if not ws_url:
            raise RuntimeError(f"Chrome CDP failed to become ready on port {cdp_port}")
        print(f"Connected to Chrome CDP at {ws_url}", flush=True)

        connector = aiohttp.TCPConnector(family=socket.AF_INET)
        async with aiohttp.ClientSession(connector=connector) as http_sess:
            async with http_sess.ws_connect(ws_url) as ws:
                cdp = CDPSession(ws)
                await cdp.call("Page.enable")
                await cdp.call("Runtime.enable")
                await cdp.call("DOM.enable")
                await cdp.set_viewport(1440, 900)

                # -----------------------------------------------------------
                # STEP 1: Analyst Logs In
                # -----------------------------------------------------------
                print("\n[Step 1] Analyst login via browser UI...", flush=True)
                await cdp.navigate_and_wait(f"{base_url}/login", "document.querySelector('input[type=\"password\"]') !== null")
                login_code = f"""
                    (async () => {{
                        const res = await fetch('/api/auth/login', {{
                            method: 'POST',
                            headers: {{ 'Content-Type': 'application/json' }},
                            body: JSON.stringify({{ username: {json.dumps(analyst_user)}, password: {json.dumps(analyst_pwd)} }})
                        }});
                        if (res.ok) {{
                            const data = await res.json();
                            window.localStorage.setItem('prism_user', JSON.stringify(data.user));
                            window.localStorage.setItem('prism_csrf', data.csrf_token);
                            return true;
                        }}
                        return false;
                    }})();
                """
                login_success = await cdp.evaluate(login_code)
                assert login_success is True, "Analyst login API returned non-OK status"

                # Navigate to dashboard and verify authenticated state
                await cdp.navigate_and_wait(f"{base_url}/", "document.body.innerText.includes('Surveillance Operational Overview')")
                print("  Analyst authentication verified on dashboard.", flush=True)

                # -----------------------------------------------------------
                # STEP 2: Alert Page -> Generate Explanation & Mark Reviewed
                # -----------------------------------------------------------
                print("\n[Step 2] Opening Alert detail page and testing Assistant...", flush=True)
                await cdp.navigate_and_wait(
                    f"{base_url}/alerts/ALERT_ML_00001",
                    "document.body.innerText.includes('ALERT_ML_00001') && document.body.innerText.includes('Grounded Alert Assistant')",
                )

                # Click suggested query and submit
                ask_js = """
                    (async () => {
                        const btns = Array.from(document.querySelectorAll('button'));
                        const btn = btns.find(b => b.innerText.includes('Why did this alert fire?'));
                        if (btn) btn.click();
                        await new Promise(r => setTimeout(r, 100));
                        const submit = btns.find(b => b.innerText.includes('Submit Query'));
                        if (submit) submit.click();
                        return true;
                    })();
                """
                await cdp.evaluate(ask_js)

                # Wait for explanation narrative to render
                wait_explanation_js = """
                    document.body.innerText.includes('Non-Guilt Verified') &&
                    document.body.innerText.includes('SHA-256:')
                """
                await cdp.wait_for(wait_explanation_js, timeout_sec=25)
                explanation_text = await cdp.evaluate("document.querySelector('div.whitespace-pre-wrap')?.innerText || ''")
                assert len(explanation_text.strip()) > 20, "Alert assistant explanation text was empty!"
                print(f"  Explanation successfully generated ({len(explanation_text)} chars).", flush=True)

                # Mark alert reviewed
                review_js = """
                    (async () => {
                        const btns = Array.from(document.querySelectorAll('button'));
                        const btn = btns.find(b => b.innerText.includes('Verify Draft'));
                        if (btn) { btn.click(); return true; }
                        return false;
                    })();
                """
                await cdp.evaluate(review_js)
                await asyncio.sleep(1)

                # Assert verified badge rendered
                is_verified = await cdp.evaluate("document.body.innerText.includes('Verified and Chained')")
                assert is_verified is True, "Expected 'Verified and Chained' sign-off in UI"
                print("  Alert assistant explanation successfully verified and chained.", flush=True)

                # Verify assistant_audit row in SQLite
                import sqlite3
                conn = sqlite3.connect(str(temp_dec_db))
                cur = conn.cursor()
                cur.execute("SELECT COUNT(*) FROM assistant_audit WHERE target_id = 'ALERT_ML_00001'")
                alert_audit_cnt = cur.fetchone()[0]
                conn.close()
                assert alert_audit_cnt >= 1, "No assistant_audit row found for ALERT_ML_00001!"
                print(f"  Verified database: assistant_audit has {alert_audit_cnt} records for this alert.", flush=True)

                # -----------------------------------------------------------
                # STEP 3: Incident Page -> Generate SAR Draft & Submit 3 Decisions
                # -----------------------------------------------------------
                print("\n[Step 3] Opening Incident page, testing SAR draft and decision actions...", flush=True)
                await cdp.navigate_and_wait(
                    f"{base_url}/incidents/INC-0001",
                    "document.body.innerText.includes('INC-0001') && document.body.innerText.includes('Suspicious Activity Report Draft')",
                )

                # Trigger SAR draft generation
                ask_sar_js = """
                    (async () => {
                        const btns = Array.from(document.querySelectorAll('button'));
                        const btn = btns.find(b => b.innerText.includes('Draft a suspicious activity report'));
                        if (btn) btn.click();
                        await new Promise(r => setTimeout(r, 100));
                        const submit = btns.find(b => b.innerText.includes('Submit Query'));
                        if (submit) submit.click();
                        return true;
                    })();
                """
                await cdp.evaluate(ask_sar_js)
                await cdp.wait_for(wait_explanation_js, timeout_sec=25)

                sar_text = await cdp.evaluate("document.querySelector('div.whitespace-pre-wrap')?.innerText || ''")
                assert len(sar_text.strip()) > 30, "Incident SAR narrative text was empty!"
                print(f"  SAR narrative successfully drafted ({len(sar_text)} chars).", flush=True)

                # Submit each of the 3 decision actions: escalate, dismiss, needs-info
                for action in ["escalate", "dismiss", "needs-info"]:
                    decision_js = f"""
                        (async () => {{
                            const btns = Array.from(document.querySelectorAll('button'));
                            const actionBtn = btns.find(b => b.innerText.toLowerCase().includes('{action}'.replace('-', ' ')));
                            if (actionBtn) actionBtn.click();
                            const txt = document.querySelector('textarea');
                            if (txt) {{
                                const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
                                setter.call(txt, 'E2E browser verification rationale for action: {action}');
                                txt.dispatchEvent(new Event('input', {{ bubbles: true }}));
                                txt.dispatchEvent(new Event('change', {{ bubbles: true }}));
                            }}
                            await new Promise(r => setTimeout(r, 200));
                            const submitBtn = btns.find(b => b.innerText.includes('Disposition') && (b.innerText.includes('Commit') || b.innerText.includes('Log')));
                            if (submitBtn) {{
                                submitBtn.click();
                                return true;
                            }}
                            return false;
                        }})();
                    """
                    await cdp.evaluate(decision_js)
                    await asyncio.sleep(1.2)
                    success_logged = await cdp.evaluate("document.body.innerText.includes('disposition logged and chained')")
                    assert success_logged is True, f"Decision action '{action}' failed to submit or confirm!"
                    print(f"  Decision action '{action}' successfully logged and chained.", flush=True)

                # Verify 3 decision rows in SQLite
                conn = sqlite3.connect(str(temp_dec_db))
                cur = conn.cursor()
                cur.execute("SELECT COUNT(*) FROM decisions WHERE incident_id = 'INC-0001'")
                dec_cnt = cur.fetchone()[0]
                conn.close()
                assert dec_cnt == 3, f"Expected 3 decision records, found {dec_cnt}"
                print(f"  Verified database: decisions table has {dec_cnt} chained records.", flush=True)

                # -----------------------------------------------------------
                # STEP 4: Viewer Role Permissions Check
                # -----------------------------------------------------------
                print("\n[Step 4] Logging in as Viewer role to assert controls are disabled/hidden...", flush=True)
                # Log out analyst
                await cdp.evaluate("window.localStorage.clear();")
                # Log in viewer
                viewer_login_code = f"""
                    (async () => {{
                        const res = await fetch('/api/auth/login', {{
                            method: 'POST',
                            headers: {{ 'Content-Type': 'application/json' }},
                            body: JSON.stringify({{ username: {json.dumps(viewer_user)}, password: {json.dumps(viewer_pwd)} }})
                        }});
                        if (res.ok) {{
                            const data = await res.json();
                            window.localStorage.setItem('prism_user', JSON.stringify(data.user));
                            window.localStorage.setItem('prism_csrf', data.csrf_token);
                            return true;
                        }}
                        return false;
                    }})();
                """
                v_success = await cdp.evaluate(viewer_login_code)
                assert v_success is True, "Viewer login API returned non-OK status"

                # Navigate to Alert page as viewer
                await cdp.navigate_and_wait(
                    f"{base_url}/alerts/ALERT_ML_00001",
                    "document.body.innerText.includes('View-only role')",
                )

                # Assert AssistantPanel is NOT present for viewer
                has_assistant = await cdp.evaluate("document.body.innerText.includes('Grounded Alert Assistant')")
                assert has_assistant is False, "Security violation: Assistant panel was visible to viewer role!"
                print("  Verified: Assistant panel is strictly HIDDEN for viewer.", flush=True)

                # Assert decision form is disabled / shows view-only message
                has_view_only_msg = await cdp.evaluate(
                    "document.body.innerText.includes('View-only role: analyst or admin credentials required')"
                )
                assert has_view_only_msg is True, "Expected view-only permission disclaimer for viewer role!"
                print("  Verified: Decision actions are strictly DISABLED for viewer.", flush=True)

    finally:
        try:
            server_log_file.close()
        except Exception:
            pass
        if chrome_proc:
            try:
                subprocess.run(["taskkill", "/PID", str(chrome_proc.pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            except Exception:
                pass
            try:
                chrome_proc.kill()
            except Exception:
                pass
        if server_proc:
            try:
                subprocess.run(["taskkill", "/PID", str(server_proc.pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            except Exception:
                pass
            try:
                server_proc.kill()
            except Exception:
                pass
        try:
            shutil.rmtree(temp_dir, ignore_errors=True)
        except Exception:
            pass

    print("\n" + "=" * 70)
    print("BROWSER END-TO-END GATE TEST: ALL ASSERTIONS PASSED PERFECTLY")
    print("=" * 70)


def main():
    try:
        asyncio.run(run_browser_e2e())
        sys.exit(0)
    except Exception as exc:
        print(f"\nCRITICAL: Browser E2E Test Failed: {exc}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

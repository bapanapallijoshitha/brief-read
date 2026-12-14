import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

os.environ["LLM_ENABLED"] = "true"
os.environ["GROQ_API_KEY"] = "test-placeholder-groq-key"
os.environ["GEMINI_API_KEY"] = "test-placeholder-gemini-key"
os.environ["FRONTEND_DIST_DIR"] = str(ROOT / "frontend" / "dist")
os.environ["DISABLE_RATE_LIMIT"] = "true"

import uvicorn
from fastapi.responses import JSONResponse
from websockets.sync.client import connect
import app.analyzer as analyzer
import app.main as main_mod


def _find_chrome() -> str:
    candidates = [
        os.environ.get("CHROME_PATH", ""),
        shutil.which("google-chrome") or "",
        shutil.which("chromium") or "",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if path and Path(path).exists():
            return path
    raise RuntimeError("Chrome binary not found; set CHROME_PATH.")


# Force AI providers unavailable to exercise Basic mode fallback & full journey
analyzer.extract_with_groq = lambda *a, **kw: ([], False, "openai/gpt-oss-20b", "Groq down", "service_unavailable")
analyzer.extract_with_gemini = lambda *a, **kw: ([], False, "gemini-3.6-flash", "Gemini down", "service_unavailable")

# Configurable server fault-injection for slow/timeout/refresh-during-analysis tests
FAULT_STATE = {"delay_sec": 0.0, "force_504_once": False}


@main_mod.app.middleware("http")
async def _test_fault_middleware(request, call_next):
    if request.url.path == "/api/analyze" and request.method == "POST":
        if FAULT_STATE["delay_sec"] > 0:
            await asyncio.sleep(FAULT_STATE["delay_sec"])
        if FAULT_STATE["force_504_once"]:
            FAULT_STATE["force_504_once"] = False
            return JSONResponse(status_code=504, content={"detail": "Gateway timeout"})
    return await call_next(request)


def run_server():
    cfg = uvicorn.Config(main_mod.app, host="127.0.0.1", port=8017, log_level="warning")
    uvicorn.Server(cfg).run()


def cdp_call(ws, msg_id, method, params=None):
    ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
    while True:
        resp = json.loads(ws.recv())
        if resp.get("id") == msg_id:
            if "error" in resp:
                raise RuntimeError(resp["error"])
            return resp.get("result", {})


def cdp_eval(ws, msg_id, expr):
    res = cdp_call(ws, msg_id, "Runtime.evaluate", {"expression": expr, "returnByValue": True})
    if "exceptionDetails" in res:
        raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
    return res["result"].get("value")


def wait_for_file(folder: Path, pattern: str, timeout: float = 8.0) -> Path:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        files = sorted(folder.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
        if files and files[0].stat().st_size > 0:
            return files[0]
        time.sleep(0.15)
    raise AssertionError(f"Timed out waiting for {pattern} in {folder}")


def main():
    chrome_bin = _find_chrome()
    threading.Thread(target=run_server, daemon=True).start()
    for _ in range(40):
        try:
            with urlopen("http://127.0.0.1:8017/health", timeout=1) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.25)

    results = {}

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile_dir, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dl_dir:
        dl_path = Path(dl_dir)
        chrome = subprocess.Popen(
            [
                chrome_bin,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--remote-debugging-port=9236",
                f"--user-data-dir={profile_dir}",
                "http://127.0.0.1:8017/",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            ws_url = None
            for _ in range(40):
                try:
                    with urlopen("http://127.0.0.1:9236/json/list", timeout=1) as r:
                        targets = json.loads(r.read().decode("utf-8"))
                        page_targets = [
                            x for x in targets
                            if x.get("type") == "page" and "127.0.0.1:8017" in x.get("url", "")
                        ]
                        if page_targets:
                            ws_url = page_targets[0]["webSocketDebuggerUrl"]
                            break
                except Exception:
                    time.sleep(0.25)
            assert ws_url, "Chrome CDP failed to connect"

            with connect(ws_url, open_timeout=5, close_timeout=2) as ws:
                msg_id = 1
                cdp_call(ws, msg_id, "Runtime.enable")
                msg_id += 1
                cdp_call(ws, msg_id, "DOM.enable")
                msg_id += 1
                cdp_call(ws, msg_id, "Page.setDownloadBehavior", {"behavior": "allow", "downloadPath": str(dl_path)})
                msg_id += 1
                cdp_call(ws, msg_id, "Emulation.setDeviceMetricsOverride", {
                    "width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False
                })
                msg_id += 1
                time.sleep(1.2)

                def run_check(name, fn):
                    fn()
                    results[name] = "PASS"
                    print(f"PASS: {name}")

                def reset_clean():
                    cdp_eval(ws, 9001, "localStorage.clear(); localStorage.setItem('briefready-tour-done-v1', '1'); true")
                    cdp_call(ws, 9002, "Page.reload")
                    time.sleep(1.0)
                    cdp_eval(ws, 9003, """(() => {
                      const skip = [...document.querySelectorAll('button')].find(b => /Skip tour/i.test(b.textContent || ''));
                      if (skip) skip.click();
                      return true;
                    })()""")

                def set_request(val):
                    cdp_eval(ws, 9101, f"""(() => {{
                      const ta = document.querySelector('textarea');
                      const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
                      setter.call(ta, {json.dumps(val)});
                      ta.dispatchEvent(new Event('input', {{ bubbles: true }}));
                      return true;
                    }})()""")

                def click_analyse(double=False):
                    cdp_eval(ws, 9102, f"""(() => {{
                      const btn = [...document.querySelectorAll('button')].find(b => /Analyse message/i.test(b.textContent || ''));
                      btn.click();
                      if ({'true' if double else 'false'}) btn.click();
                      return true;
                    }})()""")

                # 1. Empty message
                def chk_empty():
                    reset_clean()
                    set_request("")
                    click_analyse()
                    time.sleep(0.2)
                    txt = cdp_eval(ws, 101, "document.body.innerText")
                    assert "Add a client message first" in txt, txt
                run_check("browser_empty_message", chk_empty)

                # 2. Whitespace-only
                def chk_ws():
                    set_request("   \n\t   ")
                    click_analyse()
                    time.sleep(0.2)
                    txt = cdp_eval(ws, 102, "document.body.innerText")
                    assert "Add a client message first" in txt, txt
                run_check("browser_whitespace_only", chk_ws)

                # 3. Over length limit
                def chk_len():
                    max_attr = cdp_eval(ws, 103, "document.querySelector('textarea').getAttribute('maxlength')")
                    assert int(max_attr) == 15000, max_attr
                    req = Request(
                        "http://127.0.0.1:8017/api/analyze",
                        data=json.dumps({"request_text": "SECRET_OVER " + ("a" * 15050), "use_llm": False}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    try:
                        urlopen(req, timeout=3)
                        raise AssertionError("Expected 422")
                    except HTTPError as e:
                        assert e.code == 422
                        body = e.read().decode("utf-8")
                        assert "SECRET_OVER" not in body
                run_check("browser_over_length_limit", chk_len)

                # 4. Emoji and special characters
                def chk_emoji():
                    reset_clean()
                    set_request('🚀 Need a 5-page React website ("pro"!) — budget ₹50,000 & launch by 20 December ✨')
                    click_analyse()
                    for _ in range(25):
                        time.sleep(0.2)
                        ok = cdp_eval(ws, 104, """(() => {
                          const brief = document.getElementById('tab-brief');
                          if (!brief) return false;
                          brief.click();
                          const t = document.body.innerText || '';
                          return t.includes('₹50,000') && t.includes('2026-12-20');
                        })()""")
                        if ok:
                            break
                    assert ok, "Emoji/special char brief did not render normalized budget & date"
                run_check("browser_emoji_and_special_characters", chk_emoji)

                # 5. Pasted HTML / script rendered as plain text
                def chk_xss():
                    reset_clean()
                    payload = '<script>window.__xssRan=true</script><img src=x onerror="window.__xssRan=true"> Need a 5-page website, budget $1,000.'
                    set_request(payload)
                    click_analyse()
                    for _ in range(25):
                        time.sleep(0.2)
                        res = cdp_eval(ws, 105, """(() => {
                          const body = document.body.innerText || '';
                          const rev = document.getElementById('tab-review');
                          if (!rev) return null;
                          return { xssRan: window.__xssRan === true, hasPlainText: document.querySelector('textarea').value.includes('<script>') };
                        })()""")
                        if res:
                            break
                    assert res and res["xssRan"] is False and res["hasPlainText"] is True, res
                run_check("browser_pasted_html_script_plain_text", chk_xss)

                # 6. Double-click on Analyse, Approve, Reject, Import, Export
                def chk_double_click():
                    reset_clean()
                    set_request("Need a 5-page website with contact form, budget $1,500, launch in 2 weeks.")
                    click_analyse(double=True)
                    locked = False
                    for _ in range(25):
                        time.sleep(0.2)
                        locked = cdp_eval(ws, 106, """(() => {
                          const brief = document.getElementById('tab-brief');
                          if (!brief) return false;
                          brief.click();
                          const lock = [...document.querySelectorAll('button')].find(b => /Lock brief as approved/i.test(b.textContent || ''));
                          if (!lock) return false;
                          lock.click();
                          lock.click();
                          return true;
                        })()""")
                        if locked:
                            break
                    assert locked
                    time.sleep(0.3)
                    # Verify only 1 approval record created despite double-click on Lock
                    appr_count = cdp_eval(ws, 107, """(() => {
                      document.getElementById('tab-approval').click();
                      return document.querySelectorAll('table[aria-label="Client approval history"] tbody tr').length;
                    })()""")
                    assert appr_count == 1, f"Double-click lock created {appr_count} records"

                    # Scope check + double-click Approved and Rejected
                    cdp_eval(ws, 108, """(() => {
                      document.getElementById('tab-scope').click();
                      const ta = document.getElementById('scope-later-msg');
                      const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
                      setter.call(ta, 'Also add a blog and change budget to $2,000.');
                      ta.dispatchEvent(new Event('input', { bubbles: true }));
                      const chk = [...document.querySelectorAll('button')].find(b => /Check scope impact/i.test(b.textContent || ''));
                      chk.click();
                      chk.click();
                      return true;
                    })()""")
                    decided = False
                    for _ in range(25):
                        time.sleep(0.2)
                        decided = cdp_eval(ws, 109, """(() => {
                          const tbl = document.querySelector('table[aria-label="Scope change impact analysis"]');
                          if (!tbl) return false;
                          const rows = [...tbl.querySelectorAll('tbody tr')];
                          if (rows.length < 2) return false;
                          const app = [...rows[0].querySelectorAll('button')].find(b => b.textContent.trim() === 'Approved');
                          const rej = [...rows[1].querySelectorAll('button')].find(b => b.textContent.trim() === 'Rejected');
                          app.click(); app.click();
                          rej.click(); rej.click();
                          return true;
                        })()""")
                        if decided:
                            break
                    assert decided
                    time.sleep(0.2)
                    scope_check_entries = cdp_eval(ws, 110, """(() => {
                      const raw = localStorage.getItem('briefready-workspaces-v1') || '[]';
                      const arr = JSON.parse(raw);
                      return { checks: arr[0].scopeChanges.length, logs: arr[0].scopeChanges[0].decisionLog.length };
                    })()""")
                    assert scope_check_entries["checks"] == 1 and scope_check_entries["logs"] == 2, scope_check_entries

                    # Dashboard double-click Export JSON + double-click Keep both on Import
                    cdp_eval(ws, 111, """(() => {
                      const d = [...document.querySelectorAll('button')].find(b => /^Dashboard/i.test((b.textContent || '').trim()));
                      d.click();
                      return true;
                    })()""")
                    time.sleep(0.3)
                    for old_f in dl_path.glob("*.json"):
                        old_f.unlink()
                    cdp_eval(ws, 112, """(() => {
                      const exp = [...document.querySelectorAll('button')].find(b => /Export all projects \\(JSON\\)/i.test(b.textContent || ''));
                      exp.click(); exp.click();
                      return true;
                    })()""")
                    json_file = wait_for_file(dl_path, "briefready-projects-*.json")
                    time.sleep(0.2)
                    assert len(list(dl_path.glob("briefready-projects-*.json"))) == 1, "Double-click Export created >1 file"

                    doc = cdp_call(ws, 113, "DOM.getDocument", {"depth": -1})
                    inp_node = cdp_call(ws, 114, "DOM.querySelector", {
                        "nodeId": doc["root"]["nodeId"],
                        "selector": 'input[aria-label="Import BriefReady projects JSON file"]',
                    })
                    cdp_call(ws, 115, "DOM.setFileInputFiles", {"nodeId": inp_node["nodeId"], "files": [str(json_file)]})
                    time.sleep(0.3)
                    cdp_eval(ws, 116, """(() => {
                      const keep = [...document.querySelectorAll('button')].find(b => /Keep both/i.test(b.textContent || ''));
                      keep.click(); keep.click();
                      return true;
                    })()""")
                    time.sleep(0.3)
                    card_count = cdp_eval(ws, 117, "document.querySelectorAll('.project-card').length")
                    assert card_count == 2, f"Expected 2 projects after import Keep both, got {card_count}"
                run_check("browser_double_click_analyse_approve_reject_import_export", chk_double_click)

                # 7. Refresh with none and with data
                def chk_refresh():
                    reset_clean()
                    empty_ok = cdp_eval(ws, 118, "document.body.innerText.includes('Paste a client message to see what is missing')")
                    assert empty_ok
                    set_request("Need a 4-page website with contact form, budget $1,200, launch by 20 December.")
                    click_analyse()
                    for _ in range(25):
                        time.sleep(0.2)
                        if cdp_eval(ws, 119, "Boolean(document.getElementById('tab-brief'))"):
                            break
                    cdp_call(ws, 120, "Page.reload")
                    time.sleep(1.2)
                    restored = cdp_eval(ws, 121, "document.body.innerText.includes('Project Readiness') && document.querySelector('textarea').value.includes('$1,200')")
                    assert restored
                run_check("browser_refresh_with_none_and_with_data", chk_refresh)

                # 8. Refresh during analysis leaves no broken state
                def chk_refresh_midflight():
                    reset_clean()
                    set_request("Need a 5-page website, budget $1,500.")
                    FAULT_STATE["delay_sec"] = 2.0
                    click_analyse()
                    time.sleep(0.25)
                    saw_loading = cdp_eval(ws, 122, "document.body.innerText.includes('Checking…')")
                    assert saw_loading, "Expected loading state during slow analysis"
                    cdp_call(ws, 123, "Page.reload")
                    FAULT_STATE["delay_sec"] = 0.0
                    recovered = False
                    for _ in range(20):
                        time.sleep(0.2)
                        recovered = cdp_eval(ws, 124, "Boolean(document.querySelector('textarea')) && !document.body.innerText.includes('Checking…')")
                        if recovered:
                            break
                    assert recovered, "App stuck or broken after mid-flight reload"
                run_check("browser_refresh_during_analysis", chk_refresh_midflight)

                # 9. Slow/sleeping backend -> loading -> timeout -> Retry recovers
                def chk_slow_timeout_retry():
                    reset_clean()
                    set_request("Need a 5-page website, budget $1,500.")
                    FAULT_STATE["delay_sec"] = 0.4
                    FAULT_STATE["force_504_once"] = True
                    click_analyse()
                    time.sleep(0.15)
                    loading_seen = cdp_eval(ws, 125, "document.body.innerText.includes('Checking…')")
                    assert loading_seen, "Expected loading indicator on slow backend"
                    FAULT_STATE["delay_sec"] = 0.0
                    retry_visible = False
                    for _ in range(25):
                        time.sleep(0.2)
                        retry_visible = cdp_eval(ws, 126, """(() => {
                          const t = document.body.innerText || '';
                          const r = [...document.querySelectorAll('button')].find(b => b.textContent.trim() === 'Retry');
                          return t.includes('Request took too long') && Boolean(r);
                        })()""")
                        if retry_visible:
                            break
                    assert retry_visible, "Expected timeout error + Retry button"
                    cdp_eval(ws, 127, """(() => {
                      const r = [...document.querySelectorAll('button')].find(b => b.textContent.trim() === 'Retry');
                      r.click();
                      return true;
                    })()""")
                    recovered = False
                    for _ in range(25):
                        time.sleep(0.2)
                        recovered = cdp_eval(ws, 128, "document.body.innerText.includes('Project Readiness')")
                        if recovered:
                            break
                    assert recovered, "Retry did not recover after timeout"
                run_check("browser_slow_backend_loading_timeout_and_retry", chk_slow_timeout_retry)

                # 10. Corrupted localStorage does not crash
                def chk_corrupt_ls():
                    cdp_eval(ws, 129, """(() => {
                      localStorage.setItem('briefready-workspaces-v1', '{corrupt-json!!');
                      localStorage.setItem('briefready-draft-v1', 'not-json');
                      localStorage.setItem('briefready-versions-v1', '[[broken');
                      localStorage.setItem('briefready-theme', 'invalid-theme');
                      localStorage.setItem('briefready-tour-done-v1', '1');
                      return true;
                    })()""")
                    cdp_call(ws, 130, "Page.reload")
                    time.sleep(1.2)
                    ok = cdp_eval(ws, 131, "Boolean(document.querySelector('h1')) && Boolean(document.querySelector('textarea'))")
                    assert ok, "App crashed on corrupted localStorage"
                    set_request("Need a 5-page website, budget $1,500.")
                    click_analyse()
                    analyzed = False
                    for _ in range(25):
                        time.sleep(0.2)
                        analyzed = cdp_eval(ws, 132, "document.body.innerText.includes('Project Readiness')")
                        if analyzed:
                            break
                    assert analyzed, "App could not analyze after corrupted localStorage"
                run_check("browser_corrupted_localstorage_no_crash", chk_corrupt_ls)

                # 11. AI unavailable completes full journey in Basic mode + relative date "date not resolved" + Copy approval request
                def chk_basic_journey():
                    reset_clean()
                    set_request("Need a 5-page website with contact form, budget $1,500, launch by next Friday.")
                    click_analyse()
                    ready = False
                    for _ in range(30):
                        time.sleep(0.2)
                        ready = cdp_eval(ws, 133, """(() => {
                          const b = document.body.innerText || '';
                          return b.includes('Basic mode: lower accuracy') && Boolean(document.getElementById('tab-brief'));
                        })()""")
                        if ready:
                            break
                    assert ready, "Basic mode badge did not appear when AI failed"

                    # Relative date "next Friday" shows "date not resolved" beside original words
                    brief_txt = cdp_eval(ws, 134, """(() => {
                      document.getElementById('tab-brief').click();
                      return document.querySelector('.brief-doc')?.innerText || '';
                    })()""")
                    assert "next Friday" in brief_txt and "date not resolved" in brief_txt, brief_txt

                    # Lock -> scope check -> Copy approval request button present on pending change
                    cdp_eval(ws, 135, """(() => {
                      const lock = [...document.querySelectorAll('button')].find(b => /Lock brief as approved/i.test(b.textContent || ''));
                      lock.click();
                      document.getElementById('tab-scope').click();
                      const ta = document.getElementById('scope-later-msg');
                      const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
                      setter.call(ta, 'Also add a blog page.');
                      ta.dispatchEvent(new Event('input', { bubbles: true }));
                      const chk = [...document.querySelectorAll('button')].find(b => /Check scope impact/i.test(b.textContent || ''));
                      chk.click();
                      return true;
                    })()""")
                    has_copy_req = False
                    for _ in range(25):
                        time.sleep(0.2)
                        has_copy_req = cdp_eval(ws, 136, """(() => {
                          return [...document.querySelectorAll('button')].some(b => /Copy approval request/i.test(b.textContent || ''));
                        })()""")
                        if has_copy_req:
                            break
                    assert has_copy_req, "Missing 'Copy approval request' button on pending scope change"
                run_check("browser_ai_unavailable_full_journey_basic_mode", chk_basic_journey)

                # 12. Built single-service routes, headers & /docs
                def chk_routes_headers():
                    for path, expected_sub in [("/health", '"status":"ok"'), ("/docs", "Swagger UI"), ("/projects/demo-spa", "BriefReady")]:
                        with urlopen(f"http://127.0.0.1:8017{path}", timeout=3) as r:
                            assert r.status == 200
                            hdrs = {k.lower(): v for k, v in r.headers.items()}
                            assert hdrs.get("x-content-type-options") == "nosniff"
                            assert hdrs.get("x-frame-options") == "DENY"
                            if path != "/docs":
                                assert "default-src 'self'" in hdrs.get("content-security-policy", "")
                            body = r.read().decode("utf-8", errors="ignore")
                            assert expected_sub in body or expected_sub.replace(" ", "") in body.replace(" ", ""), f"Missing {expected_sub} on {path}"
                run_check("browser_routes_headers_and_docs", chk_routes_headers)

                print(json.dumps({"checks": results, "total_passed": len(results)}, indent=2))
                print("STAGE6_RELIABILITY_VERIFY_OK")
        finally:
            chrome.terminate()
            try:
                chrome.wait(timeout=3)
            except Exception:
                chrome.kill()


if __name__ == "__main__":
    main()

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

os.environ["LLM_ENABLED"] = "false"
os.environ["FRONTEND_DIST_DIR"] = str(ROOT / "frontend" / "dist")

import uvicorn
from websockets.sync.client import connect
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


def run_server():
    cfg = uvicorn.Config(main_mod.app, host="127.0.0.1", port=8015, log_level="warning")
    uvicorn.Server(cfg).run()


def cdp_call(ws, msg_id, method, params=None):
    payload = {"id": msg_id, "method": method}
    if params is not None:
        payload["params"] = params
    ws.send(json.dumps(payload))
    while True:
        resp = json.loads(ws.recv())
        if resp.get("id") == msg_id:
            if "error" in resp:
                raise RuntimeError(f"CDP error on {method}: {resp['error']}")
            return resp.get("result", {})


def cdp_eval(ws, msg_id, expr):
    res = cdp_call(ws, msg_id, "Runtime.evaluate", {"expression": expr, "returnByValue": True})
    if "exceptionDetails" in res:
        raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
    return res.get("result", {}).get("value")


def wait_for_file(directory: Path, pattern: str, timeout_s: float = 8.0) -> Path:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        matches = [p for p in directory.glob(pattern) if not p.name.endswith(".crdownload")]
        if matches:
            return matches[0]
        time.sleep(0.2)
    raise AssertionError(f"Timed out waiting for download matching {pattern} in {directory}")


def main():
    chrome_bin = _find_chrome()
    threading.Thread(target=run_server, daemon=True).start()

    csp_header = ""
    for _ in range(40):
        try:
            with urlopen("http://127.0.0.1:8015/", timeout=2) as r:
                if r.status == 200:
                    csp_header = r.headers.get("content-security-policy", "")
                    break
        except Exception:
            time.sleep(0.25)
    assert "default-src 'self'" in csp_header, f"Expected active CSP header, got: {csp_header!r}"

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile_dir, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as download_dir, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as upload_dir:
        dl_path = Path(download_dir)
        up_path = Path(upload_dir)

        chrome = subprocess.Popen(
            [
                chrome_bin,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--remote-debugging-port=9234",
                f"--user-data-dir={profile_dir}",
                "http://127.0.0.1:8015/",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            ws_url = None
            for _ in range(40):
                try:
                    with urlopen("http://127.0.0.1:9234/json/list", timeout=1) as r:
                        targets = json.loads(r.read().decode("utf-8"))
                        page_targets = [
                            x for x in targets if x.get("type") == "page" and "127.0.0.1:8015" in x.get("url", "")
                        ]
                        if page_targets:
                            ws_url = page_targets[0]["webSocketDebuggerUrl"]
                            break
                except Exception:
                    time.sleep(0.25)
            assert ws_url, "Chrome CDP failed to connect"

            with connect(ws_url, open_timeout=5, close_timeout=2) as ws:
                msg_id = 1
                cdp_call(ws, msg_id, "Runtime.enable"); msg_id += 1
                cdp_call(ws, msg_id, "DOM.enable"); msg_id += 1
                cdp_call(
                    ws,
                    msg_id,
                    "Browser.setDownloadBehavior",
                    {"behavior": "allow", "downloadPath": str(dl_path), "eventsEnabled": False},
                )
                msg_id += 1
                time.sleep(1.5)

                # 1. Analyze a request, lock baseline, run scope check, approve row 0 and reject row 1
                cdp_eval(ws, msg_id, """(() => {
                  const skip = [...document.querySelectorAll('button')].find(b => /Skip tour/i.test(b.textContent || ''));
                  if (skip) skip.click();
                  const ta = document.querySelector('textarea');
                  const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
                  setter.call(ta, 'Build a 5-page website with contact form, budget $1,500, launch in 2 weeks.');
                  ta.dispatchEvent(new Event('input', { bubbles: true }));
                  const analyze = [...document.querySelectorAll('button')].find(b => /Analyse message|Analyze message/i.test(b.textContent || '') && !b.disabled);
                  if (analyze) analyze.click();
                  return true;
                })()""")
                msg_id += 1

                locked = False
                for _ in range(30):
                    time.sleep(0.3)
                    locked = cdp_eval(ws, msg_id, """(() => {
                      const briefTab = document.getElementById('tab-brief');
                      if (!briefTab) return false;
                      briefTab.click();
                      const lockBtn = [...document.querySelectorAll('button')].find(b => /Lock brief as approved/i.test(b.textContent || ''));
                      if (lockBtn) { lockBtn.click(); return true; }
                      return false;
                    })()""")
                    msg_id += 1
                    if locked:
                        break
                assert locked, "Could not lock baseline brief"

                cdp_eval(ws, msg_id, """(() => {
                  document.getElementById('tab-scope').click();
                  const scTa = document.getElementById('scope-later-msg');
                  const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
                  setter.call(scTa, 'Also add a blog and launch within 10 days.');
                  scTa.dispatchEvent(new Event('input', { bubbles: true }));
                  const checkBtn = [...document.querySelectorAll('button')].find(b => /Check scope impact/i.test(b.textContent || ''));
                  checkBtn.click();
                  return true;
                })()""")
                msg_id += 1

                decided = False
                for _ in range(30):
                    time.sleep(0.3)
                    decided = cdp_eval(ws, msg_id, """(() => {
                      const tbl = document.querySelector('table[aria-label="Scope change impact analysis"]');
                      if (!tbl) return false;
                      const rows = [...tbl.querySelectorAll('tbody tr')];
                      if (rows.length < 2) return false;
                      const r0Approve = [...rows[0].querySelectorAll('button')].find(b => b.textContent.trim() === 'Approved');
                      const r1Reject = [...rows[1].querySelectorAll('button')].find(b => b.textContent.trim() === 'Rejected');
                      if (!r0Approve || !r1Reject) return false;
                      r0Approve.click();
                      r1Reject.click();
                      return true;
                    })()""")
                    msg_id += 1
                    if decided:
                        break
                assert decided, "Could not set Approved/Rejected on scope items"
                time.sleep(0.3)

                # 2. Export Markdown from Brief tab and inspect file content
                cdp_eval(ws, msg_id, """(() => {
                  document.getElementById('tab-brief').click();
                  const btn = [...document.querySelectorAll('button')].find(b => /Export \\.md/i.test(b.textContent || ''));
                  if (!btn) throw new Error('Export .md button missing');
                  btn.click();
                  return true;
                })()""")
                msg_id += 1
                md_file = wait_for_file(dl_path, "*.md")
                md_text = md_file.read_text(encoding="utf-8")
                assert "Basic mode: lower accuracy" in md_text
                assert "Project Readiness:" in md_text
                assert "## Scope Change History" in md_text
                assert "**APPROVED**" in md_text and "**REJECTED**" in md_text
                assert "estimate" in md_text.lower()

                # 3. Switch to Dashboard, create 2nd project so Primary Project can be deleted
                cdp_eval(ws, msg_id, """(() => {
                  const dashBtn = [...document.querySelectorAll('button')].find(b => /^Dashboard/i.test((b.textContent || '').trim()));
                  dashBtn.click();
                  return true;
                })()""")
                msg_id += 1
                time.sleep(0.4)

                # Check storage note on dashboard
                dash_text = cdp_eval(ws, msg_id, "document.body.innerText")
                msg_id += 1
                assert "Saved in this browser only. Not synced across devices" in dash_text

                # Create second project
                cdp_eval(ws, msg_id, """(() => {
                  const nameInp = document.querySelector('input[placeholder*="Acme Bakery"]');
                  const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
                  setter.call(nameInp, 'Backup Hold Project');
                  nameInp.dispatchEvent(new Event('input', { bubbles: true }));
                  const form = nameInp.closest('form');
                  form.requestSubmit();
                  return true;
                })()""")
                msg_id += 1
                time.sleep(0.4)

                # Back to dashboard
                cdp_eval(ws, msg_id, """(() => {
                  const dashBtn = [...document.querySelectorAll('button')].find(b => /^Dashboard/i.test((b.textContent || '').trim()));
                  dashBtn.click();
                  return true;
                })()""")
                msg_id += 1
                time.sleep(0.4)

                # 4. Export all projects (JSON)
                cdp_eval(ws, msg_id, """(() => {
                  const expBtn = [...document.querySelectorAll('button')].find(b => /Export all projects \\(JSON\\)/i.test(b.textContent || ''));
                  expBtn.click();
                  return true;
                })()""")
                msg_id += 1
                json_file = wait_for_file(dl_path, "briefready-projects-*.json")
                exported_raw = json_file.read_text(encoding="utf-8")
                exported_data = json.loads(exported_raw)
                assert exported_data["app"] == "BriefReady"
                assert exported_data["schema_version"] == 1
                assert len(exported_data["projects"]) == 2
                assert "GEMINI_API_KEY" not in exported_raw and "GROQ_API_KEY" not in exported_raw

                # 5. Delete "Primary Project" with confirmation dialog
                cdp_eval(ws, msg_id, """(() => {
                  const delBtn = document.querySelector('button[aria-label="Delete Primary Project"]');
                  if (!delBtn) throw new Error('Delete Primary Project button not found');
                  delBtn.click();
                  return true;
                })()""")
                msg_id += 1
                time.sleep(0.3)

                cdp_eval(ws, msg_id, """(() => {
                  const confirmBtn = [...document.querySelectorAll('button')].find(b => (b.textContent || '').trim() === 'Delete project');
                  if (!confirmBtn) throw new Error('Delete confirmation button not found');
                  confirmBtn.click();
                  return true;
                })()""")
                msg_id += 1
                time.sleep(0.4)

                after_delete_cards = cdp_eval(
                    ws, msg_id, "[...document.querySelectorAll('.project-card h3')].map(h => h.textContent)"
                )
                msg_id += 1
                assert "Primary Project" not in after_delete_cards, after_delete_cards

                # 6. Upload malformed JSON and confirm rejection + unchanged state
                bad_file = up_path / "bad.json"
                bad_file.write_text("{broken-json", encoding="utf-8")

                def upload_file(file_path: Path):
                    nonlocal msg_id
                    doc = cdp_call(ws, msg_id, "DOM.getDocument", {"depth": -1})
                    msg_id += 1
                    q = cdp_call(
                        ws,
                        msg_id,
                        "DOM.querySelector",
                        {
                            "nodeId": doc["root"]["nodeId"],
                            "selector": 'input[aria-label="Import BriefReady projects JSON file"]',
                        },
                    )
                    msg_id += 1
                    cdp_call(
                        ws,
                        msg_id,
                        "DOM.setFileInputFiles",
                        {"nodeId": q["nodeId"], "files": [str(file_path)]},
                    )
                    msg_id += 1

                upload_file(bad_file)
                time.sleep(0.4)
                err_txt = cdp_eval(
                    ws, msg_id, "[...document.querySelectorAll('[role=\"alert\"]')].map(e => e.textContent).join(' ')"
                )
                msg_id += 1
                assert "not valid JSON" in err_txt, err_txt

                # 7. Upload the valid JSON backup -> duplicate prompt for Backup Hold Project -> Skip duplicates
                upload_file(json_file)
                time.sleep(0.5)
                dup_handled = cdp_eval(ws, msg_id, """(() => {
                  const skipBtn = [...document.querySelectorAll('button')].find(b => /Skip duplicates/i.test(b.textContent || ''));
                  if (!skipBtn) return false;
                  skipBtn.click();
                  return true;
                })()""")
                msg_id += 1
                assert dup_handled, "Duplicate project prompt did not appear on import"
                time.sleep(0.5)

                restored_cards = cdp_eval(
                    ws, msg_id, "[...document.querySelectorAll('.project-card h3')].map(h => h.textContent)"
                )
                msg_id += 1
                assert "Primary Project" in restored_cards, restored_cards

                # 8. Switch back into restored Primary Project and confirm approval statuses survived export -> delete -> import
                cdp_eval(ws, msg_id, """(() => {
                  const cards = [...document.querySelectorAll('.project-card')];
                  const prim = cards.find(c => c.querySelector('h3')?.textContent === 'Primary Project');
                  const openBtn = [...prim.querySelectorAll('button')].find(b => /Switch to project|Open workspace/i.test(b.textContent || ''));
                  openBtn.click();
                  return true;
                })()""")
                msg_id += 1
                time.sleep(0.5)

                restored_scope = cdp_eval(ws, msg_id, """(() => {
                  document.getElementById('tab-scope').click();
                  const tbl = document.querySelector('table[aria-label="Scope change impact analysis"]');
                  const rows = tbl ? [...tbl.querySelectorAll('tbody tr')] : [];
                  return rows.map(r => {
                    const active = [...r.querySelectorAll('button[aria-pressed="true"]')].map(b => b.textContent.trim());
                    return active[0] || '';
                  });
                })()""")
                msg_id += 1
                assert restored_scope == ["Approved", "Rejected"], restored_scope

                # 9. Verify Print-to-PDF media hides toasts, buttons, and controls
                cdp_eval(ws, msg_id, """(() => {
                  const cp = [...document.querySelectorAll('button')].find(b => /Copy template reply/i.test(b.textContent || ''));
                  if (cp) cp.click();
                  return true;
                })()""")
                msg_id += 1
                time.sleep(0.2)
                cdp_call(ws, msg_id, "Emulation.setEmulatedMedia", {"media": "print"})
                msg_id += 1
                print_check = cdp_eval(ws, msg_id, """(() => {
                  const toast = document.querySelector('.ui-toast');
                  const header = document.querySelector('.top-header');
                  const sheet = document.querySelector('.print-only-sheet');
                  return {
                    toastHidden: toast ? getComputedStyle(toast).display === 'none' : true,
                    headerHidden: header ? getComputedStyle(header).display === 'none' : false,
                    sheetVisible: sheet ? getComputedStyle(sheet).display === 'block' : false,
                  };
                })()""")
                msg_id += 1
                cdp_call(ws, msg_id, "Emulation.setEmulatedMedia", {"media": ""})
                msg_id += 1
                assert print_check["toastHidden"] and print_check["headerHidden"] and print_check["sheetVisible"], print_check

                # 10. Simulate localStorage.setItem throwing QuotaExceededError -> warning shown & app stays usable
                cdp_eval(ws, msg_id, """(() => {
                  Storage.prototype.setItem = function() {
                    const e = new DOMException('QuotaExceededError', 'QuotaExceededError');
                    throw e;
                  };
                  const ta = document.querySelector('textarea');
                  const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
                  setter.call(ta, 'Need a 3-page website with contact form and $900 budget.');
                  ta.dispatchEvent(new Event('input', { bubbles: true }));
                  const analyze = [...document.querySelectorAll('button')].find(b => /Analyse message|Analyze message/i.test(b.textContent || '') && !b.disabled);
                  if (analyze) analyze.click();
                  return true;
                })()""")
                msg_id += 1
                storage_res = None
                for _ in range(30):
                    time.sleep(0.3)
                    storage_res = cdp_eval(ws, msg_id, """(() => {
                      const briefTab = document.getElementById('tab-brief');
                      if (briefTab && briefTab.getAttribute('aria-selected') !== 'true') {
                        briefTab.click();
                      }
                      const alerts = [...document.querySelectorAll('[role="alert"]')].map(e => e.textContent || '');
                      const body = document.body.innerText || '';
                      const ok = alerts.some(a => /storage|full|quota|backup/i.test(a)) && body.includes('Project Readiness') && body.includes('$900');
                      return {
                        ok,
                        alerts,
                        hasStorageWarning: alerts.some(a => /storage|full|quota|backup/i.test(a)),
                        stillUsable: body.includes('Project Readiness') && body.includes('$900'),
                      };
                    })()""")
                    msg_id += 1
                    if storage_res and storage_res.get("ok"):
                        break
                assert storage_res and storage_res["hasStorageWarning"], storage_res
                assert storage_res["stillUsable"], storage_res

                print(json.dumps({
                    "csp_active": True,
                    "md_exported": md_file.name,
                    "json_exported": json_file.name,
                    "after_delete_cards": after_delete_cards,
                    "malformed_rejected": True,
                    "restored_cards": restored_cards,
                    "restored_scope_approvals": restored_scope,
                    "print_check": print_check,
                    "storage_quota_browser_check": storage_res,
                }, indent=2))
                print("STAGE3_BROWSER_VERIFY_OK")
        finally:
            chrome.terminate()
            try:
                chrome.wait(timeout=3)
            except Exception:
                chrome.kill()


if __name__ == "__main__":
    main()

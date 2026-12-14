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
    cfg = uvicorn.Config(main_mod.app, host="127.0.0.1", port=8013, log_level="warning")
    uvicorn.Server(cfg).run()


def cdp_eval(ws, msg_id, expr):
    ws.send(json.dumps({
        "id": msg_id,
        "method": "Runtime.evaluate",
        "params": {"expression": expr, "returnByValue": True},
    }))
    while True:
        resp = json.loads(ws.recv())
        if resp.get("id") == msg_id:
            if "error" in resp:
                raise RuntimeError(resp["error"])
            return resp["result"]["result"].get("value")


def main():
    chrome_bin = _find_chrome()
    threading.Thread(target=run_server, daemon=True).start()
    for _ in range(40):
        try:
            with urlopen("http://127.0.0.1:8013/health", timeout=1) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.25)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile_dir:
        chrome = subprocess.Popen(
            [
                chrome_bin,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--remote-debugging-port=9232",
                f"--user-data-dir={profile_dir}",
                "http://127.0.0.1:8013/",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            ws_url = None
            for _ in range(40):
                try:
                    with urlopen("http://127.0.0.1:9232/json/list", timeout=1) as r:
                        targets = json.loads(r.read().decode("utf-8"))
                        page_targets = [x for x in targets if x.get("type") == "page" and "127.0.0.1:8013" in x.get("url", "")]
                        if page_targets:
                            ws_url = page_targets[0]["webSocketDebuggerUrl"]
                            break
                except Exception:
                    time.sleep(0.25)
            assert ws_url, "Chrome CDP failed to connect"

            with connect(ws_url, open_timeout=5, close_timeout=2) as ws:
                ws.send(json.dumps({"id": 1, "method": "Runtime.enable"}))
                ws.recv()
                time.sleep(1.5)

                cdp_eval(ws, 2, """(() => {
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

                locked = False
                for step in range(30):
                    time.sleep(0.3)
                    locked = cdp_eval(ws, 10 + step, """(() => {
                      const briefTab = document.getElementById('tab-brief');
                      if (!briefTab) return false;
                      briefTab.click();
                      const lockBtn = [...document.querySelectorAll('button')].find(b => /Lock brief as approved/i.test(b.textContent || ''));
                      if (lockBtn) { lockBtn.click(); return true; }
                      return false;
                    })()""")
                    if locked:
                        break
                assert locked, "Could not lock brief baseline"
                time.sleep(0.3)

                cdp_eval(ws, 50, """(() => {
                  document.getElementById('tab-scope').click();
                  const scTa = document.getElementById('scope-later-msg');
                  const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
                  setter.call(scTa, 'Also add a blog and launch within 10 days.');
                  scTa.dispatchEvent(new Event('input', { bubbles: true }));
                  const checkBtn = [...document.querySelectorAll('button')].find(b => /Check scope impact/i.test(b.textContent || ''));
                  checkBtn.click();
                  return true;
                })()""")

                decided = False
                for step in range(30):
                    time.sleep(0.3)
                    decided = cdp_eval(ws, 60 + step, """(() => {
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
                    if decided:
                        break
                assert decided, "Scope check rows did not render approve/reject controls"
                time.sleep(0.4)

                before_reload = cdp_eval(ws, 100, """(() => {
                  document.getElementById('tab-brief').click();
                  return document.querySelector('.brief-doc')?.innerText || '';
                })()""")
                assert "blog" in before_reload.lower() and "approved change" in before_reload.lower(), before_reload
                assert "in 2 weeks" in before_reload.lower() and "within 10 days" not in before_reload.lower(), before_reload

                ws.send(json.dumps({"id": 101, "method": "Page.reload"}))
                ws.recv()
                time.sleep(1.5)

                after_reload = None
                for step in range(30):
                    time.sleep(0.35)
                    after_reload = cdp_eval(ws, 110 + step, """(() => {
                      const scopeTab = document.getElementById('tab-scope');
                      const briefTab = document.getElementById('tab-brief');
                      if (!scopeTab || !briefTab) return null;
                      briefTab.click();
                      const briefTxt = document.querySelector('.brief-doc')?.innerText || '';
                      scopeTab.click();
                      const tbl = document.querySelector('table[aria-label="Scope change impact analysis"]');
                      const rows = tbl ? [...tbl.querySelectorAll('tbody tr')] : [];
                      const pressedStates = rows.map(r => {
                        const active = [...r.querySelectorAll('button[aria-pressed="true"]')].map(b => b.textContent.trim());
                        return active[0] || '';
                      });
                      const radioInc = document.querySelector('input[name="scope-reply-mode"][value="incremental"]')?.checked;
                      return { briefTxt, pressedStates, radioInc };
                    })()""")
                    if after_reload and after_reload.get("pressedStates"):
                        break

                print(json.dumps(after_reload, indent=2))
                assert after_reload and after_reload["pressedStates"] == ["Approved", "Rejected"], after_reload
                assert after_reload["radioInc"] is True
                assert "blog" in after_reload["briefTxt"].lower()
                assert "approved change" in after_reload["briefTxt"].lower()
                assert "in 2 weeks" in after_reload["briefTxt"].lower()
                assert "within 10 days" not in after_reload["briefTxt"].lower()
                print("STAGE1_BROWSER_VERIFY_OK")
        finally:
            chrome.terminate()
            try:
                chrome.wait(timeout=3)
            except Exception:
                chrome.kill()


if __name__ == "__main__":
    main()

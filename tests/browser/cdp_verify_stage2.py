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
    cfg = uvicorn.Config(main_mod.app, host="127.0.0.1", port=8014, log_level="warning")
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
            with urlopen("http://127.0.0.1:8014/health", timeout=1) as r:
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
                "--remote-debugging-port=9233",
                f"--user-data-dir={profile_dir}",
                "http://127.0.0.1:8014/",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            ws_url = None
            for _ in range(40):
                try:
                    with urlopen("http://127.0.0.1:9233/json/list", timeout=1) as r:
                        targets = json.loads(r.read().decode("utf-8"))
                        page_targets = [x for x in targets if x.get("type") == "page" and "127.0.0.1:8014" in x.get("url", "")]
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
                  const card = [...document.querySelectorAll('button')].find(b => /Contradictory requirements/i.test(b.textContent || ''));
                  card.click();
                  return true;
                })()""")

                rev_state = None
                for step in range(30):
                    time.sleep(0.35)
                    rev_state = cdp_eval(ws, 10 + step, """(() => {
                      const revTab = document.getElementById('tab-review');
                      if (!revTab) return null;
                      if (revTab.getAttribute('aria-selected') !== 'true') {
                        revTab.click();
                        return null;
                      }
                      const grid = document.querySelector('.conflict-quotes-grid');
                      if (!grid) return null;
                      const body = document.body.innerText || '';
                      return {
                        hasProjectReadiness: body.includes('Project Readiness'),
                        hasDisclaimer: body.includes('Decision-support indicator, not a guarantee that a project is safe to accept.'),
                        hasBasicBadge: body.toLowerCase().includes('basic mode: lower accuracy'),
                        gridText: grid.innerText,
                      };
                    })()""")
                    if rev_state:
                        break
                assert rev_state and "Statement A" in rev_state["gridText"] and "Statement B" in rev_state["gridText"], rev_state
                assert rev_state["hasProjectReadiness"] and rev_state["hasDisclaimer"] and rev_state["hasBasicBadge"], rev_state

                risk_before = cdp_eval(ws, 60, """(() => {
                  document.getElementById('tab-risk').click();
                  const toggles = [...document.querySelectorAll('.risk-collapse-btn')];
                  return {
                    highVisibleCount: document.querySelectorAll('[aria-label="High and critical risks"] article').length,
                    toggles: toggles.map(t => ({ text: t.textContent.trim(), expanded: t.getAttribute('aria-expanded') })),
                    mediumListExists: Boolean(document.querySelector('[aria-label="Medium priority risks"]')),
                    lowListExists: Boolean(document.querySelector('[aria-label="Low priority risks"]')),
                  };
                })()""")
                assert risk_before["highVisibleCount"] > 0, risk_before
                assert all(t["expanded"] == "false" for t in risk_before["toggles"]), risk_before
                assert not risk_before["mediumListExists"] and not risk_before["lowListExists"], risk_before

                cdp_eval(ws, 61, """(() => {
                  const toggles = [...document.querySelectorAll('.risk-collapse-btn')];
                  toggles.forEach(t => { t.focus(); t.click(); });
                  return toggles.length;
                })()""")
                time.sleep(0.3)
                risk_after = cdp_eval(ws, 62, """(() => {
                  const lowCards = [...document.querySelectorAll('[aria-label="Low priority risks"] article')];
                  const lowHasCriticalRed = lowCards.some(c => c.classList.contains('review-card-missing'));
                  return {
                    toggles: [...document.querySelectorAll('.risk-collapse-btn')].map(t => ({ text: t.textContent.trim(), expanded: t.getAttribute('aria-expanded') })),
                    mediumListCount: document.querySelectorAll('[aria-label="Medium priority risks"] article').length,
                    lowListCount: lowCards.length,
                    lowHasCriticalRed,
                  };
                })()""")
                assert all(t["expanded"] == "true" for t in risk_after["toggles"]), risk_after
                assert not risk_after["lowHasCriticalRed"], risk_after
                print(json.dumps({"rev_state": rev_state, "risk_before": risk_before, "risk_after": risk_after}, indent=2))
                print("STAGE2_BROWSER_VERIFY_OK")
        finally:
            chrome.terminate()
            try:
                chrome.wait(timeout=3)
            except Exception:
                chrome.kill()


if __name__ == "__main__":
    main()

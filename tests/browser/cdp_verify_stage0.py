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

os.environ["LLM_ENABLED"] = "true"
os.environ["GROQ_API_KEY"] = "test-placeholder-groq-key"
os.environ["FRONTEND_DIST_DIR"] = str(ROOT / "frontend" / "dist")

import uvicorn
from websockets.sync.client import connect
import app.analyzer as analyzer
import app.main as main_mod
from app.schemas import LLMExtractedItem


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


def fake_groq_fabricated_quote(req_text, rep_text=None, replies_list=None, deadline_monotonic=None):
    return (
        [
            LLMExtractedItem(
                category="budget",
                field="budget",
                status="confirmed",
                quote="$5,000 fixed price",
                reason_code="explicit",
            )
        ],
        True,
        "openai/gpt-oss-20b",
        None,
        None,
    )


analyzer.extract_with_groq = fake_groq_fabricated_quote
analyzer.extract_with_gemini = lambda *a, **kw: ([], False, None, "skipped", "no_key")


def run_server():
    cfg = uvicorn.Config(main_mod.app, host="127.0.0.1", port=8012, log_level="warning")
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
            with urlopen("http://127.0.0.1:8012/health", timeout=1) as r:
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
                "--remote-debugging-port=9231",
                f"--user-data-dir={profile_dir}",
                "http://127.0.0.1:8012/",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            ws_url = None
            for _ in range(40):
                try:
                    with urlopen("http://127.0.0.1:9231/json/list", timeout=1) as r:
                        targets = json.loads(r.read().decode("utf-8"))
                        page_targets = [x for x in targets if x.get("type") == "page" and "127.0.0.1:8012" in x.get("url", "")]
                        if page_targets:
                            ws_url = page_targets[0]["webSocketDebuggerUrl"]
                            break
                except Exception:
                    time.sleep(0.25)
            if not ws_url:
                raise RuntimeError("Chrome CDP target did not open http://127.0.0.1:8012/")

            with connect(ws_url, open_timeout=5, close_timeout=2) as ws:
                ws.send(json.dumps({"id": 1, "method": "Runtime.enable"}))
                ws.recv()
                time.sleep(1.5)

                cdp_eval(ws, 2, """(() => {
                  const btns = [...document.querySelectorAll('button')];
                  const skip = btns.find(b => /Skip tour/i.test(b.textContent || ''));
                  if (skip) skip.click();
                  return Boolean(skip);
                })()""")
                time.sleep(0.2)

                cdp_eval(ws, 3, """(() => {
                  const ta = document.querySelector('textarea');
                  const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
                  setter.call(ta, 'Build a website for local shoppers.');
                  ta.dispatchEvent(new Event('input', { bubbles: true }));
                  return ta.value;
                })()""")
                time.sleep(0.2)

                cdp_eval(ws, 4, """(() => {
                  const btns = [...document.querySelectorAll('button')];
                  const analyze = btns.find(b => /Analyse message|Analyze message/i.test(b.textContent || '') && !b.disabled);
                  if (analyze) analyze.click();
                  return analyze ? analyze.textContent.trim() : null;
                })()""")

                state = None
                for step in range(40):
                    time.sleep(0.35)
                    state = cdp_eval(ws, 10 + step, """(() => {
                      const revTab = document.getElementById('tab-review');
                      if (revTab && revTab.getAttribute('aria-selected') !== 'true') {
                        revTab.click();
                        return null;
                      }
                      const expandBtn = [...document.querySelectorAll('button')].find(b => /Client wording with highlights/i.test(b.textContent || ''));
                      if (expandBtn && expandBtn.getAttribute('aria-expanded') === 'false') {
                        expandBtn.click();
                        return null;
                      }
                      const body = document.body.innerText || '';
                      if (!body.includes('AI extraction on') || !document.querySelector('.review-card-assumption')) return null;
                      const assumptions = [...document.querySelectorAll('.ui-status-assumption')].map(e => e.textContent.trim());
                      const reviewCards = [...document.querySelectorAll('.review-card-assumption')].map(e => e.innerText.trim());
                      const highlights = [...document.querySelectorAll('.quote-hl mark')].map(e => e.textContent.trim());
                      const hasFakeQuoteInDom = document.body.innerHTML.includes('$5,000 fixed price') || body.includes('$5,000 fixed price');
                      const hasFlag = body.toLowerCase().includes('quote not verified');
                      const hasAssumptionFilter = body.toLowerCase().includes('assumptions (1)');
                      return {
                        title: document.title,
                        assumptionBadgeCount: assumptions.length,
                        reviewCardCount: reviewCards.length,
                        highlights,
                        hlCount: highlights.length,
                        hasFakeQuoteInDom,
                        hasFlag,
                        hasAssumptionFilter,
                      };
                    })()""")
                    if state and state.get("reviewCardCount") == 1:
                        break

                print(json.dumps(state, indent=2))
                assert state and state["reviewCardCount"] == 1, f"Expected 1 Assumption card, got {state}"
                assert state["hasFlag"], "Expected 'quote not verified' warning in DOM"
                assert not state["hasFakeQuoteInDom"], "Fabricated quote MUST NOT appear in DOM"
                assert all("$5,000" not in h for h in state["highlights"]), "Fake quote MUST NOT be highlighted"
                print("BROWSER_VERIFY_OK")
        finally:
            chrome.terminate()
            try:
                chrome.wait(timeout=3)
            except Exception:
                chrome.kill()


if __name__ == "__main__":
    main()

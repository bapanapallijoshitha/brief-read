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
os.environ["GEMINI_API_KEY"] = "test-placeholder-gemini-key"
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


def fake_groq_fail(*a, **kw):
    return [], False, "openai/gpt-oss-20b", "Groq unavailable", "service_unavailable"


def fake_gemini_ok(req_text, rep_text=None, replies_list=None, deadline_monotonic=None):
    return (
        [
            LLMExtractedItem(
                category="deliverable",
                field="project_type",
                status="confirmed",
                quote="website",
                reason_code="explicit",
            )
        ],
        True,
        "gemini-3.6-flash",
        None,
        None,
    )


analyzer.extract_with_groq = fake_groq_fail
analyzer.extract_with_gemini = fake_gemini_ok


def run_server():
    cfg = uvicorn.Config(main_mod.app, host="127.0.0.1", port=8016, log_level="warning")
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
    return res["result"].get("value")


def main():
    chrome_bin = _find_chrome()
    threading.Thread(target=run_server, daemon=True).start()
    for _ in range(40):
        try:
            with urlopen("http://127.0.0.1:8016/health", timeout=1) as r:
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
                "--remote-debugging-port=9235",
                f"--user-data-dir={profile_dir}",
                "http://127.0.0.1:8016/",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            ws_url = None
            for _ in range(40):
                try:
                    with urlopen("http://127.0.0.1:9235/json/list", timeout=1) as r:
                        targets = json.loads(r.read().decode("utf-8"))
                        page_targets = [
                            x for x in targets
                            if x.get("type") == "page" and "127.0.0.1:8016" in x.get("url", "")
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
                cdp_call(ws, msg_id, "Emulation.setDeviceMetricsOverride", {
                    "width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False
                })
                msg_id += 1
                time.sleep(1.5)

                # Dismiss tour & verify first-time UX + 5.1 Stepper + 5.3 Samples
                initial_check = cdp_eval(ws, msg_id, """(() => {
                  const skip = [...document.querySelectorAll('button')].find(b => /Skip tour/i.test(b.textContent || ''));
                  if (skip) skip.click();
                  const stepLabels = [...document.querySelectorAll('.step-bar .step-pill')].map(el => el.textContent.replace(/^\\d+\\./, '').trim());
                  const sampleLabels = [...document.querySelectorAll('.example-card-btn strong')].map(el => el.textContent.trim());
                  const body = document.body.innerText || '';
                  return {
                    stepLabels,
                    sampleLabels,
                    hasIntro: body.includes('Turn client messages into verified briefs'),
                    hasEmptyState: body.includes('Paste a client message to see what is missing'),
                  };
                })()""")
                msg_id += 1
                assert initial_check["stepLabels"] == ["Analyse", "Clarify", "Track changes"], initial_check
                assert initial_check["sampleLabels"] == [
                    "Clear requirements",
                    "Missing budget",
                    "Vague requirements",
                    "Contradictory requirements",
                    "Scope-creep reply",
                    "No-change reply",
                ], initial_check
                assert initial_check["hasIntro"] and initial_check["hasEmptyState"], initial_check

                # 5.2 Error toast on empty Analyse + Esc to dismiss
                cdp_eval(ws, msg_id, """(() => {
                  const btn = [...document.querySelectorAll('button')].find(b => /Analyse message/i.test(b.textContent || ''));
                  btn.click();
                  return true;
                })()""")
                msg_id += 1
                time.sleep(0.2)
                toast_err = cdp_eval(ws, msg_id, """(() => {
                  const t = document.querySelector('.ui-toast');
                  return t ? { text: t.textContent, role: t.getAttribute('role'), live: t.getAttribute('aria-live') } : null;
                })()""")
                msg_id += 1
                assert toast_err and toast_err["role"] == "status" and toast_err["live"] == "polite", toast_err
                assert "Add a client message first" in toast_err["text"], toast_err

                cdp_call(ws, msg_id, "Input.dispatchKeyEvent", {"type": "keyDown", "key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27})
                msg_id += 1
                cdp_call(ws, msg_id, "Input.dispatchKeyEvent", {"type": "keyUp", "key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27})
                msg_id += 1
                time.sleep(0.2)
                toast_gone = cdp_eval(ws, msg_id, "document.querySelector('.ui-toast') === null")
                msg_id += 1
                assert toast_gone is True, "Esc key must dismiss toast"

                # 5.4 System theme default + dark media emulation + manual override persistence
                cdp_call(ws, msg_id, "Emulation.setEmulatedMedia", {
                    "features": [{"name": "prefers-color-scheme", "value": "dark"}]
                })
                msg_id += 1
                time.sleep(0.15)
                auto_dark_bg = cdp_eval(ws, msg_id, "getComputedStyle(document.body).backgroundColor")
                msg_id += 1
                assert auto_dark_bg == "rgb(11, 18, 32)", f"Expected dark background in Auto mode, got {auto_dark_bg}"

                # Switch manually to Light, reload, verify Light persists even when OS prefers dark
                cdp_eval(ws, msg_id, """(() => {
                  const lightBtn = [...document.querySelectorAll('.theme-btn')].find(b => /Light/i.test(b.title || b.textContent || ''));
                  lightBtn.click();
                  return true;
                })()""")
                msg_id += 1
                time.sleep(0.15)
                cdp_call(ws, msg_id, "Page.reload")
                msg_id += 1
                time.sleep(1.2)
                manual_light_bg = cdp_eval(ws, msg_id, "getComputedStyle(document.body).backgroundColor")
                msg_id += 1
                assert manual_light_bg == "rgb(246, 247, 251)", f"Manual Light override must persist, got {manual_light_bg}"

                # Reset theme back to Auto/light media
                cdp_call(ws, msg_id, "Emulation.setEmulatedMedia", {"features": []})
                msg_id += 1
                cdp_eval(ws, msg_id, """(() => {
                  const autoBtn = [...document.querySelectorAll('.theme-btn')].find(b => /Auto/i.test(b.title || b.textContent || ''));
                  autoBtn.click();
                  return true;
                })()""")
                msg_id += 1

                # 5.2 Provider fallback toast ("Groq unavailable; switched to Gemini")
                cdp_eval(ws, msg_id, """(() => {
                  const card = [...document.querySelectorAll('.example-card-btn')].find(b => /Vague requirements/i.test(b.textContent || ''));
                  card.click();
                  return true;
                })()""")
                msg_id += 1
                fallback_toast = None
                for _ in range(30):
                    time.sleep(0.2)
                    fallback_toast = cdp_eval(ws, msg_id, "document.querySelector('.ui-toast')?.textContent || null")
                    msg_id += 1
                    if fallback_toast and "Groq unavailable" in fallback_toast:
                        break
                assert fallback_toast and "Groq unavailable; switched to Gemini" in fallback_toast, fallback_toast

                # 5.3 Test Scope-creep reply (gives Added change) and No-change reply (all Unchanged, none Removed)
                cdp_eval(ws, msg_id, """(() => {
                  const trig = [...document.querySelectorAll('summary')].find(s => /Samples/i.test(s.textContent || ''));
                  if (trig) trig.click();
                  const btn = [...document.querySelectorAll('button')].find(b => b.textContent.trim() === 'Scope-creep reply');
                  btn.click();
                  return true;
                })()""")
                msg_id += 1
                creep_res = None
                for _ in range(30):
                    time.sleep(0.25)
                    creep_res = cdp_eval(ws, msg_id, """(() => {
                      const tbl = document.querySelector('table[aria-label="Scope change impact analysis"]');
                      if (!tbl) return null;
                      const badges = [...tbl.querySelectorAll('tbody tr .ui-badge')].map(b => b.textContent.trim());
                      return { badges, hasAdded: badges.includes('Added') };
                    })()""")
                    msg_id += 1
                    if creep_res and creep_res.get("hasAdded"):
                        break
                assert creep_res and creep_res["hasAdded"], creep_res

                cdp_eval(ws, msg_id, """(() => {
                  const btn = [...document.querySelectorAll('button')].find(b => b.textContent.trim() === 'No-change reply');
                  btn.click();
                  return true;
                })()""")
                msg_id += 1
                nochange_res = None
                for _ in range(30):
                    time.sleep(0.25)
                    nochange_res = cdp_eval(ws, msg_id, """(() => {
                      const scopePanel = document.querySelector('[aria-label="Check a later message"]');
                      if (!scopePanel) return null;
                      const txt = scopePanel.innerText || '';
                      if (!txt.includes('No-change') && !txt.includes('Unchanged:')) return null;
                      const badges = [...scopePanel.querySelectorAll('tbody tr .ui-badge')].map(b => b.textContent.trim());
                      return {
                        txt,
                        badges,
                        hasUnchangedBadge: txt.includes('Unchanged:') && !txt.includes('Unchanged: 0'),
                        zeroRemoved: txt.includes('Removed: 0') && !badges.includes('Removed'),
                      };
                    })()""")
                    msg_id += 1
                    if nochange_res and nochange_res.get("hasUnchangedBadge") and nochange_res.get("zeroRemoved"):
                        break
                assert nochange_res and nochange_res["hasUnchangedBadge"] and nochange_res["zeroRemoved"], nochange_res

                # 5.5 Status chips icon+text+aria-label + 5.6 No horizontal scroll at 360, 768, 1280 + conflict stacking
                cdp_eval(ws, msg_id, """(() => {
                  const btn = [...document.querySelectorAll('button')].find(b => b.textContent.trim() === 'Contradictory requirements');
                  btn.click();
                  return true;
                })()""")
                msg_id += 1
                for _ in range(30):
                    time.sleep(0.25)
                    ready = cdp_eval(ws, msg_id, """(() => {
                      const rev = document.getElementById('tab-review');
                      if (!rev) return false;
                      rev.click();
                      return Boolean(document.querySelector('.conflict-quotes-grid')) && Boolean(document.querySelector('.ui-status'));
                    })()""")
                    msg_id += 1
                    if ready:
                        break

                chip_check = cdp_eval(ws, msg_id, """(() => {
                  const chips = [...document.querySelectorAll('.ui-status')];
                  return {
                    count: chips.length,
                    allValid: chips.length > 0 && chips.every(c => Boolean(c.querySelector('svg')) && (c.textContent || '').trim().length > 0 && (c.getAttribute('aria-label') || '').startsWith('Status: ')),
                  };
                })()""")
                msg_id += 1
                assert chip_check["allValid"], chip_check

                viewport_results = {}
                for width in (360, 768, 1280):
                    cdp_call(ws, msg_id, "Emulation.setDeviceMetricsOverride", {
                        "width": width, "height": 800, "deviceScaleFactor": 1, "mobile": width < 768
                    })
                    msg_id += 1
                    time.sleep(0.25)
                    if width < 960:
                        cdp_eval(ws, msg_id, """(() => {
                          const seg = [...document.querySelectorAll('.mobile-seg-btn')].find(b => b.textContent.trim() === 'Review');
                          if (seg) seg.click();
                          return true;
                        })()""")
                        msg_id += 1
                        time.sleep(0.15)
                    vp = cdp_eval(ws, msg_id, """(() => {
                      const grid = document.querySelector('.conflict-quotes-grid');
                      const cols = grid ? getComputedStyle(grid).gridTemplateColumns.split(' ').filter(Boolean).length : 0;
                      return {
                        scrollWidth: document.documentElement.scrollWidth,
                        innerWidth: window.innerWidth,
                        overflow: document.documentElement.scrollWidth > window.innerWidth,
                        conflictCols: cols,
                      };
                    })()""")
                    msg_id += 1
                    assert not vp["overflow"], f"Horizontal overflow at {width}px: {vp}"
                    if width == 360:
                        assert vp["conflictCols"] == 1, f"Conflicts must stack on 360px mobile: {vp}"
                    if width == 1280:
                        assert vp["conflictCols"] == 2, f"Conflicts must be 2 columns on 1280px desktop: {vp}"
                    viewport_results[str(width)] = vp

                print(json.dumps({
                    "stepper": initial_check["stepLabels"],
                    "samples": initial_check["sampleLabels"],
                    "fallback_toast": fallback_toast,
                    "scope_creep_badges": creep_res["badges"],
                    "no_change_zero_removed": nochange_res["zeroRemoved"],
                    "chip_check": chip_check,
                    "viewports": viewport_results,
                }, indent=2))
                print("STAGE5_BROWSER_VERIFY_OK")
        finally:
            chrome.terminate()
            try:
                chrome.wait(timeout=3)
            except Exception:
                chrome.kill()


if __name__ == "__main__":
    main()

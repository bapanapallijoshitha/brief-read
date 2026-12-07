"""Convenience launcher that runs both BriefReady FastAPI backend and Vite frontend together."""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> int:
    python_exe = ROOT / "backend" / ".venv" / "Scripts" / "python.exe"
    if not python_exe.exists():
        python_exe = Path(sys.executable)

    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"

    backend_proc = subprocess.Popen(
        [
            str(python_exe),
            "-m",
            "uvicorn",
            "app.main:app",
            "--app-dir",
            str(ROOT / "backend"),
            "--reload",
            "--port",
            "8000",
        ],
        cwd=str(ROOT),
    )

    frontend_proc = subprocess.Popen(
        [npm_cmd, "run", "dev", "--prefix", str(ROOT / "frontend")],
        cwd=str(ROOT),
    )

    print("\nBriefReady is starting:")
    print("  Frontend UI : http://localhost:5173")
    print("  Backend API : http://127.0.0.1:8000/health\n")
    print("Press Ctrl+C to stop both servers.\n")

    try:
        while True:
            if backend_proc.poll() is not None:
                return backend_proc.returncode or 1
            if frontend_proc.poll() is not None:
                return frontend_proc.returncode or 1
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopping BriefReady servers...")
    finally:
        for proc in (frontend_proc, backend_proc):
            if proc.poll() is None:
                try:
                    proc.terminate()
                except Exception:
                    pass
        time.sleep(0.5)
        for proc in (frontend_proc, backend_proc):
            if proc.poll() is None:
                try:
                    proc.kill()
                except Exception:
                    pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

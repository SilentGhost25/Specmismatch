"""ConstructGraph Pro - Unified Single-Command Development & Production Runner.

Launches both FastAPI backend (:8000) and React/Vite frontend (:5173) in one process,
streams interleaved prefixed telemetry logs, and guarantees clean process tree
termination on Windows and Linux when Ctrl+C is pressed.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

# ANSI Color codes for telemetry streams
CYAN = "\033[96m"
MAGENTA = "\033[95m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"

ROOT_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = ROOT_DIR / "frontend"
VENV_PYTHON = ROOT_DIR / ".venv" / "Scripts" / "python.exe"
if not VENV_PYTHON.exists():
    VENV_PYTHON = ROOT_DIR / ".venv" / "bin" / "python"
if not VENV_PYTHON.exists():
    VENV_PYTHON = Path(sys.executable)


def stream_output(process: subprocess.Popen, prefix: str, color: str) -> None:
    """Reads stdout of a subprocess line-by-line and prints with a colored prefix."""
    if process.stdout is None:
        return
    try:
        for line in iter(process.stdout.readline, ""):
            if not line:
                break
            cleaned = line.rstrip()
            if cleaned:
                print(f"{color}[{prefix}]{RESET} {cleaned}", flush=True)
    except Exception:
        pass


def kill_process_tree(proc: subprocess.Popen | None) -> None:
    """Forcefully terminates the process and all child sub-processes."""
    if proc is None or proc.poll() is not None:
        return
    pid = proc.pid
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            proc.terminate()
            proc.wait(timeout=2)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def main() -> int:
    # Enable ANSI escape sequences on Windows console
    if sys.platform == "win32":
        os.system("")

    print(f"\n{BOLD}{CYAN}======================================================================{RESET}")
    print(f"{BOLD}{GREEN} ConstructGraph Pro - Unified Dual Runner{RESET}")
    print(f"{BOLD}{CYAN}======================================================================{RESET}")
    print(f" Root Directory:     {ROOT_DIR}")
    print(f" Python Interpreter: {VENV_PYTHON}")
    print(f" Backend Endpoint:   {BOLD}http://localhost:8000{RESET}")
    print(f" OpenAPI Docs:       {BOLD}http://localhost:8000/docs{RESET}")
    print(f" Frontend UI:        {BOLD}http://localhost:5173{RESET}")
    print(f"{BOLD}{CYAN}======================================================================{RESET}")
    print(f"{YELLOW}Press Ctrl+C to terminate both servers cleanly.{RESET}\n")

    # Pre-flight check
    if not (FRONTEND_DIR / "node_modules").exists():
        print(f"{YELLOW}[WARN] frontend/node_modules not found. Running npm install...{RESET}")
        subprocess.run(["npm", "install"], cwd=str(FRONTEND_DIR), shell=True, check=True)

    # 1. Start FastAPI Backend
    backend_cmd = [
        str(VENV_PYTHON),
        "-m",
        "uvicorn",
        "specmismatch.api.app:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
        "--reload",
    ]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT_DIR / "src")

    backend_proc = subprocess.Popen(
        backend_cmd,
        cwd=str(ROOT_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        env=env,
    )

    # 2. Start Vite Frontend
    frontend_cmd = ["npm", "run", "dev", "--", "--host"]
    frontend_proc = subprocess.Popen(
        frontend_cmd,
        cwd=str(FRONTEND_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        shell=True,
    )

    # Launch daemon logging threads
    t_back = threading.Thread(
        target=stream_output, args=(backend_proc, "BACKEND", CYAN), daemon=True
    )
    t_front = threading.Thread(
        target=stream_output, args=(frontend_proc, "FRONTEND", MAGENTA), daemon=True
    )
    t_back.start()
    t_front.start()

    def shutdown(signum=None, frame=None):
        print(f"\n{BOLD}{YELLOW}[SHUTDOWN] Terminating servers cleanly...{RESET}")
        kill_process_tree(backend_proc)
        kill_process_tree(frontend_proc)
        print(f"{BOLD}{GREEN}[SHUTDOWN] All processes stopped.{RESET}\n")
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, shutdown)

    # Keep alive while checking child health
    try:
        while True:
            time.sleep(0.5)
            if backend_proc.poll() is not None:
                print(f"{RED}[FATAL] Backend exited prematurely with code {backend_proc.poll()}{RESET}")
                shutdown()
            if frontend_proc.poll() is not None:
                print(f"{RED}[FATAL] Frontend exited prematurely with code {frontend_proc.poll()}{RESET}")
                shutdown()
    except KeyboardInterrupt:
        shutdown()

    return 0


if __name__ == "__main__":
    sys.exit(main())

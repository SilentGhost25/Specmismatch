"""ConstructGraph Pro - Unified Single-Command Development & Production Runner.

Launches both FastAPI backend (:8000) and React/Vite frontend (:5173) in one process,
streams interleaved prefixed telemetry logs, and guarantees clean process tree
termination on Windows and Linux when Ctrl+C is pressed.
"""

from __future__ import annotations

import os
import signal
import socket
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
if not VENV_PYTHON.exists() and Path(r"C:\Python314\python.exe").exists():
    VENV_PYTHON = Path(r"C:\Python314\python.exe")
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


def get_free_port(start_port: int) -> int:
    """Find the next available TCP port starting from start_port."""
    port = start_port
    while port < 65535:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                port += 1
    raise RuntimeError("No available TCP port found")


def main() -> int:
    # Enable ANSI escape sequences on Windows console
    if sys.platform == "win32":
        os.system("")

    backend_port = int(os.environ.get("BACKEND_PORT", get_free_port(8000)))
    frontend_port = int(os.environ.get("VITE_PORT", get_free_port(backend_port + 1 if backend_port >= 5173 else 5173)))

    print(f"\n{BOLD}{CYAN}======================================================================{RESET}")
    print(f"{BOLD}{GREEN} SpecMismatch / ConstructGraph Pro — Unified Dual Runner (Dynamic Ports){RESET}")
    print(f"{MAGENTA}  ✦ UI Engine:  Industrial Precision Glass, Bento Cards & Design Tokens{RESET}")
    print(f"{MAGENTA}  ✦ Features:   3D Twin · Revision Intelligence · What-If Simulator · RFI Studio{RESET}")
    print(f"{BOLD}{CYAN}======================================================================{RESET}")
    print(f" Root Directory:     {ROOT_DIR}")
    print(f" Python Interpreter: {VENV_PYTHON}")
    print(f" Backend Endpoint:   {BOLD}http://localhost:{backend_port}{RESET}")
    print(f" OpenAPI Docs:       {BOLD}http://localhost:{backend_port}/docs{RESET}")
    print(f" Frontend UI:        {BOLD}{CYAN}http://localhost:{frontend_port}{RESET}")
    print(f"{BOLD}{CYAN}======================================================================{RESET}")
    print(f"{YELLOW}Press Ctrl+C to terminate both servers cleanly.{RESET}\n")

    # Pre-flight check & automatic freshness verification
    if not (FRONTEND_DIR / "node_modules").exists():
        print(f"{YELLOW}[WARN] frontend/node_modules not found. Running npm install...{RESET}")
        subprocess.run(["npm", "install"], cwd=str(FRONTEND_DIR), shell=True, check=True)

    rebuild_needed = (
        not (FRONTEND_DIR / "dist" / "index.html").exists()
        or "--build" in sys.argv
        or "--rebuild" in sys.argv
    )
    if not rebuild_needed and (FRONTEND_DIR / "dist" / "index.html").exists():
        dist_mtime = (FRONTEND_DIR / "dist" / "index.html").stat().st_mtime
        for p in (FRONTEND_DIR / "src").rglob("*"):
            if p.is_file() and p.stat().st_mtime > dist_mtime:
                rebuild_needed = True
                break

    if rebuild_needed:
        print(f"{CYAN}[BUILD] Compiling updated Industrial Precision Glass & Radix UI frontend assets...{RESET}")
        subprocess.run(["npm", "run", "build"], cwd=str(FRONTEND_DIR), shell=True, check=True)

    # 1. Start FastAPI Backend
    backend_cmd = [
        str(VENV_PYTHON),
        "-m",
        "uvicorn",
        "specmismatch.api.app:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(backend_port),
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
    if sys.platform == "win32":
        frontend_cmd = f"npm.cmd run dev -- --host 127.0.0.1 --port {frontend_port}"
    else:
        frontend_cmd = ["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", str(frontend_port)]
    f_env = os.environ.copy()
    f_env["VITE_PORT"] = str(frontend_port)
    f_env["VITE_BACKEND_PORT"] = str(backend_port)

    frontend_proc = subprocess.Popen(
        frontend_cmd,
        cwd=str(FRONTEND_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        shell=True,
        env=f_env,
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

    # Automatically open default web browser at the frontend address
    def open_browser_delayed(url: str):
        time.sleep(2.0)
        import webbrowser
        try:
            webbrowser.open(url)
        except Exception:
            pass

    threading.Thread(target=open_browser_delayed, args=(f"http://localhost:{frontend_port}",), daemon=True).start()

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

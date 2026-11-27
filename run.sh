#!/usr/bin/env bash
# ==============================================================================
# SpecMismatch / ConstructGraph Pro — Dynamic Port Unified Application Runner
# Modernized UI: Industrial Precision Glass + Bento Cards + 3D Twin & Decision Simulator
# ==============================================================================
# Finds available dynamic ports for both Backend (FastAPI) and Frontend (Vite),
# configures the proxy automatically, and launches both services in parallel.
# Handles graceful shutdown on SIGINT / SIGTERM (Ctrl+C).
# ==============================================================================

set -euo pipefail

# ANSI Colors
CYAN='\033[0;36m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
PURPLE='\033[0;35m'
NC='\033[0m'
BOLD='\033[1m'

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$SCRIPT_DIR"
FRONTEND_DIR="$ROOT_DIR/frontend"

# Determine Python binary: if in WSL and host Python has packages, prefer Windows python.exe or local python
if command -v python.exe &>/dev/null && python.exe -m uvicorn --version &>/dev/null; then
    PYTHON_BIN="python.exe"
elif [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
    PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
elif [[ -x "$ROOT_DIR/.venv/Scripts/python.exe" ]]; then
    PYTHON_BIN="$ROOT_DIR/.venv/Scripts/python.exe"
elif command -v python3 &>/dev/null && python3 -m uvicorn --version &>/dev/null; then
    PYTHON_BIN="python3"
elif command -v python &>/dev/null; then
    PYTHON_BIN="python"
else
    PYTHON_BIN="python3"
fi

# Function to automatically open the browser across OS / WSL / Windows
open_browser() {
    local url="$1"
    (
        sleep 2
        if command -v wslview &>/dev/null; then
            wslview "$url" &>/dev/null || true
        elif command -v cmd.exe &>/dev/null; then
            cmd.exe /c start "" "$url" &>/dev/null || true
        elif command -v xdg-open &>/dev/null; then
            xdg-open "$url" &>/dev/null || true
        elif command -v open &>/dev/null; then
            open "$url" &>/dev/null || true
        fi
    ) &
}

# Function to find next available dynamic TCP port
find_free_port() {
    local start_port="$1"
    "$PYTHON_BIN" -c "
import socket
def check_port(p):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(('127.0.0.1', p))
            return True
        except OSError:
            return False

port = $start_port
while port < 65535:
    if check_port(port):
        print(port)
        break
    port += 1
"
}

# Determine npm / node command: if in WSL and node_modules was installed in Windows, use npm.cmd or install rollup linux binary
NPM_CMD="npm"
if [[ -f "/proc/version" ]] && grep -qi "microsoft" /proc/version; then
    # Running inside WSL
    if ! "$PYTHON_BIN" -m uvicorn --version &>/dev/null && command -v python.exe &>/dev/null; then
        PYTHON_BIN="python.exe"
    fi
    if [[ ! -d "$FRONTEND_DIR/node_modules/@rollup/rollup-linux-x64-gnu" ]] && command -v npm.cmd &>/dev/null; then
        NPM_CMD="npm.cmd"
    fi
fi

# Verify frontend dependencies
if [[ ! -d "$FRONTEND_DIR/node_modules" ]]; then
    echo -e "${YELLOW}[WARN] node_modules missing. Installing frontend packages...${NC}"
    (cd "$FRONTEND_DIR" && $NPM_CMD install)
elif [[ "$NPM_CMD" == "npm" && -f "/proc/version" && ! -d "$FRONTEND_DIR/node_modules/@rollup/rollup-linux-x64-gnu" ]]; then
    echo -e "${YELLOW}[INFO] Installing missing Linux Rollup binary for WSL...${NC}"
    (cd "$FRONTEND_DIR" && npm install --save-optional @rollup/rollup-linux-x64-gnu)
fi

# Ensure modern production UI assets are built if missing
if [[ ! -d "$FRONTEND_DIR/dist" ]]; then
    echo -e "${CYAN}[BUILD] Compiling modern Liquid Glass & Radix UI frontend assets...${NC}"
    (cd "$FRONTEND_DIR" && $NPM_CMD run build)
fi

echo -e "\n${BOLD}${CYAN}======================================================================${NC}"
echo -e "${BOLD}${GREEN} SpecMismatch — Dynamic Port Unified Application Runner${NC}"
echo -e "${PURPLE}  ✦ UI Engine:  SwiftUI Liquid Glass & Radix UI Design Tokens${NC}"
echo -e "${PURPLE}  ✦ Features:   2D-to-3D Twin · Material Substitution · RFI Studio${NC}"
echo -e "${BOLD}${CYAN}======================================================================${NC}"

# Find free dynamic ports
BACKEND_PORT=$(find_free_port "${BACKEND_PORT:-8000}")
FRONTEND_PORT=$(find_free_port "${FRONTEND_PORT:-5173}")
if [[ "$FRONTEND_PORT" -eq "$BACKEND_PORT" ]]; then
    FRONTEND_PORT=$(find_free_port "$((BACKEND_PORT + 1))")
fi

echo -e " Root Directory:     ${ROOT_DIR}"
echo -e " Python Binary:      ${PYTHON_BIN}"
echo -e " Backend Port:       ${BOLD}${GREEN}${BACKEND_PORT}${NC}"
echo -e " Frontend Port:      ${BOLD}${GREEN}${FRONTEND_PORT}${NC}"
echo -e " Backend API:        ${BOLD}http://localhost:${BACKEND_PORT}${NC}"
echo -e " Swagger API Docs:   ${BOLD}http://localhost:${BACKEND_PORT}/docs${NC}"
echo -e " Web Interface (UI): ${BOLD}${CYAN}http://localhost:${FRONTEND_PORT}${NC}"
echo -e "${BOLD}${CYAN}======================================================================${NC}"
echo -e "${YELLOW}Press Ctrl+C to stop all servers.${NC}\n"

# Track child PIDs
BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
    echo -e "\n${YELLOW}[SHUTDOWN] Stopping services...${NC}"
    if [[ -n "$FRONTEND_PID" ]] && kill -0 "$FRONTEND_PID" 2>/dev/null; then
        kill "$FRONTEND_PID" 2>/dev/null || true
    fi
    if [[ -n "$BACKEND_PID" ]] && kill -0 "$BACKEND_PID" 2>/dev/null; then
        kill "$BACKEND_PID" 2>/dev/null || true
    fi
    echo -e "${GREEN}[SHUTDOWN] All services stopped.${NC}\n"
    exit 0
}

trap cleanup SIGINT SIGTERM EXIT

# 1. Launch FastAPI Backend
export PYTHONPATH="$ROOT_DIR/src"
"$PYTHON_BIN" -m uvicorn specmismatch.api.app:app \
    --host "127.0.0.1" \
    --port "$BACKEND_PORT" \
    2>&1 | sed "s/^/[BACKEND] /" &
BACKEND_PID=$!

# 2. Launch Vite Frontend with dynamic ports passed into Vite config
export VITE_PORT="$FRONTEND_PORT"
export VITE_BACKEND_PORT="$BACKEND_PORT"

(cd "$FRONTEND_DIR" && $NPM_CMD run dev -- --host "127.0.0.1" --port "$FRONTEND_PORT") \
    2>&1 | sed "s/^/[FRONTEND] /" &
FRONTEND_PID=$!

# 3. Automatically launch the browser at the dynamic frontend URL
open_browser "http://localhost:${FRONTEND_PORT}"

# Wait for background processes
wait "$BACKEND_PID" "$FRONTEND_PID"

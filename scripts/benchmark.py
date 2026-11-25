"""Hardware benchmark. Run first on each team laptop:  python scripts/benchmark.py

Writes reports/benchmark_<hostname>.json. Paste the printed summary back into the chat.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import socket
import time
from pathlib import Path


def _try(fn):
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001 - benchmark must never crash
        return f"unavailable ({type(exc).__name__}: {exc})"


def _ram_gb():
    import psutil
    return round(psutil.virtual_memory().total / 2**30, 1)


def _torch_info():
    import torch
    info = {"torch": torch.__version__, "cuda_available": torch.cuda.is_available()}
    a = torch.randn(2048, 2048)
    a @ a  # warm-up
    t0 = time.perf_counter()
    for _ in range(20):
        a @ a
    info["cpu_matmul_2048x20_s"] = round(time.perf_counter() - t0, 3)
    if torch.cuda.is_available():
        p = torch.cuda.get_device_properties(0)
        info.update(gpu=p.name, vram_gb=round(p.total_memory / 2**30, 1))
        b = torch.randn(2048, 2048, device="cuda")
        for _ in range(3):  # warm-up: first CUDA call includes one-off start-up cost
            b @ b
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        for _ in range(20):
            b @ b
        torch.cuda.synchronize()
        info["gpu_matmul_2048x20_s"] = round(time.perf_counter() - t0, 3)
    return info


def main() -> None:
    result = {
        "host": socket.gethostname(), "os": platform.platform(), "python": platform.python_version(),
        "cpu_threads": os.cpu_count(), "ram_gb": _try(_ram_gb),
        "disk_free_gb": round(shutil.disk_usage(Path.cwd()).free / 2**30, 1),
        "tesseract_on_path": shutil.which("tesseract"),
        "torch": _try(_torch_info),
        "opencv": _try(lambda: __import__("cv2").__version__),
    }
    out = Path("reports")
    out.mkdir(exist_ok=True)
    (out / f"benchmark_{result['host']}.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

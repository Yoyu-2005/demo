"""Run the API (:8000) and the web app (:5173) together; Ctrl+C stops both."""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = os.name == "nt"


def stop(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    if WINDOWS:  # terminate() would orphan the reloader and node children.
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True, check=False)
    else:
        process.terminate()


def main() -> int:
    backend = ROOT / "backend"
    python = backend / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
    npm = shutil.which("npm")
    if not python.exists() or npm is None:
        print("Run `make install` first.")
        return 1
    processes = [
        subprocess.Popen(
            [str(python), "-m", "uvicorn", "app.main:app", "--reload", "--reload-dir", "app", "--port", "8000"],
            cwd=backend,
        ),
        subprocess.Popen([npm, "run", "dev"], cwd=ROOT / "frontend"),
    ]
    try:
        while all(process.poll() is None for process in processes):
            time.sleep(0.5)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for process in processes:
            stop(process)


if __name__ == "__main__":
    sys.exit(main())

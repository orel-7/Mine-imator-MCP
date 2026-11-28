from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
from .server import run

STATUS_FILE = Path(".mineimator_ai_server.json")
def main() -> None:
    parser = argparse.ArgumentParser(description="Mine-imator AI Bridge (no web UI)")
    parser.add_argument("command", choices=["serve", "status"], nargs="?", default="serve")
    args = parser.parse_args()
    if args.command == "status":
        if not STATUS_FILE.exists(): print("stopped"); return
        try:
            pid = json.loads(STATUS_FILE.read_text())["pid"]
            os.kill(pid, 0); print(f"running (pid {pid})")
        except (OSError, ValueError, KeyError):
            STATUS_FILE.unlink(missing_ok=True); print("stopped")
        return
    STATUS_FILE.write_text(json.dumps({"pid": os.getpid()}))
    try: run()
    finally: STATUS_FILE.unlink(missing_ok=True)

if __name__ == "__main__": main()

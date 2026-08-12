from __future__ import annotations

import argparse
import os
import signal
import threading
import webbrowser
from pathlib import Path

from vale.common.config import load_config
from vale.control_room.runtime import ControlRoomRuntime
from vale.control_room.server import ControlRoomServer
from vale.vision.camera_selection import read_camera_index


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="VALE v0.8.1 Control Room 2.0")
    parser.add_argument("--config", default="config/default.yaml")
    parser.add_argument("--camera", type=int)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    return parser


def load_environment(path: str | Path = ".env") -> None:
    source = Path(path)
    if not source.is_file():
        return
    for line in source.read_text(encoding="utf-8").splitlines():
        cleaned = line.strip()
        if not cleaned or cleaned.startswith("#") or "=" not in cleaned:
            continue
        key, value = cleaned.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def main() -> None:
    args = _parser().parse_args()
    load_environment()
    config = load_config(args.config)
    saved = read_camera_index()
    camera_index = args.camera if args.camera is not None else saved
    if camera_index is None:
        camera_index = config.app.camera_index
    runtime = ControlRoomRuntime(config, camera_index)
    server = ControlRoomServer((args.host, args.port), runtime)
    runtime.start()
    url = f"http://{args.host}:{server.server_address[1]}"
    print(f"VALE CONTROL ROOM: {url}")
    print("Zamknięcie: Ctrl+C")
    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()

    stopping = False

    def stop(_signum: int, _frame: object) -> None:
        nonlocal stopping
        if not stopping:
            stopping = True
            threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGINT, stop)
    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        server.server_close()
        runtime.close()


if __name__ == "__main__":
    main()

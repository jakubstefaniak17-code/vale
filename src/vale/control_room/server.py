from __future__ import annotations

import json
import mimetypes
import queue
import time
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from vale.control_room.runtime import ControlRoomRuntime


class ControlRoomServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        address: tuple[str, int],
        runtime: ControlRoomRuntime,
        static_directory: str | Path | None = None,
    ) -> None:
        self.runtime = runtime
        self.static_directory = (
            Path(__file__).parent / "static" if static_directory is None else Path(static_directory)
        )
        super().__init__(address, ControlRoomHandler)


class ControlRoomHandler(BaseHTTPRequestHandler):
    server: ControlRoomServer

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/state":
            self._json(self.server.runtime.snapshot().to_dict())
            return
        if path == "/api/profile":
            self._json(asdict(self.server.runtime.profile()))
            return
        if path == "/api/compute-mode":
            self._json({"mode": self.server.runtime.compute_mode().value})
            return
        if path == "/api/events":
            self._events()
            return
        if path == "/api/camera.jpg":
            self._camera()
            return
        if path == "/api/camera.mjpg":
            self._camera_stream()
            return
        self._static(path)

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        try:
            body = self._body()
            if path == "/api/chat":
                accepted = self.server.runtime.submit_text(str(body.get("text", "")))
                self._json(
                    {"accepted": accepted},
                    HTTPStatus.ACCEPTED if accepted else HTTPStatus.BAD_REQUEST,
                )
                return
            if path == "/api/microphone":
                self._json(self.server.runtime.toggle_microphone(bool(body.get("active", True))))
                return
            if path == "/api/stop":
                self.server.runtime.stop_response()
                self._json({"stopped": True})
                return
            if path == "/api/privacy":
                active = bool(body.get("active", True))
                self.server.runtime.set_privacy(active)
                self._json({"active": active})
                return
            if path == "/api/scenario":
                self.server.runtime.trigger_scenario(
                    str(body.get("name", "")), str(body.get("text", ""))
                )
                self._json({"triggered": str(body.get("name", ""))})
                return
            if path == "/api/profile":
                self._json(asdict(self.server.runtime.update_profile(body)))
                return
            if path == "/api/client-metrics":
                self.server.runtime.update_client_metrics(
                    float(body.get("fps", 0.0)),
                    float(body.get("render_ms", 0.0)),
                    float(body.get("renders_hz", 0.0)),
                    float(body.get("frame_variance_ms2", 0.0)),
                    int(body.get("dropped_frames", 0)),
                    float(body.get("pose_error_deg", 0.0)),
                    bool(body.get("pose_stable", True)),
                )
                self._json({"accepted": True})
                return
            if path == "/api/motion/solve":
                self._json(self.server.runtime.solve_head_target(body))
                return
            if path == "/api/compute-mode":
                selected = self.server.runtime.set_compute_mode(str(body.get("mode", "")))
                self._json({"mode": selected.value})
                return
            if path == "/api/profile/reset":
                self._json(asdict(self.server.runtime.reset_profile()))
                return
            if path == "/api/profile/save":
                self.server.runtime.save_profile()
                self._json({"saved": True})
                return
            if path == "/api/profile/load":
                self._json(asdict(self.server.runtime.load_profile()))
                return
            self.send_error(HTTPStatus.NOT_FOUND)
        except (ValueError, json.JSONDecodeError) as exc:
            self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._json({"error": f"{type(exc).__name__}: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def log_message(self, format: str, *args: object) -> None:
        del format, args

    def _json(self, payload: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def _body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(min(length, 1_000_000))
        if not raw:
            return {}
        value = json.loads(raw.decode("utf-8"))
        if not isinstance(value, dict):
            raise ValueError("JSON body must be an object")
        return value

    def _events(self) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        subscription = self.server.runtime.events.subscribe()
        try:
            initial = json.dumps(
                self.server.runtime.snapshot().to_dict(), ensure_ascii=False
            ).encode("utf-8")
            self.wfile.write(b"event: state\ndata: " + initial + b"\n\n")
            self.wfile.flush()
            while True:
                try:
                    event = subscription.channel.get(timeout=12.0)
                    payload = json.dumps(event.payload, ensure_ascii=False).encode("utf-8")
                    name = event.type.replace(" ", "-").encode("ascii", errors="ignore")
                    self.wfile.write(b"event: " + name + b"\ndata: " + payload + b"\n\n")
                except queue.Empty:
                    self.wfile.write(b": heartbeat\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            subscription.close()

    def _camera(self) -> None:
        jpeg = self.server.runtime.camera_jpeg()
        if jpeg is None:
            self.send_error(HTTPStatus.SERVICE_UNAVAILABLE, "Camera frame not ready")
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(jpeg)))
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.end_headers()
        try:
            self.wfile.write(jpeg)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Replacing the browser image source may cancel an in-flight frame request.
            # This is a normal client lifecycle event, not a runtime failure.
            return

    def _camera_stream(self) -> None:
        boundary = b"vale-frame"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=vale-frame")
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.end_headers()
        try:
            while True:
                jpeg = self.server.runtime.camera_jpeg()
                if jpeg is not None:
                    self.wfile.write(b"--" + boundary + b"\r\n")
                    self.wfile.write(b"Content-Type: image/jpeg\r\n")
                    self.wfile.write(f"Content-Length: {len(jpeg)}\r\n\r\n".encode())
                    self.wfile.write(jpeg + b"\r\n")
                    self.wfile.flush()
                time.sleep(1.0 / 25.0)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _static(self, request_path: str) -> None:
        name = "index.html" if request_path in {"", "/"} else request_path.lstrip("/")
        candidate = (self.server.static_directory / name).resolve()
        root = self.server.static_directory.resolve()
        if root not in candidate.parents and candidate != root:
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if not candidate.is_file():
            candidate = root / "index.html"
        data = candidate.read_bytes()
        mime = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{mime}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

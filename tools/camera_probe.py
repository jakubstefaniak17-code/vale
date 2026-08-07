from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass

import cv2


@dataclass(frozen=True, slots=True)
class ProbeResult:
    index: int
    backend: str
    width: int
    height: int
    fps: float


def _backends() -> tuple[tuple[int, str], ...]:
    if sys.platform == "win32":
        return ((cv2.CAP_DSHOW, "DirectShow"), (cv2.CAP_MSMF, "Media Foundation"))
    return ((cv2.CAP_ANY, "automatic"),)


def probe_index(index: int) -> tuple[ProbeResult | None, cv2.VideoCapture | None]:
    for backend, name in _backends():
        capture = cv2.VideoCapture(index, backend)
        if not capture.isOpened():
            capture.release()
            continue
        ok = False
        frame = None
        for _ in range(8):
            ok, frame = capture.read()
            if ok and frame is not None:
                break
            time.sleep(0.04)
        if ok and frame is not None:
            height, width = frame.shape[:2]
            result = ProbeResult(index, name, width, height, capture.get(cv2.CAP_PROP_FPS))
            return result, capture
        capture.release()
    return None, None


def main() -> None:
    parser = argparse.ArgumentParser(description="Probe cameras for VALE Motion Lab")
    parser.add_argument("--max-index", type=int, default=8)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    found: list[tuple[ProbeResult, cv2.VideoCapture]] = []
    try:
        for index in range(max(1, args.max_index + 1)):
            result, capture = probe_index(index)
            if result is None or capture is None:
                print(f"[{index}] unavailable")
                continue
            print(
                f"[{index}] {result.backend}: {result.width}x{result.height}, FPS={result.fps:.1f}"
            )
            found.append((result, capture))
        if args.preview:
            for result, capture in found:
                while True:
                    ok, frame = capture.read()
                    if not ok or frame is None:
                        break
                    cv2.putText(
                        frame, f"CAMERA INDEX {result.index}", (20, 35), 0, 0.8, (0, 255, 255), 2
                    )
                    cv2.imshow("VALE Camera Probe - Q next", frame)
                    if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                        break
    finally:
        for _result, capture in found:
            capture.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

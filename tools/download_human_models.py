from __future__ import annotations

import argparse
import hashlib
import shutil
import urllib.request
from pathlib import Path

MODELS = {
    "pose_landmarker_lite.task": (
        "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
        "pose_landmarker_lite/float16/1/pose_landmarker_lite.task"
    ),
    "hand_landmarker.task": (
        "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
        "hand_landmarker/float16/1/hand_landmarker.task"
    ),
}


def download_models(directory: Path, force: bool = False) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    downloaded: list[Path] = []
    for filename, url in MODELS.items():
        destination = directory / filename
        if destination.is_file() and destination.stat().st_size > 1024 and not force:
            downloaded.append(destination)
            continue
        temporary = destination.with_suffix(".download")
        request = urllib.request.Request(url, headers={"User-Agent": "VALE/0.3.0"})
        with urllib.request.urlopen(request, timeout=60) as response, temporary.open("wb") as out:
            shutil.copyfileobj(response, out)
        if temporary.stat().st_size <= 1024:
            temporary.unlink(missing_ok=True)
            raise RuntimeError(f"Downloaded model is unexpectedly small: {url}")
        temporary.replace(destination)
        downloaded.append(destination)
    return downloaded


def main() -> None:
    parser = argparse.ArgumentParser(description="Download official local MediaPipe models")
    parser.add_argument("--directory", type=Path, default=Path("models/human"))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    for path in download_models(args.directory, args.force):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
        print(f"MODEL OK: {path} ({path.stat().st_size} bytes, sha256={digest})")


if __name__ == "__main__":
    main()

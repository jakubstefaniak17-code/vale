from __future__ import annotations

import gc
import json
import time
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from vale.scene.models import BoundingBox, Evidence, EvidenceType, ObjectDetection, RelativeDepth


def _load_processor(factory: Any, model_source: str) -> Any:
    """Normalize optional Transformers factories across typed and untyped releases."""
    return factory.from_pretrained(model_source)


@dataclass(frozen=True, slots=True)
class LocalInferenceMetrics:
    model: str
    device: str
    latency_ms: float
    actual_vram_mb: int
    timestamp: float
    error: str | None = None


def _vram_mb() -> int:
    try:
        import torch

        return (
            round(torch.cuda.memory_allocated() / 1024 / 1024) if torch.cuda.is_available() else 0
        )
    except ImportError:
        return 0


def release_torch_memory() -> None:
    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except ImportError:
        pass


class DepthAnythingV2Provider:
    """Relative depth provider. Values are ordinal and must never be presented as metres."""

    name = "depth-anything-v2-small"

    def __init__(
        self,
        model: str | Path = "depth-anything/Depth-Anything-V2-Small-hf",
        device: str | None = None,
    ) -> None:
        self.model_source = str(model)
        self.device = device or self._preferred_device()
        self._processor: Any = None
        self._model: Any = None
        self._last_depth: np.ndarray | None = None
        self.metrics = LocalInferenceMetrics(self.name, self.device, 0.0, 0, 0.0)

    @staticmethod
    def _preferred_device() -> str:
        try:
            import torch

            return "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            return "cpu"

    @property
    def available(self) -> bool:
        return self._model is not None

    def load(self) -> bool:
        if self.available:
            return True
        from transformers import AutoImageProcessor, AutoModelForDepthEstimation

        self._processor = _load_processor(AutoImageProcessor, self.model_source)
        self._model = AutoModelForDepthEstimation.from_pretrained(self.model_source)
        self._model.to(self.device).eval()
        return True

    def infer(self, frame: np.ndarray, timestamp: float | None = None) -> np.ndarray:
        if not self.available:
            self.load()
        assert self._model is not None and self._processor is not None
        import torch

        started = time.perf_counter()
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        inputs = self._processor(images=rgb, return_tensors="pt")
        inputs = {key: value.to(self.device) for key, value in inputs.items()}
        with torch.inference_mode():
            if self.device == "cuda":
                with torch.autocast("cuda", dtype=torch.float16):
                    predicted = self._model(**inputs).predicted_depth
            else:
                predicted = self._model(**inputs).predicted_depth
            resized = torch.nn.functional.interpolate(
                predicted.unsqueeze(1), size=frame.shape[:2], mode="bicubic", align_corners=False
            ).squeeze()
        depth = resized.float().cpu().numpy()
        low, high = np.percentile(depth, (2.0, 98.0))
        normalized = np.clip((depth - low) / max(1e-6, high - low), 0.0, 1.0).astype(np.float32)
        self._last_depth = normalized
        ended = time.perf_counter()
        self.metrics = LocalInferenceMetrics(
            self.name,
            self.device,
            (ended - started) * 1000.0,
            _vram_mb(),
            time.monotonic() if timestamp is None else timestamp,
        )
        return np.asarray(normalized, dtype=np.float32)

    @staticmethod
    def robust_region_median(depth: np.ndarray, box: BoundingBox, inset: float = 0.15) -> float:
        height, width = depth.shape[:2]
        x1 = int(np.clip((box.x + box.width * inset) * width, 0, width - 1))
        y1 = int(np.clip((box.y + box.height * inset) * height, 0, height - 1))
        x2 = int(np.clip((box.x + box.width * (1.0 - inset)) * width, x1 + 1, width))
        y2 = int(np.clip((box.y + box.height * (1.0 - inset)) * height, y1 + 1, height))
        region = depth[y1:y2, x1:x2]
        return float(np.median(region)) if region.size else 0.5

    @staticmethod
    def depth_class(value: float) -> RelativeDepth:
        if value >= 0.82:
            return RelativeDepth.VERY_NEAR
        if value >= 0.64:
            return RelativeDepth.NEAR
        if value >= 0.40:
            return RelativeDepth.MID
        if value >= 0.18:
            return RelativeDepth.FAR
        return RelativeDepth.BACKGROUND

    def classify(
        self, frame: np.ndarray, detections: Sequence[ObjectDetection]
    ) -> tuple[ObjectDetection, ...]:
        if not detections:
            return ()
        depth = self.infer(frame, detections[0].timestamp)
        output: list[ObjectDetection] = []
        for detection in detections:
            value = self.robust_region_median(depth, detection.box)
            output.append(
                ObjectDetection(
                    detection.timestamp,
                    detection.label,
                    detection.confidence,
                    detection.box,
                    detection.provider,
                    self.depth_class(value),
                    min(0.95, 0.55 + abs(value - 0.5) * 0.8),
                    self.name,
                )
            )
        return tuple(output)

    def relative_at_points(
        self, points: Sequence[tuple[float, float]]
    ) -> tuple[RelativeDepth, ...]:
        if self._last_depth is None:
            return ()
        height, width = self._last_depth.shape[:2]
        output: list[RelativeDepth] = []
        for x, y in points:
            px = int(np.clip(x * width, 0, width - 1))
            py = int(np.clip(y * height, 0, height - 1))
            radius = max(2, min(width, height) // 80)
            region = self._last_depth[
                max(0, py - radius) : min(height, py + radius + 1),
                max(0, px - radius) : min(width, px + radius + 1),
            ]
            output.append(self.depth_class(float(np.median(region))))
        return tuple(output)

    def close(self) -> None:
        self._processor = None
        self._model = None
        self._last_depth = None
        release_torch_memory()


@dataclass(frozen=True, slots=True)
class ObjectQuery:
    labels: tuple[str, ...]
    box_threshold: float = 0.30
    text_threshold: float = 0.25
    maximum_results: int = 12

    def __post_init__(self) -> None:
        if not self.labels or any(not label.strip() for label in self.labels):
            raise ValueError("ObjectQuery requires non-empty labels")


class GroundingDINOProvider:
    name = "grounding-dino-tiny"

    def __init__(
        self,
        model: str | Path = "IDEA-Research/grounding-dino-tiny",
        device: str | None = None,
    ) -> None:
        self.model_source = str(model)
        self.device = device or DepthAnythingV2Provider._preferred_device()
        self._processor: Any = None
        self._model: Any = None
        self.metrics = LocalInferenceMetrics(self.name, self.device, 0.0, 0, 0.0)

    @property
    def available(self) -> bool:
        return self._model is not None

    def load(self) -> bool:
        if self.available:
            return True
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

        self._processor = _load_processor(AutoProcessor, self.model_source)
        self._model = AutoModelForZeroShotObjectDetection.from_pretrained(self.model_source)
        self._model.to(self.device).eval()
        return True

    def query(
        self, frame: np.ndarray, query: ObjectQuery, timestamp: float
    ) -> tuple[ObjectDetection, ...]:
        if not self.available:
            self.load()
        assert self._model is not None and self._processor is not None
        import torch
        from PIL import Image

        started = time.perf_counter()
        image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        inputs = self._processor(images=image, text=[list(query.labels)], return_tensors="pt")
        inputs = {key: value.to(self.device) for key, value in inputs.items()}
        with torch.inference_mode():
            outputs = self._model(**inputs)
        result = self._processor.post_process_grounded_object_detection(
            outputs,
            inputs["input_ids"],
            threshold=query.box_threshold,
            text_threshold=query.text_threshold,
            target_sizes=[image.size[::-1]],
        )[0]
        height, width = frame.shape[:2]
        detections: list[ObjectDetection] = []
        labels = result.get("text_labels", result.get("labels", ()))
        for box, score, label in zip(result["boxes"], result["scores"], labels, strict=False):
            x1, y1, x2, y2 = (float(value) for value in box.tolist())
            detections.append(
                ObjectDetection(
                    timestamp,
                    str(label).casefold(),
                    float(score),
                    BoundingBox(x1 / width, y1 / height, (x2 - x1) / width, (y2 - y1) / height),
                    self.name,
                )
            )
            if len(detections) >= query.maximum_results:
                break
        ended = time.perf_counter()
        self.metrics = LocalInferenceMetrics(
            self.name, self.device, (ended - started) * 1000.0, _vram_mb(), timestamp
        )
        return tuple(detections)

    def close(self) -> None:
        self._processor = None
        self._model = None
        release_torch_memory()


@dataclass(frozen=True, slots=True)
class VisualContextResult:
    status: str
    person_present: bool | None
    held_object: str | None
    object_near_face: bool | None
    visible_action: str
    confidence: float
    evidence: tuple[str, ...]
    timestamp: float
    error: str | None = None

    @classmethod
    def unknown(cls, timestamp: float, error: str) -> VisualContextResult:
        return cls("unknown", None, None, None, "unknown", 0.0, (), timestamp, error)

    @classmethod
    def parse(cls, raw: str, timestamp: float) -> VisualContextResult:
        try:
            start, end = raw.index("{"), raw.rindex("}") + 1
            value = json.loads(raw[start:end])
            required = {
                "person_present",
                "held_object",
                "object_near_face",
                "visible_action",
                "confidence",
                "evidence",
            }
            if not isinstance(value, dict) or set(value) != required:
                raise ValueError("unexpected VLM schema")
            if value["person_present"] is not None and not isinstance(
                value["person_present"], bool
            ):
                raise ValueError("person_present must be bool or null")
            if value["held_object"] is not None and not isinstance(value["held_object"], str):
                raise ValueError("held_object must be string or null")
            if value["object_near_face"] is not None and not isinstance(
                value["object_near_face"], bool
            ):
                raise ValueError("object_near_face must be bool or null")
            confidence = float(value["confidence"])
            evidence = value["evidence"]
            if not 0.0 <= confidence <= 1.0 or not isinstance(evidence, list):
                raise ValueError("invalid confidence/evidence")
            return cls(
                "ok",
                value["person_present"],
                value["held_object"],
                value["object_near_face"],
                str(value["visible_action"]),
                confidence,
                tuple(str(item) for item in evidence[:5]),
                timestamp,
            )
        except (ValueError, TypeError, json.JSONDecodeError) as error:
            preview = " ".join(raw.strip().split())[:160]
            return cls.unknown(timestamp, f"malformed VLM result: {error}; output={preview!r}")

    def as_evidence(self) -> tuple[Evidence, ...]:
        if self.status != "ok":
            return ()
        claims = [
            Evidence("smolvlm2", self.timestamp, self.confidence, EvidenceType.VLM, item)
            for item in self.evidence
        ]
        return tuple(claims)


class RamFrameBuffer:
    """Small sampled buffer. Frames never touch disk and expire after a few seconds."""

    def __init__(self, seconds: float = 3.0, maximum_bytes: int = 48 * 1024 * 1024) -> None:
        if not 2.0 <= seconds <= 4.0:
            raise ValueError("VLM buffer must be between 2 and 4 seconds")
        self.seconds = seconds
        self.maximum_bytes = maximum_bytes
        self._frames: deque[tuple[float, np.ndarray]] = deque()
        self._bytes = 0

    def append(self, frame: np.ndarray, timestamp: float) -> None:
        copy = frame.copy()
        self._frames.append((timestamp, copy))
        self._bytes += copy.nbytes
        self._trim(timestamp)

    def _trim(self, now: float) -> None:
        while self._frames and (
            now - self._frames[0][0] > self.seconds or self._bytes > self.maximum_bytes
        ):
            _, frame = self._frames.popleft()
            self._bytes -= frame.nbytes

    def sampled(self, maximum_frames: int = 4) -> tuple[np.ndarray, ...]:
        if not self._frames:
            return ()
        indexes = np.linspace(
            0, len(self._frames) - 1, min(maximum_frames, len(self._frames))
        ).astype(int)
        return tuple(self._frames[index][1] for index in indexes)

    def clear(self) -> None:
        self._frames.clear()
        self._bytes = 0


def bounded_vlm_prompt(question: str) -> str:
    allowed = {
        "held_object": "Is a person visibly holding an object?",
        "object_near_face": "Is a visible object close to a person's face?",
        "visible_action": "What directly visible coarse action is occurring?",
    }
    if question not in allowed:
        raise ValueError("unsupported VLM question")
    return (
        f"{allowed[question]} Use only visible evidence. Do not infer identity, ownership, "
        "intent, emotion, drinking, or facts outside the image. Return exactly one JSON object "
        "with keys person_present, held_object, object_near_face, visible_action, confidence, "
        "evidence. Use null/unknown when uncertain."
    )


class SmolVLM2Provider:
    name = "smolvlm2-500m"

    def __init__(
        self,
        model: str | Path = "HuggingFaceTB/SmolVLM2-500M-Video-Instruct",
        device: str | None = None,
    ) -> None:
        self.model_source = str(model)
        self.device = device or DepthAnythingV2Provider._preferred_device()
        self._processor: Any = None
        self._model: Any = None
        self.metrics = LocalInferenceMetrics(self.name, self.device, 0.0, 0, 0.0)

    @property
    def available(self) -> bool:
        return self._model is not None

    def load(self) -> bool:
        if self.available:
            return True
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor

        dtype = torch.float16 if self.device == "cuda" else torch.float32
        self._processor = _load_processor(AutoProcessor, self.model_source)
        self._model = AutoModelForImageTextToText.from_pretrained(
            self.model_source, torch_dtype=dtype
        )
        self._model.to(self.device).eval()
        return True

    def ask(
        self,
        frames: Sequence[np.ndarray],
        question: str,
        timestamp: float,
        maximum_new_tokens: int = 160,
    ) -> VisualContextResult:
        if not frames:
            return VisualContextResult.unknown(timestamp, "empty RAM frame buffer")
        if not self.available:
            self.load()
        assert self._model is not None and self._processor is not None
        import torch
        from PIL import Image

        started = time.perf_counter()
        prompt = bounded_vlm_prompt(question)
        images = [Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)) for frame in frames[-4:]]
        content: list[dict[str, Any]] = [{"type": "image"} for _ in images]
        content.append({"type": "text", "text": prompt})
        messages = [{"role": "user", "content": content}]
        text_prompt = self._processor.apply_chat_template(messages, add_generation_prompt=True)
        inputs = self._processor(text=text_prompt, images=images, return_tensors="pt")
        inputs = {key: value.to(self.device) for key, value in inputs.items()}
        with torch.inference_mode():
            generated = self._model.generate(
                **inputs, max_new_tokens=maximum_new_tokens, do_sample=False
            )
        prompt_tokens = inputs["input_ids"].shape[1]
        decoded = self._processor.batch_decode(
            generated[:, prompt_tokens:], skip_special_tokens=True
        )[0]
        ended = time.perf_counter()
        self.metrics = LocalInferenceMetrics(
            self.name, self.device, (ended - started) * 1000.0, _vram_mb(), timestamp
        )
        return VisualContextResult.parse(decoded, timestamp)

    def close(self) -> None:
        self._processor = None
        self._model = None
        release_torch_memory()

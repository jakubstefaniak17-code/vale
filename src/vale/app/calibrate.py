from __future__ import annotations

import argparse
from dataclasses import asdict, replace
from pathlib import Path

import yaml

from vale.common.config import AxisConfig, ValeConfig, load_config
from vale.hardware.esp32_serial import SerialESP32Actuator
from vale.motion.models import MotionCommand


def _clamp(value: float, axis: AxisConfig) -> float:
    return max(axis.minimum_deg, min(axis.maximum_deg, value))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="VALE safe unloaded-servo calibration wizard")
    parser.add_argument("--config", type=Path, default=Path("config/safe_bench_test.yaml"))
    parser.add_argument("--output", type=Path, default=Path("config/hardware_calibrated.yaml"))
    parser.add_argument("--port", help="ESP32 serial port, e.g. COM4")
    return parser


def _ask_float(label: str, default: float) -> float:
    raw = input(f"{label} [{default:.1f}]: ").strip()
    return default if not raw else float(raw.replace(",", "."))


def _ask_bool(label: str, default: bool) -> bool:
    default_text = "Y" if default else "N"
    raw = input(f"{label} [Y/N, {default_text}]: ").strip().lower()
    if not raw:
        return default
    if raw not in {"y", "yes", "t", "tak", "n", "no", "nie"}:
        raise ValueError("Expected Y or N")
    return raw in {"y", "yes", "t", "tak"}


def _axis(label: str, current: AxisConfig, neutral: float) -> AxisConfig:
    print(f"\nFinal safe limits for {label} (no automatic sweep):")
    minimum = _ask_float(f"{label}_min", current.minimum_deg)
    maximum = _ask_float(f"{label}_max", current.maximum_deg)
    inverted = _ask_bool(f"{label}_inverted", current.invert)
    axis = replace(
        current,
        minimum_deg=minimum,
        maximum_deg=maximum,
        neutral_deg=neutral,
        invert=inverted,
    )
    axis.validate(label.lower())
    return axis


def _save(config: ValeConfig, output: Path) -> None:
    payload = asdict(config)
    payload["vision"]["rotation_angles_deg"] = list(payload["vision"]["rotation_angles_deg"])
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(payload, handle, sort_keys=False)


def main() -> None:
    args = _parser().parse_args()
    config = load_config(args.config)
    port = args.port or input(f"ESP32 port [{config.serial.port}]: ").strip() or config.serial.port
    pan_neutral = _ask_float("pan_neutral", config.motion.pan.neutral_deg)
    tilt_neutral = _ask_float("tilt_neutral", config.motion.tilt.neutral_deg)
    if not config.motion.pan.minimum_deg <= pan_neutral <= config.motion.pan.maximum_deg:
        raise ValueError("pan_neutral must remain inside the SAFE_BENCH_TEST limits")
    if not config.motion.tilt.minimum_deg <= tilt_neutral <= config.motion.tilt.maximum_deg:
        raise ValueError("tilt_neutral must remain inside the SAFE_BENCH_TEST limits")
    config = replace(
        config,
        serial=replace(config.serial, port=port),
        motion=replace(
            config.motion,
            pan=replace(config.motion.pan, neutral_deg=pan_neutral),
            tilt=replace(config.motion.tilt, neutral_deg=tilt_neutral),
        ),
    )
    actuator = SerialESP32Actuator(config.serial, config.motion)
    print("\nConnecting. Motion remains disabled...")
    actuator.connect()
    actuator.stop()
    print("Connected; E-STOP is latched.")
    confirmation = input(
        "Remove mechanical load, verify external servo power/common ground, "
        "then type CALIBRATE: "
    ).strip()
    if confirmation != "CALIBRATE":
        print("Cancelled. E-STOP remains latched.")
        actuator.close()
        return

    tiny = 1.0
    try:
        actuator.reset_estop()
        actuator.enable_motion()
        steps = (
            ("neutral", pan_neutral, tilt_neutral),
            ("tiny pan +", pan_neutral + tiny, tilt_neutral),
            ("tiny pan -", pan_neutral - tiny, tilt_neutral),
            ("neutral", pan_neutral, tilt_neutral),
            ("tiny tilt +", pan_neutral, tilt_neutral + tiny),
            ("tiny tilt -", pan_neutral, tilt_neutral - tiny),
            ("neutral", pan_neutral, tilt_neutral),
        )
        for index, (label, pan, tilt) in enumerate(steps, start=1):
            input(f"[{index}/{len(steps)}] Press Enter for {label} (1 degree max)...")
            actuator.set_pose(MotionCommand(float(index), pan, tilt), 0.1)
        print("\nTiny movement test complete. Motion is being stopped before saving.")
    finally:
        actuator.stop()
        actuator.close()

    pan_axis = _axis("pan", config.motion.pan, pan_neutral)
    tilt_axis = _axis("tilt", config.motion.tilt, tilt_neutral)
    calibrated = replace(
        config, motion=replace(config.motion, pan=pan_axis, tilt=tilt_axis)
    )
    calibrated.motion.validate()
    _save(calibrated, args.output)
    print(f"Saved calibrated configuration: {args.output}")
    print("No motion is enabled. Use 3_START_VALE_HARDWARE.bat for the next preflight.")


if __name__ == "__main__":
    main()

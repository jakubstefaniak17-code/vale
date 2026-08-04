from __future__ import annotations

import numpy as np

from vale.hardware.simulated import SimulatedHeadController
from vale.motion.models import HeadPose
from vale.vision.camera import OfflineCameraSource


def test_simulated_controller_records_pose() -> None:
    controller = SimulatedHeadController()
    controller.connect()
    pose = HeadPose(91.5, 88.0)
    controller.send_pose(pose)
    assert controller.last_pose == pose
    controller.close()


def test_offline_camera_generates_frame() -> None:
    source = OfflineCameraSource(320, 240, "test")
    source.open()
    frame = source.read()
    assert isinstance(frame, np.ndarray)
    assert frame.shape == (240, 320, 3)


def test_main_module_imports_without_pyserial() -> None:
    from vale.app import main

    assert callable(main.main)

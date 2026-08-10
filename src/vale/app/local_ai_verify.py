from __future__ import annotations

import platform

from vale.scene.model_registry import load_model_registry


def main() -> None:
    print("VALE - MODELE LOCAL AI")
    print(f"Python: {platform.python_version()}")
    try:
        import torch

        available = torch.cuda.is_available()
        print(f"PyTorch: {torch.__version__}")
        print(f"CUDA runtime: {torch.version.cuda}; available={available}")
        if available:
            properties = torch.cuda.get_device_properties(0)
            gpu_name = torch.cuda.get_device_name(0)
            vram_mb = properties.total_memory // 1048576
            print(f"GPU: {gpu_name}; VRAM={vram_mb} MB")
    except ImportError:
        print("[BRAK] PyTorch/local-ai dependencies")
    failures = 0
    for model in load_model_registry().values():
        valid, reason = model.verify()
        marker = "OK" if valid else "BRAK"
        print(f"[{marker}] {model.title}: {reason}; {model.weights_license}")
        failures += int(not valid)
    if failures:
        print("Nie wszystkie modele sa zainstalowane. To dozwolone: instalator ma menu wyboru.")
    else:
        print("Wszystkie wybrane modele i sumy SHA256 sa poprawne.")


if __name__ == "__main__":
    main()

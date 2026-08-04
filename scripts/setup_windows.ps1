$ErrorActionPreference = "Stop"
if (-not (Test-Path ".venv")) {
    py -3.12 -m venv .venv
}
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Write-Host "VALE environment ready. Run: .\.venv\Scripts\vale.exe --simulation"

param([string]$Port = "COM3")
$ErrorActionPreference = "Stop"
.\.venv\Scripts\vale.exe --hardware --port $Port

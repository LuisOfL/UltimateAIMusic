<#
.SYNOPSIS
    Installs (if needed) and starts the ACE-Step 1.5 server optimized for RTX 4050 (6 GB VRAM).
.DESCRIPTION
    Uses the Tier 2 (4-6 GB VRAM) profile of ACE-Step 1.5:
    - DiT model: acestep-v15-turbo (8 steps, fast and lightweight)
    - CPU offload enabled to avoid CUDA Out-Of-Memory on 6 GB
    - No LM planner in VRAM (the backend already generates lyrics with Bedrock)
    - Exposes the REST API at http://127.0.0.1:8001
#>

param(
    [string]$InstallDir = "$PSScriptRoot\acestep_server",
    [int]$Port = 8001
)

$ErrorActionPreference = "Stop"

# 1. Check for uv (or install it if missing)
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "[1/4] Instalando uv (gestor rapido de Python)..." -ForegroundColor Cyan
    irm https://astral.sh/uv/install.ps1 | iex
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}

# 2. Clone ACE-Step 1.5 if it does not exist
if (-not (Test-Path "$InstallDir\pyproject.toml")) {
    Write-Host "[2/4] Clonando ACE-Step 1.5 en $InstallDir..." -ForegroundColor Cyan
    git clone https://github.com/ACE-Step/ACE-Step-1.5.git $InstallDir
} else {
    Write-Host "[2/4] Repositorio ACE-Step 1.5 encontrado en $InstallDir" -ForegroundColor Green
}

Push-Location $InstallDir
try {
    # 3. Sync dependencies (Python 3.11 + PyTorch CUDA)
    if (-not (Test-Path "$InstallDir\.venv")) {
        Write-Host "[3/4] Creando entorno virtual CUDA con uv sync..." -ForegroundColor Cyan
        uv sync
    } else {
        Write-Host "[3/4] Entorno virtual ya preparado." -ForegroundColor Green
    }

    # 4. Configure RTX 4050 (6 GB VRAM) profile and launch API
    $backendScripts = Join-Path $PSScriptRoot ".venv\Scripts"
    if (Test-Path "$backendScripts\ffmpeg.exe") {
        Copy-Item "$backendScripts\ffmpeg.exe" "$InstallDir\.venv\Scripts\ffmpeg.exe" -Force -ErrorAction SilentlyContinue
    }
    $env:Path = "$InstallDir\.venv\Scripts;$backendScripts;$env:Path"
    $env:ACESTEP_CONFIG_PATH = "acestep-v15-turbo"
    $env:ACESTEP_DEVICE = "cuda"
    $env:ACESTEP_OFFLOAD_TO_CPU = "true"
    $env:ACESTEP_INIT_LLM = "false"

    Write-Host "[4/4] Iniciando ACE-Step 1.5 API en http://127.0.0.1:$Port (RTX 4050 6GB VRAM)..." -ForegroundColor Yellow
    uv run acestep-api --host 127.0.0.1 --port $Port
} finally {
    Pop-Location
}

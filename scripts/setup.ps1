# Juniperware Development Setup Script (PowerShell)
# Run: .\scripts\setup.ps1

$ErrorActionPreference = "Stop"

Write-Host "Setting up Juniperware development environment..." -ForegroundColor Cyan

# Check if venv exists
if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    py -3.13 -m venv .venv
}

# Activate venv
Write-Host "Activating virtual environment..." -ForegroundColor Yellow
& .\.venv\Scripts\Activate.ps1

# Upgrade pip
Write-Host "Upgrading pip..." -ForegroundColor Yellow
python -m pip install --upgrade pip

# Install package in editable mode with all dependencies
Write-Host "Installing juniperware with all dependencies..." -ForegroundColor Yellow
pip install -e ".[all]"

# Install tools in editable mode
Write-Host "Installing tools..." -ForegroundColor Yellow
pip install -e "./tools/juniper_hello"

Write-Host "`nSetup complete!" -ForegroundColor Green
Write-Host "Activate the environment with: .\.venv\Scripts\Activate.ps1" -ForegroundColor Cyan
Write-Host "Try: juniper-hello --help" -ForegroundColor Cyan

# CivicSense local Windows launcher (no-Docker dev mode using SQLite fallback)
# For full PostGIS + pg_trgm support, use: docker compose up --build

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $ProjectRoot "backend"
$FrontendDir = Join-Path $ProjectRoot "frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating Python virtual environment in backend\.venv..." -ForegroundColor Cyan
    python -m venv (Join-Path $BackendDir ".venv")
}

Write-Host "Initializing local SQLite dev database and running seed..." -ForegroundColor Cyan
$env:APP_ENV = "development"
$env:DATABASE_URL = "sqlite:///$($BackendDir.Replace('\','/'))/civicsense_local.db"
$env:LOCAL_STORAGE_PATH = Join-Path $BackendDir "storage"
$env:VISION_BACKEND = "mock"
$env:LLM_ENABLED = "false"

# Load local .env values (skip comments and blanks)
$EnvFile = Join-Path $ProjectRoot ".env"
if (Test-Path $EnvFile) {
    Get-Content $EnvFile | ForEach-Object {
        $line = $_.Trim()
        if ($line -and -not $line.StartsWith("#") -and $line.Contains("=")) {
            $parts = $line.Split("=", 2)
            $key = $parts[0].Trim()
            $val = $parts[1].Trim()
            if ($key -notin @("DATABASE_URL", "LOCAL_STORAGE_PATH")) {
                [Environment]::SetEnvironmentVariable($key, $val, "Process")
            }
        }
    }
}

Push-Location $BackendDir
try {
    & $VenvPython -c "from app.db.base import Base; from app.db.session import engine; from app import models; Base.metadata.create_all(bind=engine)"
    & $VenvPython scripts/seed.py
    Write-Host "`nBackend API ready at: http://127.0.0.1:8000/api/v1/docs" -ForegroundColor Green
    Write-Host "Press Ctrl+C to stop the server.`n" -ForegroundColor Yellow
    & $VenvPython -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
}
finally {
    Pop-Location
}

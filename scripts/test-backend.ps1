# Run the full backend suite against a throw-away PostgreSQL (needs Docker).
# Usage (PowerShell, from the repo root): .\scripts\test-backend.ps1 [extra pytest args]
# Exit codes are checked explicitly: Windows PowerShell 5.1 treats docker's
# progress output on stderr as errors under $ErrorActionPreference = "Stop".
Set-Location (Join-Path $PSScriptRoot "..")
docker compose --progress quiet -f docker-compose.test.yml up -d --wait
if ($LASTEXITCODE -ne 0) { Write-Error "could not start the test database"; exit 1 }
$env:TEST_DATABASE_URL = "postgresql+psycopg://fleetwatch:fleetwatch@localhost:5433/fleetwatch_test"
Push-Location backend
try {
    $python = if (Test-Path ".venv\Scripts\python.exe") { ".venv\Scripts\python.exe" } else { "python" }
    & $python -m pytest --cov @args
    $code = $LASTEXITCODE
} finally {
    Pop-Location
    docker compose --progress quiet -f docker-compose.test.yml down
}
exit $code

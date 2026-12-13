$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$env:RBCO_REVISION = 'unavailable'
if ((Get-Command git -ErrorAction SilentlyContinue) -and (Test-Path '.git')) {
    $revision = git rev-parse HEAD
    if ($LASTEXITCODE -eq 0 -and !(git status --porcelain -- src Dockerfile pyproject.toml compose.yaml)) {
        $env:RBCO_REVISION = $revision
    }
}
docker compose up --build --wait --wait-timeout 120 -d
if ($LASTEXITCODE -ne 0) { throw 'Docker failed. Check Docker Desktop, port 8765 and docker compose logs rbco.' }
Start-Process 'http://localhost:8765/'

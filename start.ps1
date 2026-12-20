$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
docker compose up --build -d --wait
if ($LASTEXITCODE -ne 0) { throw "See docker compose logs" }
Start-Process 'http://localhost:5173'

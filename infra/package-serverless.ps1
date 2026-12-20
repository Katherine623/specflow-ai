$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    docker build --platform linux/amd64 --file infra/Dockerfile.lambda --output type=local,dest=.local/serverless backend
    if ($LASTEXITCODE) { throw 'Lambda build failed' }
    npm --prefix frontend run build
    if ($LASTEXITCODE) { throw 'Vue build failed' }
    Get-FileHash -Algorithm SHA256 .local/serverless/lambda.zip
} finally {
    Pop-Location
}

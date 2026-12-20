$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $root
try {
    $dir = Join-Path $root ('.local/aws-pilot-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    New-Item -ItemType Directory -Path $dir | Out-Null
    docker build --platform linux/amd64 -f Dockerfile.web -t specflow-work-local:rc .
    if ($LASTEXITCODE) { throw 'Docker build failed' }
    docker image save -o (Join-Path $dir 'specflow.tar') specflow-work-local:rc
    if ($LASTEXITCODE) { throw 'Export failed' }
    $utf8 = [Text.UTF8Encoding]::new($false)
    foreach ($name in @('compose.aws.yml','install-pilot.sh')) {
        $source = [IO.File]::ReadAllText((Join-Path $PSScriptRoot $name)).Replace("`r`n","`n")
        [IO.File]::WriteAllText((Join-Path $dir $name),$source,$utf8)
    }
    $checksums = foreach ($name in @('specflow.tar','compose.aws.yml')) {
        $hash = (Get-FileHash -LiteralPath (Join-Path $dir $name) -Algorithm SHA256).Hash.ToLowerInvariant()
        "$hash  $name"
    }
    [IO.File]::WriteAllText((Join-Path $dir 'SHA256SUMS'),($checksums -join "`n") + "`n",$utf8)
    Write-Output $dir
} finally {
    Pop-Location
}

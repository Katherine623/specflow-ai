#Requires -Version 5.1
[CmdletBinding()]
param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$common = @('--profile','default','--region','ap-northeast-1','--no-cli-pager')
$settingsPath = Join-Path (Split-Path -Parent $PSScriptRoot) '.local/owner-site.json'
if (!(Test-Path -LiteralPath $settingsPath -PathType Leaf)) { throw 'Missing .local/owner-site.json. See docs/27_AWS_Serverless.md.' }
$settings = Get-Content -Raw -LiteralPath $settingsPath | ConvertFrom-Json
if ([string]$settings.AccountSuffix -notmatch '^[0-9]{4}$' -or [string]$settings.SiteUrl -notmatch '^https://[a-z0-9]+\.cloudfront\.net$') { throw 'Invalid local workspace settings.' }
$site = [string]$settings.SiteUrl
$account = aws sts get-caller-identity @common --query Account --output text
if ($LASTEXITCODE -or !$account.EndsWith([string]$settings.AccountSuffix)) { throw 'Sign in to your AWS default profile first.' }
$stack = aws cloudformation describe-stacks @common --stack-name specflow-showcase --query 'Stacks[0]' --output json | ConvertFrom-Json
if ($LASTEXITCODE -or !$stack) { throw 'Could not find your private deployment.' }
$values = @{}
$stack.Outputs | ForEach-Object {$values[$_.OutputKey] = $_.OutputValue}
$params = @{}
$stack.Parameters | ForEach-Object {$params[$_.ParameterKey] = $_.ParameterValue}
if ($values.SiteUrl -ne $site -or $params.DemoWorkspace -ne 'true' -or $params.EnableSite -ne 'true' -or $values.AdminSecretArn -notlike "arn:aws:secretsmanager:ap-northeast-1:${account}:secret:AdminSecret-*") { throw 'Unexpected workspace configuration.' }
$current = (curl.exe -4 -fsS --max-time 12 https://checkip.amazonaws.com).Trim()
if ($LASTEXITCODE -or $current -ne $params.ViewerIPv4) { throw 'This network is not allowed. Review infra/update-demo-ip.ps1.' }
Add-Type -AssemblyName System.Windows.Forms
if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {throw 'Use Windows PowerShell with -STA.'}
$data = $null
try {
    $key = aws secretsmanager get-secret-value @common --secret-id $values.AdminSecretArn --query SecretString --output text
    if ($LASTEXITCODE -or $key -cnotmatch '^[A-Za-z0-9]{48}$') {throw 'Could not retrieve the owner password.'}
    if ($CheckOnly) { Write-Output 'Owner access available. Clipboard and browser unchanged.'; return }
    $data = New-Object System.Windows.Forms.DataObject
    $data.SetText($key)
    $data.SetData('ExcludeClipboardContentFromMonitorProcessing', [IO.MemoryStream]::new([byte[]](0,0,0,0)))
    [System.Windows.Forms.Clipboard]::SetDataObject($data,$true)
    Write-Output 'Account: owner. Paste the password with Ctrl+V within 60 seconds. Keep this window open.'
    Start-Process -FilePath $site
    Start-Sleep -Seconds 60
} finally {
    if ($data -and [System.Windows.Forms.Clipboard]::GetText() -ceq $key) {
        [System.Windows.Forms.Clipboard]::Clear()
    }
    $key = $null
    $data = $null
}

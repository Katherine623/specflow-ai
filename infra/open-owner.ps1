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
$loginUrl = "$site/login?owner=1"
$account = aws sts get-caller-identity @common --query Account --output text
if ($LASTEXITCODE -or !$account.EndsWith([string]$settings.AccountSuffix)) { throw 'Sign in to your AWS default profile first.' }
$stack = aws cloudformation describe-stacks @common --stack-name specflow-showcase --query 'Stacks[0]' --output json | ConvertFrom-Json
if ($LASTEXITCODE -or !$stack) { throw 'Could not find your private deployment.' }
$values = @{}
$stack.Outputs | ForEach-Object {$values[$_.OutputKey] = $_.OutputValue}
$params = @{}
$stack.Parameters | ForEach-Object {$params[$_.ParameterKey] = $_.ParameterValue}
if ($values.SiteUrl -ne $site -or $params.DemoWorkspace -ne 'true' -or $params.EnableSite -ne 'true' -or $values.AdminSecretArn -notlike "arn:aws:secretsmanager:ap-northeast-1:${account}:secret:AdminSecret-*") { throw 'Unexpected workspace configuration.' }
Add-Type -AssemblyName System.Windows.Forms
if ([Threading.Thread]::CurrentThread.GetApartmentState() -ne 'STA') {throw 'Use Windows PowerShell with -STA.'}
$data = $null
try {
    $labels = aws secretsmanager describe-secret @common --secret-id $values.AdminSecretArn --query VersionIdsToStages --output json | ConvertFrom-Json
    if ($LASTEXITCODE -or !$labels) {throw 'Could not verify the owner stage.'}
    $owner = @($labels.PSObject.Properties | Where-Object { $_.Value -contains 'SPECFLOW_OWNER' })
    if ($owner.Count -ne 1) {throw 'Owner version could not be verified.'}
    $login = 'owner'
    $source = $owner[0].Name
    if ($owner[0].Value -notcontains 'AWSCURRENT') {
        $raw = aws secretsmanager get-secret-value @common --secret-id $values.AdminSecretArn --version-stage SPECFLOW_OWNER --version-id $owner[0].Name --query SecretString --output text
        if ($LASTEXITCODE -or !$raw) {throw 'Could not verify the owner login.'}
        $record = $raw | ConvertFrom-Json
        if ($record.version -eq 2) { $login = 'your registered email' }
        if (!$record.initial_version) {
            Write-Output "Sign in with $login and your custom website password. Clipboard unchanged."
            if (!$CheckOnly) { Start-Process -FilePath $loginUrl }
            return
        }
        $source = $record.initial_version
        if ($record.version -ne 2 -or $source -notmatch '^[a-zA-Z0-9-]{32,64}$') {throw 'Invalid password version.'}
    }
    $key = aws secretsmanager get-secret-value @common --secret-id $values.AdminSecretArn --version-stage AWSCURRENT --version-id $source --query SecretString --output text
    if ($LASTEXITCODE -or $key -cnotmatch '^[A-Za-z0-9]{48}$') {throw 'Could not retrieve the owner password.'}
    if ($CheckOnly) { Write-Output 'Owner access available. Clipboard and browser unchanged.'; return }
    $data = New-Object System.Windows.Forms.DataObject
    $data.SetText($key)
    $data.SetData('ExcludeClipboardContentFromMonitorProcessing', [IO.MemoryStream]::new([byte[]](0,0,0,0)))
    [System.Windows.Forms.Clipboard]::SetDataObject($data,$true)
    Write-Output "Account: $login. Paste the website password with Ctrl+V within 60 seconds. Keep this window open."
    Start-Process -FilePath $loginUrl
    Start-Sleep -Seconds 60
} finally {
    if ($data -and [System.Windows.Forms.Clipboard]::GetText() -ceq $key) {
        [System.Windows.Forms.Clipboard]::Clear()
    }
    $key = $null
    $raw = $null
    $record = $null
    $data = $null
}

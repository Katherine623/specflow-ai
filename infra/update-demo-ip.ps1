#Requires -Version 5.1
[CmdletBinding(SupportsShouldProcess)]
param([string]$Profile = 'default', [string]$Stack = 'specflow-showcase', [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$locationArgs = @('--profile', $Profile, '--region', 'ap-northeast-1', '--no-cli-pager')
$settingsPath = Join-Path (Split-Path -Parent $PSScriptRoot) '.local/owner-site.json'
if (!(Test-Path -LiteralPath $settingsPath -PathType Leaf)) { throw 'Missing .local/owner-site.json. See docs/27_AWS_Serverless.md.' }
$settings = Get-Content -Raw -LiteralPath $settingsPath | ConvertFrom-Json
if ([string]$settings.AccountSuffix -notmatch '^[0-9]{4}$' -or [string]$settings.SiteUrl -notmatch '^https://[a-z0-9]+\.cloudfront\.net$') { throw 'Invalid local workspace settings.' }
$account = aws sts get-caller-identity @locationArgs --query Account --output text
if ($LASTEXITCODE -or !$account.EndsWith([string]$settings.AccountSuffix)) { throw 'Unexpected AWS account.' }
if ($Stack -ne 'specflow-showcase') { throw 'Unexpected stack.' }
$ip = (curl.exe -fsS -4 --max-time 12 https://checkip.amazonaws.com).Trim()
if ($LASTEXITCODE -or $ip -notmatch '^([0-9]{1,3}\.){3}[0-9]{1,3}$' -or ([ipaddress]$ip).AddressFamily -ne 'InterNetwork') { throw 'IPv4 required.' }
$info = aws cloudformation describe-stacks @locationArgs --stack-name $Stack --query 'Stacks[0]' --output json | ConvertFrom-Json
if ($LASTEXITCODE -or $info.StackStatus -notin @('CREATE_COMPLETE','UPDATE_COMPLETE','UPDATE_ROLLBACK_COMPLETE')) { throw 'Stack unavailable.' }
if (($info.Outputs | Where-Object OutputKey -eq 'SiteUrl').OutputValue -ne $settings.SiteUrl) { throw 'Unexpected site.' }
$parameters = @{}
$updates = foreach ($p in $info.Parameters) {
    $parameters[$p.ParameterKey] = $p.ParameterValue
    if ($p.ParameterKey -eq 'ViewerIPv4') { "ParameterKey=ViewerIPv4,ParameterValue=$ip" }
    else { "ParameterKey=$($p.ParameterKey),UsePreviousValue=true" }
}
if (!$parameters.ViewerIPv4 -or $parameters.DemoWorkspace -ne 'true' -or $parameters.EnableSite -ne 'true') { throw 'Expected an active private demo.' }
if ($parameters.ViewerIPv4 -eq $ip) { Write-Output 'IPv4 already matches the private demo.'; return }
if ($CheckOnly) { Write-Output 'Different IPv4. No changes made.'; return }
if ($PSCmdlet.ShouldProcess($Stack, 'Replace the single allowed address with this network IPv4')) {
    aws cloudformation update-stack @locationArgs --stack-name $Stack --use-previous-template --parameters @updates --capabilities CAPABILITY_IAM CAPABILITY_AUTO_EXPAND --output text | Out-Null
    if ($LASTEXITCODE) { throw 'Update rejected.' }
    aws cloudformation wait stack-update-complete @locationArgs --stack-name $Stack
    if ($LASTEXITCODE) { throw 'Check CloudFormation events.' }
    Write-Output 'Updated. Allow a few minutes for CloudFront to apply the new address.'
}

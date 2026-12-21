#Requires -Version 5.1
# Bootstrap once from the trusted local workspace. Never use an AWS access key in GitHub.
[CmdletBinding()]
param([switch]$Apply)
$ErrorActionPreference = 'Stop'
$repo = 'Katherine623/specflow-ai'
$stackName = 'specflow-showcase'
$roleName = 'SpecFlowGitHubMainDeploy'
$root = Split-Path -Parent $PSScriptRoot
$local = Join-Path $root '.local'
$settings = Get-Content -Raw -LiteralPath (Join-Path $local 'owner-site.json') | ConvertFrom-Json
$awsArgs = @('--profile','default','--region','ap-northeast-1','--no-cli-pager','--output','json')
function Invoke-SpecFlowAws([string[]]$Request) {
    $data = aws @Request @awsArgs
    if ($LASTEXITCODE) {throw "AWS operation failed: $($Request[0]) $($Request[1])"}
    if ($data) {$data | ConvertFrom-Json}
}
function Read-SpecFlowRepo([string]$Suffix) {
    $data = gh api "repos/$repo$Suffix"
    if ($LASTEXITCODE) {throw 'GitHub repository lookup failed'}
    $data | ConvertFrom-Json
}
$repository = Read-SpecFlowRepo ''
if (!$repository.permissions.admin -or $repository.full_name -cne $repo -or $repository.default_branch -ne 'main') {
    throw 'Check repository ownership and branch'
}
$oidc = Read-SpecFlowRepo '/actions/oidc/customization/sub'
$expected = "repo:$($repository.owner.login)@$($repository.owner.id)/$($repository.name)@$($repository.id)"
if (!$oidc.use_immutable_subject -or !$oidc.use_default -or $oidc.sub_claim_prefix -cne $expected) {
    throw 'Check GitHub immutable subject'
}
$account = (Invoke-SpecFlowAws @('sts','get-caller-identity')).Account
if ([string]$settings.AccountSuffix -notmatch '^[0-9]{4}$' -or !$account.EndsWith($settings.AccountSuffix)) {
    throw 'Unexpected AWS account'
}
$provider = "arn:aws:iam::$($account):oidc-provider/token.actions.githubusercontent.com"
$issuer = Invoke-SpecFlowAws @('iam','get-open-id-connect-provider','--open-id-connect-provider-arn',$provider)
if ($issuer.ClientIDList -notcontains 'sts.amazonaws.com') {throw 'Missing GitHub OIDC provider'}
$stack = (Invoke-SpecFlowAws @('cloudformation','describe-stacks','--stack-name',$stackName)).Stacks[0]
$params = @{}
$values = @{}
$stack.Parameters | ForEach-Object {$params[$_.ParameterKey] = $_.ParameterValue}
$stack.Outputs | ForEach-Object {$values[$_.OutputKey] = $_.OutputValue}
if (!$values.SiteUrl -or $values.SiteUrl -cne $settings.SiteUrl -or !$params.ViewerIPv4 -or
    $params.EnableSite -ne 'true' -or $params.DemoWorkspace -ne 'true' -or $params.EnableSchedule -ne 'false' -or
    !$values.AssetsBucket -or !$values.DistributionId -or $stack.StackStatus -notin @('UPDATE_COMPLETE','CREATE_COMPLETE')) {
    throw 'Expected the existing owner-only site'
}
$resources = (Invoke-SpecFlowAws @('cloudformation','list-stack-resources','--stack-name',$stackName)).StackResourceSummaries
$functions = @{}
$lambdaArns = foreach ($id in @('Http','Analysis','Sync')) {
    $f = $resources | Where-Object { $_.LogicalResourceId -eq $id -and $_.ResourceType -eq 'AWS::Lambda::Function' }
    if (!$f -or $f.PhysicalResourceId -notlike "$stackName-$id-*") {throw "Unexpected Lambda: $id"}
    $functions[$id] = $f.PhysicalResourceId
    "arn:aws:lambda:ap-northeast-1:$($account):function:$($f.PhysicalResourceId)"
}
$trust = @{
    Version='2012-10-17'
    Statement=@(@{
        Effect='Allow'; Principal=@{Federated=$provider}; Action='sts:AssumeRoleWithWebIdentity'
        Condition=@{StringEquals=@{
            'token.actions.githubusercontent.com:aud'='sts.amazonaws.com'
            'token.actions.githubusercontent.com:sub'="$($oidc.sub_claim_prefix):ref:refs/heads/main"
            'token.actions.githubusercontent.com:repository_id'=[string]$repository.id
            'token.actions.githubusercontent.com:ref'='refs/heads/main'
            'token.actions.githubusercontent.com:workflow'='Verify SpecFlow AI'
        }}
    })
}
$objects = @('assets/*','logo.svg','index.html') | ForEach-Object {"arn:aws:s3:::$($values.AssetsBucket)/$_"}
$policy = @{
    Version='2012-10-17'
    Statement=@(
        @{Effect='Allow';Action=@('lambda:GetFunction','lambda:GetFunctionConfiguration','lambda:UpdateFunctionCode');Resource=$lambdaArns}
        @{Effect='Allow';Action=@('s3:GetObject','s3:PutObject');Resource=$objects}
        @{Effect='Allow';Action=@('cloudfront:CreateInvalidation','cloudfront:GetInvalidation');Resource="arn:aws:cloudfront::$($account):distribution/$($values.DistributionId)"}
    )
}
$existing = (Invoke-SpecFlowAws @('iam','list-roles','--query',"Roles[?RoleName=='$roleName'].RoleName"))
if ($existing) {throw 'Role already exists. Do not overwrite its trust or permissions.'}
if (((Read-SpecFlowRepo '/actions/secrets').secrets.name -match '^SPECFLOW_(ROLE_ARN|TARGETS)$') -or
    ((Read-SpecFlowRepo '/actions/variables').variables.name -contains 'SPECFLOW_DEPLOY')) {
    throw 'Existing deployment configuration found'
}
if (!$Apply) {Write-Output 'Verified account, site, GitHub subject, repository and resource scope. No changes made.'; return}
$trustPath=Join-Path $local 'deploy-trust.json'
$policyPath=Join-Path $local 'deploy-policy.json'
[IO.File]::WriteAllText($trustPath,($trust|ConvertTo-Json -Depth 10),[Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText($policyPath,($policy|ConvertTo-Json -Depth 10),[Text.UTF8Encoding]::new($false))
$role=(Invoke-SpecFlowAws @('iam','create-role','--role-name',$roleName,'--assume-role-policy-document',"file://$trustPath",'--max-session-duration','3600')).Role
if (!$role.Arn) {throw 'Missing role'}
Invoke-SpecFlowAws @('iam','put-role-policy','--role-name',$roleName,'--policy-name','SpecFlowCodeAndAssets','--policy-document',"file://$policyPath")
$role.Arn | gh secret set SPECFLOW_ROLE_ARN --repo $repo
if ($LASTEXITCODE) {throw 'Failed to save role reference'}
@{functions=$functions;bucket=$values.AssetsBucket;distribution=$values.DistributionId} |
    ConvertTo-Json -Compress | gh secret set SPECFLOW_TARGETS --repo $repo
if ($LASTEXITCODE) {throw 'Failed to save targets'}
gh variable set SPECFLOW_DEPLOY --body enabled --repo $repo
if ($LASTEXITCODE) {throw 'Failed to enable deployment'}
Write-Output 'Main-only OIDC role created. Deployment enabled.'

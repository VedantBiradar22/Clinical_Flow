$ErrorActionPreference = 'Stop'
$backendRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$examplePath = Join-Path $backendRoot '.env.example'
$envPath = Join-Path $backendRoot '.env'
if (-not (Test-Path -LiteralPath $examplePath)) { throw 'Missing .env.example.' }
if (Test-Path -LiteralPath $envPath) { throw 'Local .env already exists; refusing to overwrite it.' }

function New-SecretValue {
    $bytes = [byte[]]::new(48)
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+','-').Replace('/','_')
}

$values = @{
    APP_ENV = 'development'
    DATABASE_URL = 'sqlite:///./clinicflow_demo.db'
    JWT_SECRET = (New-SecretValue)
    OTP_PEPPER = (New-SecretValue)
    CLINICAL_AI_ENABLED = 'false'
}
$lines = @(Get-Content -LiteralPath $examplePath)
foreach ($key in $values.Keys) {
    $found = $false
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match ('^' + [regex]::Escape($key) + '=')) {
            $lines[$i] = "$key=$($values[$key])"
            $found = $true
            break
        }
    }
    if (-not $found) { $lines += "$key=$($values[$key])" }
}
Set-Content -LiteralPath $envPath -Value $lines -Encoding UTF8
Write-Host 'Created local .env with random JWT and OTP secrets.'
Write-Host 'Add provider credentials to this ignored file only when you are ready to use email, SMS, or AI.'

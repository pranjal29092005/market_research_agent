$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$envFile = Join-Path $root '.env'
$frontend = Join-Path $root 'frontend'
$vite = Join-Path $frontend 'node_modules\vite\bin\vite.js'
$runtimeDir = Join-Path $root '.runtime'
$logDir = Join-Path $root 'logs'
$apiPidFile = Join-Path $runtimeDir 'api.pid'
$uiPidFile = Join-Path $runtimeDir 'ui.pid'

if (Test-Path -LiteralPath $python) {
    & $python -c 'import fastapi, uvicorn, dotenv' 2>$null
}
if ($LASTEXITCODE -ne 0) {
    # A local fallback is useful when the primary venv is incomplete; it is
    # optional and ignored by git, so normal clean setups continue using .venv.
    $fallbackPython = Join-Path $root '.verify-env\Scripts\python.exe'
    if (Test-Path -LiteralPath $fallbackPython) {
        & $fallbackPython -c 'import fastapi, uvicorn, dotenv' 2>$null
        if ($LASTEXITCODE -eq 0) {
            $python = $fallbackPython
            Write-Host 'Using the verified local Python environment.'
        }
    }
}
if ($LASTEXITCODE -ne 0) {
    throw 'Python dependencies are missing. Create .venv and install requirements.txt first.'
}
if (-not (Test-Path -LiteralPath $envFile)) {
    throw '.env not found. Copy .env.example to .env and configure Groq and Adzuna credentials.'
}
$nodeCommand = Get-Command node.exe -ErrorAction SilentlyContinue
$npmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $nodeCommand -or -not $npmCommand) {
    throw 'Node.js and npm are required. Install Node.js 20 or newer and rerun start.bat.'
}

New-Item -ItemType Directory -Path $runtimeDir, $logDir -Force | Out-Null
if (-not (Test-Path -LiteralPath $vite)) {
    Write-Host 'Installing dashboard dependencies...'
    Push-Location $frontend
    try {
        & $npmCommand.Source install
        if ($LASTEXITCODE -ne 0) { throw 'npm install failed.' }
    }
    finally { Pop-Location }
}

function Get-ScoutProcess([string]$PidFile, [string]$ExpectedPattern) {
    if (-not (Test-Path -LiteralPath $PidFile)) { return $null }
    $idText = (Get-Content -LiteralPath $PidFile -Raw).Trim()
    $id = 0
    if (-not [int]::TryParse($idText, [ref]$id)) { return $null }
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $id" -ErrorAction SilentlyContinue
    if ($process -and $process.CommandLine -match $ExpectedPattern) { return $process }
    return $null
}

function Start-ScoutProcess([string]$Name, [string]$FilePath, [string[]]$Arguments, [string]$WorkingDirectory, [string]$PidFile) {
    $stdout = Join-Path $logDir "$Name.out.log"
    $stderr = Join-Path $logDir "$Name.err.log"
    $process = Start-Process -FilePath $FilePath -ArgumentList $Arguments -WorkingDirectory $WorkingDirectory `
        -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
    Set-Content -LiteralPath $PidFile -Value $process.Id -Encoding ascii
    return $process.Id
}

$api = Get-ScoutProcess $apiPidFile 'uvicorn\s+api:app'
if ($api) {
    Write-Host "API already running (PID $($api.ProcessId))."
}
else {
    $apiId = Start-ScoutProcess 'api' $python @('-m', 'uvicorn', 'api:app', '--host', '127.0.0.1', '--port', '8000') $root $apiPidFile
    Write-Host "Started API (PID $apiId)."
}

$ui = Get-ScoutProcess $uiPidFile 'node_modules[\\/]vite[\\/]bin[\\/]vite\.js'
if ($ui) {
    Write-Host "Dashboard already running (PID $($ui.ProcessId))."
}
else {
    $uiId = Start-ScoutProcess 'dashboard' $nodeCommand.Source @("`"$vite`"", '--host', '127.0.0.1', '--port', '5173') $frontend $uiPidFile
    Write-Host "Started dashboard (PID $uiId)."
}

function Wait-ForEndpoint([string]$Name, [string]$Url) {
    $deadline = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) { return }
        }
        catch { Start-Sleep -Milliseconds 500 }
    }
    throw "$Name did not become ready within 30 seconds. Check logs/ for service output."
}

Wait-ForEndpoint 'API' 'http://127.0.0.1:8000/health'
Wait-ForEndpoint 'Dashboard' 'http://127.0.0.1:5173/'

Write-Host 'API:       http://127.0.0.1:8000'
Write-Host 'Dashboard: http://127.0.0.1:5173'
Write-Host "Logs:      $logDir"


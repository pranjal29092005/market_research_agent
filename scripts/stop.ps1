$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$runtimeDir = Join-Path $root '.runtime'
$apiPidFile = Join-Path $runtimeDir 'api.pid'
$uiPidFile = Join-Path $runtimeDir 'ui.pid'
$failed = $false

function Stop-ScoutProcess([string]$Name, [string]$PidFile, [string]$ExpectedPattern) {
    if (-not (Test-Path -LiteralPath $PidFile)) {
        Write-Host "$Name is not running (no managed PID file)."
        return $true
    }
    $id = 0
    $idText = (Get-Content -LiteralPath $PidFile -Raw).Trim()
    if (-not [int]::TryParse($idText, [ref]$id)) {
        Remove-Item -LiteralPath $PidFile -Force
        Write-Host "$Name had a stale PID file; removed it without stopping any process."
        return $true
    }
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $id" -ErrorAction SilentlyContinue
    if (-not $process) {
        Remove-Item -LiteralPath $PidFile -Force
        Write-Host "$Name is already stopped."
        return $true
    }
    if ($process.CommandLine -notmatch $ExpectedPattern) {
        Write-Warning "$Name PID $id does not match the expected command; it was left running."
        return $false
    }
    & taskkill.exe /PID $id /T /F | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "Could not stop $Name PID $id."
        return $false
    }
    Remove-Item -LiteralPath $PidFile -Force
    Write-Host "Stopped $Name (PID $id)."
    return $true
}

if (-not (Stop-ScoutProcess 'Dashboard' $uiPidFile 'node_modules[\\/]vite[\\/]bin[\\/]vite\.js')) { $failed = $true }
if (-not (Stop-ScoutProcess 'API' $apiPidFile 'uvicorn\s+api:app')) { $failed = $true }
if ($failed) { exit 1 }
exit 0


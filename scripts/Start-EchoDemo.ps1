param([int]$BackendPort = 8000, [int]$FrontendPort = 3100, [int]$DemoPort = 8080)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $repo 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Create backend/.venv and install backend/requirements.txt first.' }
if (-not (Test-Path -LiteralPath (Join-Path $repo 'frontend\node_modules\next'))) { throw 'Run npm.cmd install in frontend first.' }
foreach ($port in @($BackendPort, $FrontendPort, $DemoPort)) {
    if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) { throw "Port $port is in use. Stop the existing service or select another port explicitly." }
}
$sessionDir = Join-Path $repo 'artifacts\demo-session'
New-Item -ItemType Directory -Force -Path $sessionDir | Out-Null
Set-Content -LiteralPath (Join-Path $sessionDir 'DEMO_LAB_ARTIFACT.json') -Value '{"kind":"echo-demo-lab","isolated":true}'
$priorDb = $env:SQLITE_DB_PATH
$priorOrigins = $env:ALLOWED_DEMO_ORIGINS
$priorExecutionOrigins = $env:ALLOWED_EXECUTION_ORIGINS
$priorFrontendOrigins = $env:FRONTEND_ORIGINS
$priorDemoPort = $env:DEMO_PORT
$priorApi = $env:NEXT_PUBLIC_API_BASE_URL
$processes = @()
try {
    $env:SQLITE_DB_PATH = Join-Path $sessionDir 'echo.db'
    $env:ALLOWED_DEMO_ORIGINS = "http://localhost:$DemoPort,http://127.0.0.1:$DemoPort"
    $env:ALLOWED_EXECUTION_ORIGINS = "$($env:ALLOWED_DEMO_ORIGINS),https://huggingface.co,https://news.ycombinator.com,https://finance.yahoo.com"
    $env:FRONTEND_ORIGINS = "http://localhost:$FrontendPort,http://127.0.0.1:$FrontendPort"
    $env:DEMO_PORT = [string]$DemoPort
    $env:NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:$BackendPort/api/v1"
    $processes += Start-Process -FilePath $python -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', [string]$BackendPort) -WorkingDirectory (Join-Path $repo 'backend') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $sessionDir 'backend.log') -RedirectStandardError (Join-Path $sessionDir 'backend-error.log')
    $processes += Start-Process -FilePath 'node' -ArgumentList @('server.mjs') -WorkingDirectory (Join-Path $repo 'demo\websites\product-catalog') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $sessionDir 'demo.log') -RedirectStandardError (Join-Path $sessionDir 'demo-error.log')
    $processes += Start-Process -FilePath 'node' -ArgumentList @('--no-experimental-webstorage', 'node_modules/next/dist/bin/next', 'dev', '-p', [string]$FrontendPort) -WorkingDirectory (Join-Path $repo 'frontend') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $sessionDir 'frontend.log') -RedirectStandardError (Join-Path $sessionDir 'frontend-error.log')
    Write-Host "Echo: http://localhost:$FrontendPort | Demo: http://127.0.0.1:$DemoPort/announcements.html | Controls: http://127.0.0.1:$DemoPort/control.html"
    Write-Host "Isolated demo database: $sessionDir\echo.db. Press Ctrl+C to stop this session."
    while ($processes | Where-Object { -not $_.HasExited }) {
        Start-Sleep -Seconds 1
        if ($processes | Where-Object { $_.HasExited }) { throw 'A demo service stopped. Inspect artifacts/demo-session/*-error.log.' }
    }
} finally {
    $processes | Where-Object { -not $_.HasExited } | Stop-Process
    $env:SQLITE_DB_PATH = $priorDb
    $env:ALLOWED_DEMO_ORIGINS = $priorOrigins
    $env:ALLOWED_EXECUTION_ORIGINS = $priorExecutionOrigins
    $env:FRONTEND_ORIGINS = $priorFrontendOrigins
    $env:DEMO_PORT = $priorDemoPort
    $env:NEXT_PUBLIC_API_BASE_URL = $priorApi
}

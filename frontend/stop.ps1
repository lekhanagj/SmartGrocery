# Stop the SmartGrocery React frontend
$port = 5173

$connections = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if (-not $connections) {
    Write-Host "No process is listening on port $port. Frontend is not running." -ForegroundColor Yellow
    exit 0
}

$pids = $connections.OwningProcess | Select-Object -Unique
foreach ($processId in $pids) {
    $proc = Get-Process -Id $processId -ErrorAction SilentlyContinue
    if ($proc) {
        Write-Host "Stopping $($proc.ProcessName) (PID $processId) on port $port..." -ForegroundColor Yellow
        Stop-Process -Id $processId -Force
    }
}

Start-Sleep -Seconds 1
if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "Failed to stop process on port $port." -ForegroundColor Red
} else {
    Write-Host "Frontend stopped. Port $port is now free." -ForegroundColor Green
}

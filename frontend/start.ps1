# Start the SmartGrocery React frontend
$ErrorActionPreference = "Stop"
$port = 5173

# Check if node_modules exists, if not, install
if (-not (Test-Path "node_modules")) {
    Write-Host "node_modules not found. Running npm install..." -ForegroundColor Yellow
    npm install
}

# Check if port is already in use
$inUse = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
if ($inUse) {
    Write-Host "Port $port is already in use. Frontend might already be running." -ForegroundColor Red
    Write-Host "Run .\stop.ps1 to kill it, or check http://localhost:$port" -ForegroundColor Red
    exit 1
}

Write-Host "Starting Vite dev server on port $port..." -ForegroundColor Green
npm run dev -- --port $port

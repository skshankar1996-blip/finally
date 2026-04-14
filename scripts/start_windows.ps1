param([switch]$Build)

$ContainerName = "finally"
$ImageName = "finally"
$Port = 8000

if ($Build -or !(docker image inspect $ImageName 2>$null)) {
    Write-Host "Building Docker image..."
    docker build -t $ImageName .
}

$running = docker ps -q -f "name=$ContainerName"
if ($running) {
    Write-Host "Stopping existing container..."
    docker stop $ContainerName
    docker rm $ContainerName
}

Write-Host "Starting FinAlly..."
docker run -d `
    --name $ContainerName `
    -p "${Port}:8000" `
    -v finally-data:/app/db `
    --env-file .env `
    $ImageName

Write-Host ""
Write-Host "FinAlly is running at http://localhost:$Port"
Write-Host "Run 'scripts/stop_windows.ps1' to stop."

Start-Sleep -Seconds 2
Start-Process "http://localhost:$Port"

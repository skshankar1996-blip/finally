$ContainerName = "finally"

$running = docker ps -q -f "name=$ContainerName"
if ($running) {
    Write-Host "Stopping FinAlly..."
    docker stop $ContainerName
    docker rm $ContainerName
    Write-Host "FinAlly stopped. (Data volume preserved)"
} else {
    Write-Host "FinAlly is not running."
}

#!/usr/bin/env bash
set -euo pipefail

CONTAINER_NAME="finally"
IMAGE_NAME="finally"
PORT=8000

# Parse args
BUILD=false
for arg in "$@"; do
    case $arg in
        --build) BUILD=true ;;
    esac
done

# Build if needed
if [ "$BUILD" = "true" ] || ! docker image inspect "$IMAGE_NAME" &>/dev/null; then
    echo "Building Docker image..."
    docker build -t "$IMAGE_NAME" .
fi

# Stop existing container if running
if docker ps -q -f name="$CONTAINER_NAME" | grep -q .; then
    echo "Stopping existing container..."
    docker stop "$CONTAINER_NAME" && docker rm "$CONTAINER_NAME"
fi

# Run
echo "Starting FinAlly..."
docker run -d \
    --name "$CONTAINER_NAME" \
    -p "$PORT:8000" \
    -v finally-data:/app/db \
    --env-file .env \
    "$IMAGE_NAME"

echo ""
echo "FinAlly is running at http://localhost:$PORT"
echo "Run 'scripts/stop_mac.sh' to stop."

# Optionally open browser
if command -v open &>/dev/null; then
    sleep 2
    open "http://localhost:$PORT"
fi

#!/bin/bash
# Deploy Image Generation Hub to test server
set -e

echo "========================================"
echo "Deploying Image Generation Hub"
echo "========================================"

# Navigate to project directory
cd /path/to/elseware-prompt-studio

# Pull latest changes
echo "[1/4] Pulling latest changes..."
git pull origin feat/vfx-imagegen-drafts

# Build frontend
echo "[2/4] Building frontend..."
cd frontend
npm install
npm run build
cd ..

# Build and deploy with Docker
echo "[3/4] Building Docker images..."
docker compose build

echo "[4/4] Starting services..."
docker compose up -d

echo ""
echo "========================================"
echo "Deployment completed!"
echo "Access the Image Generation Hub at: /imagegen"
echo "========================================"

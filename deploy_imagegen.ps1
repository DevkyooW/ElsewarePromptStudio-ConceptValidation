# Deploy Image Generation Hub to test server
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Deploying Image Generation Hub" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# Navigate to project directory
Set-Location D:\提示词skill\elseware-prompt-studio

# Pull latest changes
Write-Host "[1/4] Pulling latest changes..." -ForegroundColor Yellow
git pull origin feat/vfx-imagegen-drafts

# Build frontend
Write-Host "[2/4] Building frontend..." -ForegroundColor Yellow
Set-Location frontend
npm install
npm run build
Set-Location ..

# Build and deploy with Docker
Write-Host "[3/4] Building Docker images..." -ForegroundColor Yellow
docker compose build

Write-Host "[4/4] Starting services..." -ForegroundColor Yellow
docker compose up -d

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Deployment completed!" -ForegroundColor Green
Write-Host "Access the Image Generation Hub at: /imagegen" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

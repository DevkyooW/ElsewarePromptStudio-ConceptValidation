#!/bin/bash
# Elseware Prompt Studio - Offline Deployment Bundle
#
# Creates a self-contained package for deployment on servers without internet.
# Run this on a machine WITH internet, then copy the bundle to the target server.
#
# Usage:
#   bash scripts/bundle-offline.sh
#
# Output:
#   offline-bundle/           # Complete deployment package
#   ├── docker-images.tar     # All Docker images
#   ├── offline-packages/     # All pip packages
#   ├── config/               # Template config files
#   ├── scripts/
#   │   ├── deploy.sh         # One-command deployment
#   │   └── load-images.sh    # Load Docker images
#   └── README.md             # Deployment instructions

set -e

BUNDLE_DIR="offline-bundle"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "=========================================="
echo " Elseware Prompt Studio - Offline Bundle"
echo "=========================================="
echo ""

# Clean previous bundle
rm -rf "$BUNDLE_DIR"
mkdir -p "$BUNDLE_DIR"/{scripts,config,offline-packages}

# ==================== Step 1: Docker Images ====================
echo "[1/4] Downloading Docker images..."

docker pull nginx:1.27-alpine
docker pull postgres:16-alpine
docker pull redis:7-alpine

# Optional: 9router
read -p "Include 9router? (y/N): " include_9router
if [[ "$include_9router" =~ ^[Yy]$ ]]; then
    docker pull decolua/9router:latest
    docker save nginx:1.27-alpine postgres:16-alpine redis:7-alpine decolua/9router:latest \
        -o "$BUNDLE_DIR/docker-images.tar"
else
    docker save nginx:1.27-alpine postgres:16-alpine redis:7-alpine \
        -o "$BUNDLE_DIR/docker-images.tar"
fi

echo "   ✅ Docker images saved"

# ==================== Step 2: Python Packages ====================
echo "[2/4] Downloading Python packages..."

pip download -r "$PROJECT_DIR/requirements.txt" -d "$BUNDLE_DIR/offline-packages/"

echo "   ✅ Python packages saved"

# ==================== Step 3: Copy Project Files ====================
echo "[3/4] Copying project files..."

# Config templates
cp -r "$PROJECT_DIR/config/"* "$BUNDLE_DIR/config/"

# Scripts
cp -r "$PROJECT_DIR/scripts/"* "$BUNDLE_DIR/scripts/"

# Core project files
cp "$PROJECT_DIR/docker-compose.yml" "$BUNDLE_DIR/"
cp "$PROJECT_DIR/requirements.txt" "$BUNDLE_DIR/"
cp "$PROJECT_DIR/.env.example" "$BUNDLE_DIR/"

# Backend source
cp -r "$PROJECT_DIR/backend" "$BUNDLE_DIR/"

# Nginx config
cp -r "$PROJECT_DIR/nginx" "$BUNDLE_DIR/"

echo "   ✅ Project files copied"

# ==================== Step 4: Create Deploy Script ====================
echo "[4/4] Creating deployment scripts..."

cat > "$BUNDLE_DIR/scripts/deploy.sh" << 'DEPLOY_EOF'
#!/bin/bash
# Elseware Prompt Studio - One-Command Deployment
#
# Usage:
#   bash scripts/deploy.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "=========================================="
echo " Elseware Prompt Studio - Deployment"
echo "=========================================="
echo ""

# Step 1: Load Docker images
echo "[1/5] Loading Docker images..."
bash "$SCRIPT_DIR/load-images.sh"

# Step 2: Create .env from template
echo "[2/5] Setting up environment..."
if [ ! -f "$PROJECT_DIR/.env" ]; then
    cp "$PROJECT_DIR/.env.example" "$PROJECT_DIR/.env"
    echo "   Created .env from template"
    echo "   ⚠️  Edit .env to set your secrets before starting"
else
    echo "   .env already exists, skipping"
fi

# Step 3: Generate SSL certificates
echo "[3/5] Generating SSL certificates..."
if [ ! -f "$PROJECT_DIR/nginx/ssl/fullchain.pem" ]; then
    mkdir -p "$PROJECT_DIR/nginx/ssl"
    bash "$PROJECT_DIR/scripts/generate-dev-certs.sh"
else
    echo "   SSL certificates already exist, skipping"
fi

# Step 4: Create data directories
echo "[4/5] Creating data directories..."
mkdir -p "$PROJECT_DIR/data/assets"
mkdir -p "$PROJECT_DIR/data/temp"
mkdir -p "$PROJECT_DIR/data/backups"
echo "   ✅ Directories created"

# Step 5: Start services
echo "[5/5] Starting services..."
cd "$PROJECT_DIR"
docker-compose up -d

echo ""
echo "=========================================="
echo " ✅ Deployment complete!"
echo "=========================================="
echo ""
echo " Next steps:"
echo "   1. Open http://localhost in your browser"
echo "   2. Complete the onboarding wizard"
echo "   3. Configure your AI API keys"
echo ""
echo " Useful commands:"
echo "   docker-compose logs -f backend    # View logs"
echo "   docker-compose restart backend    # Restart"
echo "   docker-compose down               # Stop all"
echo ""
DEPLOY_EOF

cat > "$BUNDLE_DIR/scripts/load-images.sh" << 'LOAD_EOF'
#!/bin/bash
# Load Docker images from tar file

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BUNDLE_DIR="$(dirname "$SCRIPT_DIR")"
TAR_FILE="$BUNDLE_DIR/docker-images.tar"

if [ ! -f "$TAR_FILE" ]; then
    echo "❌ Docker images tar not found: $TAR_FILE"
    exit 1
fi

echo "Loading Docker images from $TAR_FILE..."
docker load -i "$TAR_FILE"
echo "✅ Docker images loaded"
LOAD_EOF

chmod +x "$BUNDLE_DIR/scripts/"*.sh

echo "   ✅ Deployment scripts created"

# ==================== Create README ====================
cat > "$BUNDLE_DIR/README.md" << 'README_EOF'
# Elseware Prompt Studio - Offline Deployment

## Quick Start

```bash
# 1. Copy this bundle to your target server
scp -r offline-bundle/ user@server:/opt/elseware/

# 2. SSH to the server
ssh user@server

# 3. Deploy
cd /opt/elseware/offline-bundle
bash scripts/deploy.sh

# 4. Open browser
# http://your-server-ip
```

## What's Included

- `docker-images.tar` — All Docker images (nginx, postgres, redis)
- `offline-packages/` — All Python packages
- `config/` — Configuration templates
- `backend/` — Application source code
- `nginx/` — Reverse proxy configuration
- `scripts/deploy.sh` — One-command deployment
- `scripts/load-images.sh` — Load Docker images

## Requirements

- Docker and Docker Compose installed on target server
- 2GB+ RAM
- 10GB+ disk space
- Ports 80 and 443 available

## After Deployment

1. Open http://your-server-ip in browser
2. Complete the onboarding wizard:
   - Database connection (auto-configured)
   - Redis connection (auto-configured)
   - Security settings (generate JWT secret)
   - AI configuration (add API keys)
   - Storage paths
   - Create admin account
3. Start using the application

## Configuration

All configuration is in the `config/` directory.
See `config/CONFIG-GUIDE.md` for details.
README_EOF

echo ""
echo "=========================================="
echo " ✅ Offline bundle created!"
echo "=========================================="
echo ""
echo " Bundle location: $BUNDLE_DIR/"
echo " Size: $(du -sh "$BUNDLE_DIR" | cut -f1)"
echo ""
echo " To deploy:"
echo "   1. Copy $BUNDLE_DIR/ to target server"
echo "   2. Run: bash scripts/deploy.sh"
echo ""

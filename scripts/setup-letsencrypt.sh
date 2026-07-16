#!/bin/bash
# Elseware Prompt Studio - Let's Encrypt Certificate Setup
#
# Usage:
#   bash scripts/setup-letsencrypt.sh your-domain.com your-email@example.com
#
# Prerequisites:
#   - Domain must point to this server's public IP
#   - Port 80 must be accessible from the internet
#   - Docker Compose must be running

set -e

DOMAIN="${1:?Usage: $0 <domain> <email>}"
EMAIL="${2:?Usage: $0 <domain> <email>}"

CERT_DIR="./nginx/ssl"
WEBROOT="./certbot-webroot"

echo "=========================================="
echo " Let's Encrypt Certificate Setup"
echo "=========================================="
echo ""
echo " Domain: $DOMAIN"
echo " Email:  $EMAIL"
echo ""

# Create directories
mkdir -p "$CERT_DIR" "$WEBROOT"

# Step 1: Get initial certificate using standalone mode
echo "[1/3] Requesting certificate from Let's Encrypt..."
docker run --rm \
    -v "$(pwd)/$CERT_DIR:/etc/letsencrypt" \
    -v "$(pwd)/$WEBROOT:/var/www/certbot" \
    -p 80:80 \
    certbot/certbot certonly \
    --standalone \
    --preferred-challenges http \
    -d "$DOMAIN" \
    --email "$EMAIL" \
    --agree-tos \
    --non-interactive

# Step 2: Copy certificates to nginx SSL directory
echo "[2/3] Copying certificates..."
cp "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" "$CERT_DIR/fullchain.pem"
cp "/etc/letsencrypt/live/$DOMAIN/privkey.pem" "$CERT_DIR/privkey.pem"

# Step 3: Set up auto-renewal cron
echo "[3/3] Setting up auto-renewal..."
echo ""
echo "Add this to your crontab (crontab -e):"
echo ""
echo "  0 3 * * * cd $(pwd) && docker run --rm -v $(pwd)/$CERT_DIR:/etc/letsencrypt certbot/certbot renew --quiet && docker-compose exec nginx nginx -s reload"
echo ""

echo "=========================================="
echo " ✅ Let's Encrypt setup complete!"
echo "=========================================="
echo ""
echo " Certificates are at:"
echo "   $CERT_DIR/fullchain.pem"
echo "   $CERT_DIR/privkey.pem"
echo ""
echo " Restart nginx to apply:"
echo "   docker-compose restart nginx"
echo ""

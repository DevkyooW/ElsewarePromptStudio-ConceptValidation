#!/bin/bash
# Elseware Prompt Studio - Generate Self-Signed Certificates for Development
#
# Usage:
#   bash scripts/generate-dev-certs.sh
#
# This creates self-signed certificates for local HTTPS testing.
# For production, use Let's Encrypt via certbot.

set -e

CERT_DIR="./nginx/ssl"
DAYS=365
DOMAIN="localhost"

echo "=========================================="
echo " Generating Development SSL Certificates"
echo "=========================================="

# Create SSL directory
mkdir -p "$CERT_DIR"

# Generate self-signed certificate
openssl req -x509 \
    -nodes \
    -days "$DAYS" \
    -newkey rsa:2048 \
    -keyout "$CERT_DIR/privkey.pem" \
    -out "$CERT_DIR/fullchain.pem" \
    -subj "/C=US/ST=Dev/L=Dev/O=Elseware/CN=$DOMAIN" \
    -addext "subjectAltName=DNS:$DOMAIN,DNS:*.localhost,IP:127.0.0.1,IP:::1"

# Set permissions
chmod 600 "$CERT_DIR/privkey.pem"
chmod 644 "$CERT_DIR/fullchain.pem"

echo ""
echo "✅ Certificates generated successfully!"
echo ""
echo "   Certificate: $CERT_DIR/fullchain.pem"
echo "   Private Key: $CERT_DIR/privkey.pem"
echo "   Valid for:   $DAYS days"
echo ""
echo "⚠️  These are self-signed certificates for development only."
echo "   For production, use Let's Encrypt:"
echo "   docker-compose run --rm certbot certonly --webroot -w /var/www/certbot -d your-domain.com"
echo ""

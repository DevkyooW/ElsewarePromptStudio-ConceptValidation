#!/usr/bin/env bash
set -euo pipefail

# Certbot runs this after a successful renewal. Validate the live container
# configuration before reloading so a renewed certificate is picked up
# without restarting the application stack.
docker exec elseware-nginx nginx -t
docker exec elseware-nginx nginx -s reload

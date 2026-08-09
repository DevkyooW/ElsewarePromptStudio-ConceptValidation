#!/bin/bash
# Cron target: renew certificates via the stored DNS-01 hooks and reload nginx
# only when the live certificate actually changed.
DOMAIN=eps.unimotive.xyz
CERT="/etc/letsencrypt/live/$DOMAIN/fullchain.pem"
before=$(stat -c %Y "$CERT" 2>/dev/null || echo 0)
docker run --rm -v /etc/letsencrypt:/etc/letsencrypt --network host \
  certbot/certbot renew --quiet
after=$(stat -c %Y "$CERT" 2>/dev/null || echo 0)
if [ "$before" != "$after" ]; then
  docker exec elseware-nginx nginx -t && docker exec elseware-nginx nginx -s reload
  echo "$(date -Is) certificate renewed and nginx reloaded"
fi

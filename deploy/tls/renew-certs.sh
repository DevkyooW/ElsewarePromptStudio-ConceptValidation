#!/bin/bash
# Cron target: renew every certificate managed in /etc/letsencrypt and reload
# nginx only when the live certificate directory changed.
before=$(find /etc/letsencrypt/live -type f -name fullchain.pem -printf '%T@\n' 2>/dev/null | sort | tail -1)
docker run --rm -v /etc/letsencrypt:/etc/letsencrypt --network host \
  certbot/certbot renew --quiet
after=$(find /etc/letsencrypt/live -type f -name fullchain.pem -printf '%T@\n' 2>/dev/null | sort | tail -1)
if [ "$before" != "$after" ]; then
  docker exec elseware-nginx nginx -t && docker exec elseware-nginx nginx -s reload
  echo "$(date -Is) certificate renewed and nginx reloaded"
fi

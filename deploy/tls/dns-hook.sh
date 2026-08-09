#!/bin/sh
# certbot manual hook; runs inside the certbot container.
# /etc/letsencrypt is host-mounted, so hooks and credentials live there.
set -e
MODE="$1"
. /etc/letsencrypt/aliyun/credentials.env
export ALIYUN_AK ALIYUN_SK
python3 /etc/letsencrypt/hooks/aliyun_dns.py "$MODE" "$CERTBOT_DOMAIN" "${CERTBOT_VALIDATION:-}"

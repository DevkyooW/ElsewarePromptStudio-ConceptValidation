#!/usr/bin/env bash
# ============================================================================
# Elseware Prompt Studio - one-command deployment
#
# Run as root from the root of a deployment bundle:
#   bash deploy.sh                 install (interactive) or upgrade (silent)
#   bash deploy.sh cert            (re)issue the TLS certificate only
#
# Non-interactive overrides (also used to answer install questions):
#   MODE=domain|ip  DOMAIN=example.com  EMAIL=you@example.com
#   TLS_METHOD=dns01|http01  ALIYUN_AK=...  ALIYUN_SK=...
#
# What it does automatically:
#   - installs Docker (+ compose) with mainland-friendly mirrors when missing
#   - configures registry mirrors and 2GB swap on low-memory hosts
#   - generates .env secrets on first install (JWT / postgres / redis)
#   - patches docker-compose for the chosen access mode
#   - builds and starts the stack, waits for health checks
#   - domain mode: issues Let's Encrypt via HTTP-01 or DNS-01 (Aliyun),
#     installs the HTTPS nginx block, and registers auto-renewal cron
#
# Application-level configuration (AI model connection, admin account, ...)
# is intentionally left to the web UI onboarding wizard after deployment.
# ============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
VERSION=$(awk -F': *' '/^version:/ {print $2; exit}' "$ROOT/config/global.yaml")
STATE_FILE="$ROOT/deploy.state"
ACTION="${1:-deploy}"

log()  { printf '\033[1;32m[deploy]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[deploy]\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m[deploy]\033[0m %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" = 0 ] || die "please run as root"
[ -f "$ROOT/docker-compose.yml" ] || die "docker-compose.yml not found - run from the bundle root"

# ---------------------------------------------------------------- state
MODE="${MODE:-}"; DOMAIN="${DOMAIN:-}"; EMAIL="${EMAIL:-}"
TLS_METHOD="${TLS_METHOD:-}"; ALIYUN_AK="${ALIYUN_AK:-}"; ALIYUN_SK="${ALIYUN_SK:-}"
if [ -f "$STATE_FILE" ]; then
  # shellcheck disable=SC1090
  . "$STATE_FILE"
fi
EXISTING=0
[ -f "$ROOT/.env" ] && EXISTING=1

save_state() {
  cat > "$STATE_FILE" <<EOF
MODE=$MODE
DOMAIN=$DOMAIN
EMAIL=$EMAIL
TLS_METHOD=$TLS_METHOD
EOF
}

# ---------------------------------------------------------------- questions
ask_mode() {
  if [ -n "$MODE" ]; then return; fi
  echo ""
  echo "How should this instance be reached?"
  echo "  1) Domain + HTTPS (recommended)"
  echo "  2) IP + HTTP (quick test)"
  read -rp "Choice [1]: " choice
  case "${choice:-1}" in
    2) MODE="ip" ;;
    *) MODE="domain" ;;
  esac
}

ask_domain() {
  if [ "$MODE" != "domain" ] || [ -n "$DOMAIN" ]; then return; fi
  read -rp "Domain name: " DOMAIN
  [ -n "$DOMAIN" ] || die "a domain is required for HTTPS mode"
}

ask_tls() {
  if [ "$MODE" != "domain" ] || [ -n "$TLS_METHOD" ]; then return; fi
  echo ""
  echo "How should the Let's Encrypt certificate be issued?"
  echo "  1) DNS-01 via Aliyun DNS API (works on mainland servers without ICP open ports)"
  echo "  2) HTTP-01 webroot (requires port 80 publicly reachable)"
  read -rp "Choice [1]: " choice
  case "${choice:-1}" in
    2) TLS_METHOD="http01" ;;
    *) TLS_METHOD="dns01" ;;
  esac
  if [ "$TLS_METHOD" = "dns01" ] && [ -z "$ALIYUN_AK" ]; then
    echo "Aliyun AccessKey with DNS permission (leave empty to issue later via: bash deploy.sh cert)"
    read -rp "AccessKey ID: " ALIYUN_AK
    if [ -n "$ALIYUN_AK" ]; then
      read -rsp "AccessKey Secret: " ALIYUN_SK; echo
    fi
  fi
  if [ -z "$EMAIL" ]; then
    read -rp "Email for Let's Encrypt expiry notices (optional): " EMAIL
  fi
}

# ---------------------------------------------------------------- prerequisites
ensure_docker() {
  if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    log "docker $(docker --version | awk '{print $3}') with compose present"
    return
  fi
  log "installing Docker..."
  if command -v apt-get >/dev/null 2>&1; then
    sed -i 's|archive.ubuntu.com|mirrors.aliyun.com|g; s|security.ubuntu.com|mirrors.aliyun.com|g' \
      /etc/apt/sources.list 2>/dev/null || true
    apt-get update -y
    apt-get install -y ca-certificates curl gnupg
  fi
  curl -fsSL https://get.docker.com | bash -s -- --mirror Aliyun
  systemctl enable --now docker
}

ensure_registry_mirrors() {
  if [ -f /etc/docker/daemon.json ] && grep -q registry-mirrors /etc/docker/daemon.json; then
    return
  fi
  log "configuring Docker registry mirrors"
  mkdir -p /etc/docker
  cat > /etc/docker/daemon.json <<'EOF'
{
  "registry-mirrors": [
    "https://dockerproxy.net",
    "https://docker.m.daocloud.io",
    "https://docker.1ms.run",
    "https://docker.xuanyuan.me"
  ],
  "log-driver": "json-file",
  "log-opts": { "max-size": "20m", "max-file": "3" }
}
EOF
  systemctl restart docker
  sleep 3
}

ensure_swap() {
  local ram_mb
  ram_mb=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
  if [ "$ram_mb" -lt 3000 ] && [ ! -f /swapfile ]; then
    log "low memory (${ram_mb}MB) - adding 2GB swap"
    fallocate -l 2G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
    swapon /swapfile
    grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
  fi
}

pull_base_images() {
  local images="nginx:1.27-alpine postgres:16-alpine redis:7-alpine python:3.12-slim node:22-bookworm-slim"
  [ "$MODE" = "domain" ] && images="$images certbot/certbot:latest decolua/9router:latest" || images="$images decolua/9router:latest"
  for img in $images; do
    if ! docker image inspect "$img" >/dev/null 2>&1; then
      log "pulling $img"
      timeout 600 docker pull "$img" || warn "failed to pull $img (build may retry)"
    fi
  done
}

# ---------------------------------------------------------------- env + compose
generate_env() {
  if [ -f "$ROOT/.env" ]; then
    log "keeping existing .env"
    return
  fi
  log "generating .env with fresh secrets"
  local pgpw redispw jwt
  pgpw=$(openssl rand -hex 16)
  redispw=$(openssl rand -hex 16)
  jwt=$(openssl rand -base64 48 | tr -d '\n')
  local origin trusted privip pubip extra_ips
  privip=$(hostname -I 2>/dev/null | awk '{print $1}')
  pubip=$(timeout 3 curl -fsS http://100.100.100.200/latest/meta-data/public-ipv4 2>/dev/null || true)
  extra_ips=""
  for cand in "$privip" "$pubip"; do
    [ -n "$cand" ] && extra_ips="$extra_ips,\"$cand\""
  done
  if [ "$MODE" = "domain" ]; then
    origin="https://$DOMAIN"
    trusted="\"$DOMAIN\",\"localhost\",\"127.0.0.1\"$extra_ips"
  else
    local primary="${pubip:-$privip}"
    origin="http://${primary:-127.0.0.1}"
    trusted="\"localhost\",\"127.0.0.1\"$extra_ips"
  fi
  cat > "$ROOT/.env" <<EOF
APP_NAME="Elseware Prompt Studio"
DEBUG=false
DATABASE_URL=postgresql+asyncpg://postgres:$pgpw@postgres:5432/elseware
REDIS_URL=redis://:$redispw@redis:6379/0
DATA_DIR=/app/data
ASSETS_DIR=/app/data/assets
JWT_SECRET_KEY=$jwt
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=10080
CORS_ORIGINS=["$origin"]
CORS_ALLOW_CREDENTIALS=true
# Flipped to true automatically once the TLS certificate is issued.
SSL_ENABLED=false
RATE_LIMIT_DEFAULT=60/minute
RATE_LIMIT_AUTH=10/minute
RATE_LIMIT_AI=10/minute
HSTS_MAX_AGE=31536000
TRUSTED_HOSTS=[$trusted]
ROUTER_ENABLED=false
ANTHROPIC_API_KEY=
OPENAI_API_KEY=
TIER_1_MODEL=claude-haiku-4-5-20251001
TIER_1_MAX_TOKENS=4096
TIER_2_MODEL=claude-sonnet-4-5-20250514
TIER_2_MAX_TOKENS=8192
TIER_3_MODEL=claude-opus-4-5-20250514
TIER_3_MAX_TOKENS=16384
POSTGRES_PASSWORD=$pgpw
REDIS_PASSWORD=$redispw
EOF
  chmod 600 "$ROOT/.env"
}

patch_compose() {
  log "patching docker-compose.yml for MODE=$MODE"
  python3 - "$MODE" "${DOMAIN:-}" <<'PYEOF'
import re, sys
mode, domain = sys.argv[1], sys.argv[2]
p = 'docker-compose.yml'
s = open(p, encoding='utf-8').read()
def host_ips():
    ips = []
    try:
        import subprocess
        ips.extend(subprocess.check_output(['hostname', '-I'], timeout=3).decode().split())
    except Exception:
        pass
    try:
        import urllib.request
        pub = urllib.request.urlopen('http://100.100.100.200/latest/meta-data/public-ipv4', timeout=2).read().decode().strip()
        if pub:
            ips.append(pub)
    except Exception:
        pass
    seen = []
    for item in ips:
        if item and item not in seen:
            seen.append(item)
    return seen

extra = ''.join(f',"{item}"' for item in host_ips())
if mode == 'domain':
    origin = f'https://{domain}'
    trusted = f'["{domain}","localhost","127.0.0.1"{extra}]'
else:
    ips = host_ips()
    primary = ips[-1] if ips else '127.0.0.1'
    origin = f'http://{primary}'
    trusted = f'["localhost","127.0.0.1"{extra}]'
s = re.sub(r'CORS_ORIGINS=.*', f'CORS_ORIGINS=["{origin}"]', s)
s = re.sub(r'TRUSTED_HOSTS=.*', f'TRUSTED_HOSTS={trusted}', s)
# SSL state lives in .env only; it follows the actual certificate state.
s = re.sub(r'      - SSL_ENABLED=.*\n', '', s)
if mode == 'ip':
    s = re.sub(r'      - \./certbot/www:.*\n', '', s)
    s = re.sub(r'      - /etc/letsencrypt:.*\n', '', s)
# keep the AI router internal-only; nginx proxies /router/
s = s.replace('    ports:\n      - "20128:20128"\n    volumes:', '    volumes:')
# single-instance friendliness: cap uvicorn workers on small hosts
import os
ram_mb = 0
try:
    with open('/proc/meminfo') as f:
        for line in f:
            if line.startswith('MemTotal'):
                ram_mb = int(line.split()[1]) // 1024
except OSError:
    pass
if ram_mb and ram_mb < 2000 and 'command: uvicorn' not in s:
    s = s.replace('container_name: elseware-backend\n',
                  'container_name: elseware-backend\n    command: uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --workers 2 --log-level info\n')
open(p, 'w', encoding='utf-8', newline='\n').write(s)
print('compose patched')
PYEOF
}

install_nginx_conf() {
  local variant="$1"
  mkdir -p "$ROOT/nginx/conf.d"
  cp "$ROOT/deploy/$variant" "$ROOT/nginx/conf.d/default.conf"
  if [ "$MODE" = "domain" ] && [ -n "${DOMAIN:-}" ]; then
    sed -i "s|server_name[[:space:]].*;|server_name $DOMAIN;|" "$ROOT/nginx/conf.d/default.conf"
    sed -i "s|live/[^/]*/|live/$DOMAIN/|" "$ROOT/nginx/conf.d/default.conf"
  fi
  log "nginx conf: $variant"
}

# ---------------------------------------------------------------- TLS
stage_tls_hooks() {
  mkdir -p /etc/letsencrypt/hooks /etc/letsencrypt/aliyun "$ROOT/scripts"
  cp "$ROOT/deploy/tls/aliyun_dns.py" /etc/letsencrypt/hooks/aliyun_dns.py
  cp "$ROOT/deploy/tls/dns-hook.sh" /etc/letsencrypt/hooks/dns-hook.sh
  cp "$ROOT/deploy/tls/renew-certs.sh" "$ROOT/scripts/renew-certs.sh"
  chmod +x "$ROOT/scripts/renew-certs.sh"
  ( crontab -l 2>/dev/null | grep -v renew-certs.sh || true; \
    echo "17 4 * * * $ROOT/scripts/renew-certs.sh >> /var/log/elseware-cert-renew.log 2>&1" ) | crontab -
}

have_cert() {
  [ -f "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" ]
}

issue_http01() {
  log "issuing certificate via HTTP-01 webroot"
  docker run --rm \
    -v /etc/letsencrypt:/etc/letsencrypt \
    -v "$ROOT/certbot/www:/var/www/certbot" \
    --network host \
    certbot/certbot certonly --webroot -w /var/www/certbot \
    -d "$DOMAIN" --email "${EMAIL:-admin@$DOMAIN}" --agree-tos --no-eff-email --non-interactive
}

issue_dns01() {
  if [ -z "$ALIYUN_AK" ] || [ -z "$ALIYUN_SK" ]; then
    if [ -f /etc/letsencrypt/aliyun/credentials.env ]; then
      log "using stored Aliyun credentials"
    else
      warn "no Aliyun credentials - certificate issuance deferred"
      warn "later: export ALIYUN_AK/ALIYUN_SK and run: bash deploy.sh cert"
      return 1
    fi
  else
    umask 077
    printf 'ALIYUN_AK=%s\nALIYUN_SK=%s\n' "$ALIYUN_AK" "$ALIYUN_SK" > /etc/letsencrypt/aliyun/credentials.env
  fi
  log "issuing certificate via DNS-01 (Aliyun)"
  docker run --rm \
    -v /etc/letsencrypt:/etc/letsencrypt \
    --network host \
    certbot/certbot certonly --manual --preferred-challenges dns \
    --manual-auth-hook "sh /etc/letsencrypt/hooks/dns-hook.sh add" \
    --manual-cleanup-hook "sh /etc/letsencrypt/hooks/dns-hook.sh cleanup" \
    -d "$DOMAIN" --email "${EMAIL:-admin@$DOMAIN}" --agree-tos --no-eff-email --non-interactive
}

ensure_certificate() {
  [ "$MODE" = "domain" ] || return 0
  stage_tls_hooks
  if have_cert; then
    log "certificate already present for $DOMAIN"
    install_nginx_conf "conf-domain.conf"
    return 0
  fi
  install_nginx_conf "conf-domain-acme.conf"
  docker compose up -d nginx >/dev/null 2>&1 || true
  sleep 3
  local ok=0
  if [ "${TLS_METHOD:-dns01}" = "http01" ]; then
    issue_http01 && ok=1
    [ "$ok" = 1 ] || { warn "HTTP-01 failed, falling back to DNS-01"; issue_dns01 && ok=1; } || true
  else
    issue_dns01 && ok=1 || true
  fi
  if [ "$ok" = 1 ] && have_cert; then
    log "certificate issued - enabling HTTPS"
    install_nginx_conf "conf-domain.conf"
    sed -i 's/^SSL_ENABLED=.*/SSL_ENABLED=true/' "$ROOT/.env"
    return 0
  fi
  warn "HTTPS not active yet; serving HTTP-only for $DOMAIN until a certificate is issued"
  return 0
}

# ---------------------------------------------------------------- main
if [ "$ACTION" = "cert" ]; then
  [ -n "$DOMAIN" ] || die "DOMAIN unknown - set DOMAIN=... or run a full deploy first"
  MODE="domain"
  ensure_certificate
  docker compose -f "$ROOT/docker-compose.yml" restart nginx
  exit 0
fi

if [ "$EXISTING" = 1 ]; then
  log "existing installation detected - upgrade mode (no questions)"
  [ -n "$MODE" ] || MODE="domain"
else
  ask_mode; ask_domain; ask_tls
fi
save_state

ensure_docker
ensure_registry_mirrors
ensure_swap
pull_base_images
generate_env
patch_compose

log "building images"
docker compose build 2>&1 | tail -2

if [ "$MODE" = "domain" ]; then
  mkdir -p "$ROOT/certbot/www"
  ensure_certificate
else
  install_nginx_conf "conf-ip.conf"
fi

log "starting services"
docker compose up -d

log "waiting for health"
for _ in $(seq 1 30); do
  if curl -sf http://127.0.0.1/health >/dev/null 2>&1; then break; fi
  sleep 2
done
curl -sf http://127.0.0.1/health >/dev/null || die "backend did not become healthy - check: docker compose logs backend"

echo ""
echo "============================================================"
echo " Elseware Prompt Studio v$VERSION is up"
if [ "$MODE" = "domain" ] && have_cert; then
  echo "   URL:        https://$DOMAIN"
elif [ "$MODE" = "domain" ]; then
  echo "   URL:        http://$DOMAIN  (HTTPS pending certificate)"
else
  echo "   URL:        http://$(hostname -I | awk '{print $1}')"
fi
echo "   Next step:  open the URL and complete the onboarding"
echo "               wizard (admin account + AI model connection)."
echo "   Logs:       docker compose logs -f backend"
echo "============================================================"

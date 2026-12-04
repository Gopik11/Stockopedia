#!/usr/bin/env bash
# Put StockNova India (compose project stocknova-in) behind host nginx + Let's Encrypt.
# Run on the VPS as root. Does not touch the US production stack (stocknova).
#
#   deploy/enable_https_in.sh enable <domain> <email>
#   deploy/enable_https_in.sh lock-ports
#
# Prerequisites:
#   - India stack already running (docker compose -p stocknova-in ...)
#   - DNS A record for <domain> -> this server
#   - No other enabled nginx site claims server_name <domain>
set -euo pipefail

APP_DIR="${APP_DIR:-/root/stocknova}"
STAGING_DIR="${STAGING_DIR:-/root/stocknova-in}"
EXPECTED_IP="${EXPECTED_IP:-145.223.90.247}"
SITE_NAME="stocknova-in"
SITE_AVAILABLE="/etc/nginx/sites-available/$SITE_NAME"
SITE_ENABLED="/etc/nginx/sites-enabled/$SITE_NAME"
TEMPLATE="$APP_DIR/deploy/nginx/stocknova-in.conf.template"
ENV_FILE="$STAGING_DIR/.env"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

die() { echo "ERROR: $*" >&2; exit 1; }
step() { echo; echo "==> $*"; }

env_get() { grep -E "^$1=" "$ENV_FILE" | tail -1 | cut -d= -f2- || true; }
env_set() {
  local key="$1" value="$2"
  if grep -qE "^$key=" "$ENV_FILE"; then
    sed -i "s|^$key=.*|$key=$value|" "$ENV_FILE"
  else
    printf '%s=%s\n' "$key" "$value" >> "$ENV_FILE"
  fi
}

compose_in() {
  (cd "$APP_DIR" && docker compose -p stocknova-in --env-file "$ENV_FILE" \
    -f docker-compose.yml -f deploy/india-staging/compose.caps.yml "$@")
}

cmd_enable() {
  local domain="${1:-}" email="${2:-}"
  [ -n "$domain" ] && [ -n "$email" ] || die "usage: $0 enable <domain> <email>"
  [[ "$domain" =~ ^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]] || die "'$domain' doesn't look like a hostname"
  [ "$(id -u)" -eq 0 ] || die "run as root"
  [ -f "$TEMPLATE" ] || die "missing $TEMPLATE (git pull in $APP_DIR first)"
  [ -f "$ENV_FILE" ] || die "missing $ENV_FILE (deploy India staging once first)"
  command -v certbot >/dev/null || die "certbot is not installed"

  step "DNS: $domain must resolve to $EXPECTED_IP"
  local resolved
  resolved="$(getent ahostsv4 "$domain" | awk '{print $1}' | sort -u | tr '\n' ' ')"
  echo "resolves to: ${resolved:-nothing}"
  [[ " $resolved " == *" $EXPECTED_IP "* ]] || die "add an A record $domain -> $EXPECTED_IP and wait for propagation"

  local backend_port frontend_port
  backend_port="$(env_get BACKEND_PORT)"; backend_port="${backend_port:-8200}"
  frontend_port="$(env_get FRONTEND_PORT)"; frontend_port="${frontend_port:-8280}"

  step "nginx: install $SITE_NAME (backend :$backend_port, frontend :$frontend_port)"
  if grep -rqs "server_name[^;]*\b$domain\b" /etc/nginx/sites-enabled/ --exclude="$SITE_NAME"; then
    die "another enabled site already serves $domain — disable or reassign it first"
  fi
  [ -f "$SITE_AVAILABLE" ] && cp -p "$SITE_AVAILABLE" "$SITE_AVAILABLE.bak-$STAMP"
  sed -e "s|__DOMAIN__|$domain|g" -e "s|__BACKEND_PORT__|$backend_port|g" -e "s|__FRONTEND_PORT__|$frontend_port|g" \
    "$TEMPLATE" > "$SITE_AVAILABLE"
  ln -sfn "$SITE_AVAILABLE" "$SITE_ENABLED"
  if ! nginx -t; then
    rm -f "$SITE_ENABLED"
    die "nginx -t failed; $SITE_NAME was disabled again"
  fi
  systemctl reload nginx

  step "certbot: certificate for $domain"
  certbot --nginx -d "$domain" --cert-name "$SITE_NAME" --redirect \
    --non-interactive --agree-tos -m "$email"
  nginx -t
  systemctl reload nginx

  step "app: point India stack at https://$domain (backup: .env.bak-$STAMP)"
  cp -p "$ENV_FILE" "$ENV_FILE.bak-$STAMP"
  env_set VITE_API_BASE_URL "https://$domain/api"
  env_set VITE_WS_BASE_URL "wss://$domain/api"
  # Own domain + apex marketing/admin origins (cross-origin login handoff).
  env_set CORS_ORIGINS "https://$domain,https://nextiquity.com,https://www.nextiquity.com"
  env_set API_ROOT_PATH "/api"
  env_set PUBLIC_APP_URL "https://$domain"
  # Keep MARKET=IN and EOD_PROVIDER if already set
  compose_in up -d --build backend frontend

  step "verify"
  local ok=1
  for _ in $(seq 1 30); do
    if curl -fsS -m 10 "https://$domain/api/health" | grep -q '"status"'; then ok=0; break; fi
    sleep 5
  done
  [ "$ok" -eq 0 ] || die "https://$domain/api/health did not respond within 150s"
  curl -fsS -m 10 -o /dev/null "https://$domain/" || die "https://$domain/ did not load"
  echo "OK: https://$domain/ and https://$domain/api/health"
  echo
  echo "Next: open https://$domain/ in a browser. Then lock ports with:"
  echo "  $0 lock-ports"
}

cmd_lock_ports() {
  [ "$(id -u)" -eq 0 ] || die "run as root"
  local cors domain
  cors="$(env_get CORS_ORIGINS)"
  [[ "$cors" == https://* ]] || die "HTTPS isn't enabled yet (CORS_ORIGINS=$cors); run '$0 enable' first"
  domain="${cors%%,*}"
  domain="${domain#https://}"
  curl -fsS -m 10 "https://$domain/api/health" >/dev/null || die "https://$domain/api/health isn't healthy; not locking ports"

  step "bind India backend/frontend to 127.0.0.1 (backup: .env.bak-$STAMP)"
  cp -p "$ENV_FILE" "$ENV_FILE.bak-$STAMP"
  env_set BACKEND_BIND "127.0.0.1"
  env_set FRONTEND_BIND "127.0.0.1"
  compose_in up -d backend frontend

  step "verify"
  sleep 5
  curl -fsS -m 10 "https://$domain/api/health" >/dev/null || die "health failed after locking ports"
  echo "OK: https://$domain still healthy; India ports bound to 127.0.0.1"
}

case "${1:-}" in
  enable) shift; cmd_enable "$@" ;;
  lock-ports) cmd_lock_ports ;;
  *) die "usage: $0 enable <domain> <email> | $0 lock-ports" ;;
esac

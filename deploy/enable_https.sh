#!/usr/bin/env bash
# Put StockNova behind the VPS's host nginx with a Let's Encrypt certificate.
# Run on the VPS as root, from the StockNova checkout (/root/stocknova).
#
#   deploy/enable_https.sh enable <domain> <email>
#       1. checks <domain> resolves to this server (EXPECTED_IP)
#       2. installs the StockNova nginx site (only that site; `nginx -t` gates
#          every reload, and a failed test removes the new site again)
#       3. `certbot --nginx` for <domain> (adds TLS + the HTTP->HTTPS redirect)
#       4. points the app at https://<domain> in .env (backed up first) and
#          rebuilds the backend + frontend
#       5. verifies https://<domain>/ and https://<domain>/api/health
#   -> check the site in a browser, then:
#   deploy/enable_https.sh lock-ports
#       binds the backend/frontend ports to 127.0.0.1 so plain HTTP on
#       :8100/:8180 is no longer reachable and nginx is the only way in
#       (which also makes the X-Forwarded-Proto header trustworthy).
#
# Shared host: never edits or reloads anything belonging to the other sites
# beyond the nginx reload every site change needs.
set -euo pipefail

APP_DIR="${APP_DIR:-/root/stocknova}"
EXPECTED_IP="${EXPECTED_IP:-145.223.90.247}"
SITE_NAME="stocknova"
SITE_AVAILABLE="/etc/nginx/sites-available/$SITE_NAME"
SITE_ENABLED="/etc/nginx/sites-enabled/$SITE_NAME"
TEMPLATE="$APP_DIR/deploy/nginx/stocknova.conf.template"
ENV_FILE="$APP_DIR/.env"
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

compose() { (cd "$APP_DIR" && docker compose -p stocknova "$@"); }

cmd_enable() {
  local domain="${1:-}" email="${2:-}"
  [ -n "$domain" ] && [ -n "$email" ] || die "usage: $0 enable <domain> <email>"
  [[ "$domain" =~ ^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]] || die "'$domain' doesn't look like a hostname"
  [ "$(id -u)" -eq 0 ] || die "run as root"
  [ -f "$TEMPLATE" ] || die "missing $TEMPLATE (git pull first)"
  [ -f "$ENV_FILE" ] || die "missing $ENV_FILE"
  command -v certbot >/dev/null || die "certbot is not installed"

  step "DNS: $domain must resolve to $EXPECTED_IP"
  local resolved
  resolved="$(getent ahostsv4 "$domain" | awk '{print $1}' | sort -u | tr '\n' ' ')"
  echo "resolves to: ${resolved:-nothing}"
  [[ " $resolved " == *" $EXPECTED_IP "* ]] || die "add an A record $domain -> $EXPECTED_IP and wait for it to propagate"

  local backend_port frontend_port
  backend_port="$(env_get BACKEND_PORT)"; backend_port="${backend_port:-8000}"
  frontend_port="$(env_get FRONTEND_PORT)"; frontend_port="${frontend_port:-8080}"

  step "nginx: install the $SITE_NAME site (backend :$backend_port, frontend :$frontend_port)"
  if grep -rqs "server_name[^;]*\b$domain\b" /etc/nginx/sites-enabled/ --exclude="$SITE_NAME"; then
    die "another enabled site already serves $domain"
  fi
  [ -f "$SITE_AVAILABLE" ] && cp -p "$SITE_AVAILABLE" "$SITE_AVAILABLE.bak-$STAMP"
  sed -e "s|__DOMAIN__|$domain|g" -e "s|__BACKEND_PORT__|$backend_port|g" -e "s|__FRONTEND_PORT__|$frontend_port|g" \
    "$TEMPLATE" > "$SITE_AVAILABLE"
  ln -sfn "$SITE_AVAILABLE" "$SITE_ENABLED"
  if ! nginx -t; then
    rm -f "$SITE_ENABLED"
    die "nginx -t failed; the $SITE_NAME site was disabled again and nothing was reloaded"
  fi
  systemctl reload nginx

  step "certbot: certificate for $domain (adds TLS + redirect to the site)"
  certbot --nginx -d "$domain" --cert-name "$SITE_NAME" --redirect \
    --non-interactive --agree-tos -m "$email"
  nginx -t

  step "app: point StockNova at https://$domain (backup: .env.bak-$STAMP)"
  cp -p "$ENV_FILE" "$ENV_FILE.bak-$STAMP"
  env_set VITE_API_BASE_URL "https://$domain/api"
  env_set VITE_WS_BASE_URL "wss://$domain/api"
  # Own domain + apex marketing/admin origins (cross-origin login handoff).
  env_set CORS_ORIGINS "https://$domain,https://nextiquity.com,https://www.nextiquity.com"
  env_set API_ROOT_PATH "/api"
  compose up -d --build backend frontend

  step "verify"
  local ok=1
  for _ in $(seq 1 30); do
    if curl -fsS -m 10 "https://$domain/api/health" | grep -q '"status":"ok"'; then ok=0; break; fi
    sleep 5
  done
  [ "$ok" -eq 0 ] || die "https://$domain/api/health did not report ok within 150s (see: docker compose -p stocknova logs backend)"
  curl -fsS -m 10 -o /dev/null "https://$domain/" || die "https://$domain/ did not load"
  echo "OK: https://$domain/ and https://$domain/api/health"
  echo
  echo "Next: sign in at https://$domain/ and check the dashboard. Then close plain HTTP with:"
  echo "  $0 lock-ports"
}

cmd_lock_ports() {
  [ "$(id -u)" -eq 0 ] || die "run as root"
  local cors
  cors="$(env_get CORS_ORIGINS)"
  [[ "$cors" == https://* ]] || die "HTTPS isn't enabled yet (CORS_ORIGINS=$cors); run '$0 enable' first"
  local domain="${cors%%,*}"
  domain="${domain#https://}"
  curl -fsS -m 10 "https://$domain/api/health" | grep -q '"status":"ok"' || die "https://$domain/api/health isn't healthy; not locking ports"

  step "bind backend/frontend to 127.0.0.1 (backup: .env.bak-$STAMP)"
  cp -p "$ENV_FILE" "$ENV_FILE.bak-$STAMP"
  env_set BACKEND_BIND "127.0.0.1"
  env_set FRONTEND_BIND "127.0.0.1"
  compose up -d backend frontend

  step "verify"
  sleep 5
  curl -fsS -m 10 "https://$domain/api/health" | grep -q '"status":"ok"' || die "https://$domain/api/health failed after locking ports (undo: cp $ENV_FILE.bak-$STAMP $ENV_FILE && cd $APP_DIR && docker compose -p stocknova up -d backend frontend)"
  echo "OK: https://$domain still healthy; :$(env_get BACKEND_PORT) and :$(env_get FRONTEND_PORT) now answer only on 127.0.0.1"
}

case "${1:-}" in
  enable) shift; cmd_enable "$@" ;;
  lock-ports) cmd_lock_ports ;;
  *) die "usage: $0 enable <domain> <email> | $0 lock-ports" ;;
esac

#!/usr/bin/env bash
# Publish the static marketing site at nextiquity.com (+ www) with HTTPS.
# Does not replace US/India app stacks. Run as root from /root/stocknova.
#
#   deploy/enable_marketing.sh enable nextiquity.com gopi.k@live.com
#
# After enable, add https://nextiquity.com and https://www.nextiquity.com to
# CORS_ORIGINS on both regional .env files if Platform admin cross-origin login is needed.
set -euo pipefail

APP_DIR="${APP_DIR:-/root/stocknova}"
EXPECTED_IP="${EXPECTED_IP:-145.223.90.247}"
SITE_NAME="nextiquity-marketing"
SITE_AVAILABLE="/etc/nginx/sites-available/$SITE_NAME"
SITE_ENABLED="/etc/nginx/sites-enabled/$SITE_NAME"
TEMPLATE="$APP_DIR/deploy/nginx/nextiquity-marketing.conf.template"
WEB_ROOT="/var/www/nextiquity"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

die() { echo "ERROR: $*" >&2; exit 1; }
step() { echo; echo "==> $*"; }

cmd_enable() {
  local domain="${1:-}" email="${2:-}"
  [ -n "$domain" ] && [ -n "$email" ] || die "usage: $0 enable <domain> <email>"
  [ "$(id -u)" -eq 0 ] || die "run as root"
  [ -f "$TEMPLATE" ] || die "missing $TEMPLATE (git pull first)"
  [ -d "$APP_DIR/marketing" ] || die "missing $APP_DIR/marketing"
  command -v certbot >/dev/null || die "certbot is not installed"

  step "DNS: $domain and www.$domain must resolve to $EXPECTED_IP"
  for host in "$domain" "www.$domain"; do
    local resolved
    resolved="$(getent ahostsv4 "$host" | awk '{print $1}' | sort -u | tr '\n' ' ')"
    echo "$host -> ${resolved:-nothing}"
    [[ " $resolved " == *" $EXPECTED_IP "* ]] || die "point $host A record to $EXPECTED_IP"
  done

  step "publish static files to $WEB_ROOT"
  mkdir -p "$WEB_ROOT"
  rsync -a --delete "$APP_DIR/marketing/" "$WEB_ROOT/"

  step "nginx: install $SITE_NAME"
  if grep -rqs "server_name[^;]*\b$domain\b" /etc/nginx/sites-enabled/ --exclude="$SITE_NAME"; then
    die "another enabled site already claims $domain — remove or rename it first (e.g. AetherTrade default)"
  fi
  [ -f "$SITE_AVAILABLE" ] && cp -p "$SITE_AVAILABLE" "$SITE_AVAILABLE.bak-$STAMP"
  sed -e "s|__DOMAIN__|$domain|g" "$TEMPLATE" > "$SITE_AVAILABLE"
  ln -sfn "$SITE_AVAILABLE" "$SITE_ENABLED"
  if ! nginx -t; then
    rm -f "$SITE_ENABLED"
    die "nginx -t failed; site not enabled"
  fi
  systemctl reload nginx

  step "certbot: certificate for $domain and www.$domain"
  certbot --nginx -d "$domain" -d "www.$domain" --cert-name "$SITE_NAME" --redirect \
    --non-interactive --agree-tos -m "$email"
  nginx -t && systemctl reload nginx

  step "verify"
  curl -fsS -o /dev/null "https://$domain/" || die "https://$domain/ did not load"
  curl -fsS -o /dev/null "https://$domain/admin.html" || die "https://$domain/admin.html did not load"
  echo "OK: https://$domain/ and https://www.$domain/"
  echo
  echo "Optional: allow Platform admin cross-origin login by appending to CORS_ORIGINS on US and India:"
  echo "  https://$domain,https://www.$domain"
  echo "Then restart each regional backend."
}

case "${1:-}" in
  enable) shift; cmd_enable "$@" ;;
  *) die "usage: $0 enable <domain> <email>" ;;
esac

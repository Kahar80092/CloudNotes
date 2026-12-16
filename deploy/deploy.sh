#!/usr/bin/env bash
set -euo pipefail
umask 022

if [[ $EUID != 0 || $# != 1 ]]; then
  echo "Usage: sudo bash deploy.sh /absolute/path/to/application.tar.gz" >&2
  exit 2
fi

root=/opt/cloudnotes
exec 9>/run/lock/cloudnotes-deploy.lock
flock -n 9
. /etc/os-release
printf 'Server OS: %s\n' "$PRETTY_NAME"
free -h
df -h /
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get upgrade -y -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3 python3-venv python3-pip nginx curl ca-certificates
getent passwd cloudnotes >/dev/null || useradd --system --user-group --no-create-home --shell /usr/sbin/nologin cloudnotes
install -d -m 0755 "$root/releases" /etc/cloudnotes
install -d -m 0700 -o cloudnotes -g cloudnotes /var/lib/cloudnotes /var/lib/cloudnotes/uploads

if [[ ! -f /etc/cloudnotes/cloudnotes.env ]]; then
  (
    umask 077
    python3 -c 'import secrets; print("SECRET_KEY=" + secrets.token_hex(32))'
    printf '%s\n' 'STORAGE_PROVIDER=local' 'AWS_REGION=ap-south-1' 'MAX_UPLOAD_MB=20' 'SESSION_COOKIE_SECURE=0' 'FLASK_DEBUG=0' 'DATABASE_URL=sqlite:////var/lib/cloudnotes/cloudnotes.db' 'UPLOAD_DIRECTORY=/var/lib/cloudnotes/uploads'
  ) > /etc/cloudnotes/cloudnotes.env
fi
chmod 0600 /etc/cloudnotes/cloudnotes.env

release=$(mktemp -d "$root/releases/release.XXXXXXXX")
chmod 0755 "$release"
tar -xzf "$1" -C "$release" --no-same-owner --no-same-permissions
python3 --version
python3 -m venv "$release/.venv"
"$release/.venv/bin/python" -m pip install --no-cache-dir -r "$release/deploy/requirements.txt"
(cd "$release" && "$release/.venv/bin/python" -m pytest -q)

# Debian's stock Nginx site listens publicly. Disable it only if it is the
# standard symlink. Existing custom configurations remain under admin control.
default=/etc/nginx/sites-enabled/default
if [[ -L $default && $(readlink -f "$default") == /etc/nginx/sites-available/default ]]; then
  unlink "$default"
fi
install -m 0644 "$release/deploy/cloudnotes.nginx" /etc/nginx/sites-available/cloudnotes
ln -sfn /etc/nginx/sites-available/cloudnotes /etc/nginx/sites-enabled/cloudnotes
nginx -t
install -m 0644 "$release/deploy/cloudnotes.service" /etc/systemd/system/cloudnotes.service

previous=$(readlink "$root/current" || true)
switch_release() {
  ln -sfn "$1" "$root/.current-next"
  mv -Tf "$root/.current-next" "$root/current"
}
switch_release "$release"
systemctl daemon-reload
systemctl enable cloudnotes nginx
systemctl restart cloudnotes
systemctl restart nginx

if ! curl --retry 6 --retry-connrefused --retry-delay 1 -fsS -o /dev/null http://127.0.0.1:8080/; then
  journalctl -u cloudnotes -n 40 --no-pager
  if [[ -n $previous ]]; then
    switch_release "$previous"
    systemctl restart cloudnotes
  fi
  exit 1
fi
systemctl is-active cloudnotes nginx
systemctl is-enabled cloudnotes nginx

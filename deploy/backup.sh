#!/usr/bin/env bash
set -euo pipefail
umask 077
if [[ $EUID != 0 || $# != 1 || -e $1 ]]; then
  echo "Usage: sudo bash backup.sh /absolute/path/to/new-backup.tar.gz" >&2
  exit 2
fi
exec 9>/run/lock/cloudnotes-deploy.lock
flock -n 9
if systemctl is-active --quiet cloudnotes; then
  trap 'systemctl start cloudnotes' EXIT
  systemctl stop cloudnotes
fi
tar -czf "$1" -C /var/lib cloudnotes
printf 'Backup saved to %s\n' "$1"

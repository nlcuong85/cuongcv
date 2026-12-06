#!/usr/bin/env bash
set -euo pipefail

target="${1:-root@100.124.166.95}"
kit_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
backup_dir="${kit_dir}/backups"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
out="${backup_dir}/traffic-${stamp}.sqlite"

umask 077
mkdir -p "${backup_dir}"
temp="$(mktemp "${backup_dir}/.traffic-backup.XXXXXX")"
trap 'rm -f -- "${temp}"' EXIT
ssh -o BatchMode=yes "${target}" 'python3 - /var/lib/mezzo-traffic/traffic.sqlite -' \
  < "${kit_dir}/scripts/sqlite_snapshot.py" > "${temp}"
python3 "${kit_dir}/scripts/sqlite_snapshot.py" "${temp}"
# Link a new snapshot without overwriting an earlier backup.
ln "${temp}" "${out}"
du -h "${out}"
echo "Backup written: ${out}"

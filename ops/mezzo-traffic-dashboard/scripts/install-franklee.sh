#!/usr/bin/env bash
set -euo pipefail

target="${1:-root@100.124.166.95}"
kit_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
release_sha="$(git -C "${kit_dir}" rev-parse HEAD)"
test -z "$(git -C "${kit_dir}" status --porcelain --untracked-files=no -- .)"

echo "Installing Mezzo traffic dashboard on ${target}"

ssh "${target}" 'set -e
install -d -m 0755 /usr/local/lib/mezzo-traffic
install -d -m 0755 /usr/local/lib/mezzo-traffic/scripts
install -d -m 0755 /var/lib/mezzo-traffic
install -d -m 0755 /var/lib/mezzo-traffic/public
install -d -m 0755 /etc/systemd/system
'

scp "${kit_dir}/traffic_dashboard.py" "${target}:/usr/local/lib/mezzo-traffic/traffic_dashboard.py"
scp "${kit_dir}/traffic_dashboard.html" "${target}:/usr/local/lib/mezzo-traffic/traffic_dashboard.html"
scp "${kit_dir}/scripts/"*.py "${target}:/usr/local/lib/mezzo-traffic/scripts/"
scp "${kit_dir}/systemd/franklee/traffic-reliability.service" "${kit_dir}/systemd/franklee/traffic-reliability.timer" "${kit_dir}/systemd/franklee/traffic-backup.service" "${kit_dir}/systemd/franklee/traffic-backup.timer" "${target}:/etc/systemd/system/"
scp "${kit_dir}/systemd/franklee/traffic-dashboard.service" "${target}:/etc/systemd/system/traffic-dashboard.service"
scp "${kit_dir}/systemd/franklee/traffic-collect.service" "${target}:/etc/systemd/system/traffic-collect.service"
scp "${kit_dir}/systemd/franklee/traffic-collect.timer" "${target}:/etc/systemd/system/traffic-collect.timer"

ssh "${target}" 'set -e
chmod 0755 /usr/local/lib/mezzo-traffic/traffic_dashboard.py
python3 -m py_compile /usr/local/lib/mezzo-traffic/traffic_dashboard.py
systemctl daemon-reload
systemctl enable traffic-dashboard.service
systemctl restart traffic-dashboard.service
systemctl enable --now traffic-collect.timer
systemctl start traffic-collect.service || true
systemctl enable --now traffic-backup.timer traffic-reliability.timer
sleep 1
systemctl --no-pager --full status traffic-dashboard.service | sed -n "1,18p"
systemctl --no-pager --full status traffic-collect.timer | sed -n "1,18p"
curl -fsS http://100.124.166.95:3030/traffic/api/summary >/dev/null
'

ssh "${target}" python3 - "${release_sha}" <<'PY'
import hashlib, json, pathlib, re, sys
sha=sys.argv[1]
assert re.fullmatch('[a-f0-9]{40}',sha)
pathlib.Path('/etc/mezzo-traffic-release.env').write_text('MEZZO_RELEASE_SHA='+sha+'\n')
root=pathlib.Path('/usr/local/lib/mezzo-traffic')
pathlib.Path('/etc/mezzo-traffic-source-hashes.json').write_text(json.dumps({
    name:hashlib.sha256((root/name).read_bytes()).hexdigest()
    for name in ('traffic_dashboard.py','traffic_dashboard.html')}))
PY
ssh "${target}" 'systemctl restart traffic-dashboard.service; systemctl start traffic-backup.service; systemctl start traffic-reliability.service'

echo "Franklee traffic dashboard install complete."

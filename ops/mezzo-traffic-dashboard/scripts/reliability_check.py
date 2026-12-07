#!/usr/bin/env python3
"""Reconcile analytics and alarm on ingestion/publishing failures; never sends MCP checks."""
import argparse
import json
import sys
import shutil
import time
import urllib.request
from pathlib import Path

def assess(data):
    r = data.get('reliability', {})
    failures = [name for name, valid in r.get('reconciliation', {}).items() if not valid]
    required = {'requests_vs_clients', 'requests_vs_trend', 'requests_vs_heatmap',
                'pages_vs_routes', 'operation_totals', 'outcomes_bounded', 'aligned_city_outcomes'}
    if not required.issubset(r.get('reconciliation', {})): failures.append('reconciliation_contract_missing')
    if r.get('collectorState') != 'current':
        failures.append('collector_' + r.get('collectorState', 'unknown'))
    if r.get('publisherAgeSeconds') is None or r['publisherAgeSeconds'] > 180:
        failures.append('public_snapshot_stale')
    if r.get('revision') == 'unversioned': failures.append('unversioned_release')
    expected = os_revision()
    if expected and r.get('revision') != expected: failures.append('revision_mismatch')
    return failures

def os_revision():
    import os
    return os.environ.get('MEZZO_RELEASE_SHA')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url', default='http://100.124.166.95:3030/traffic/api/summary')
    p.add_argument('--state', type=Path)
    p.add_argument('--mcp-health', default='http://127.0.0.1:5920/health')
    p.add_argument('--expected-hashes', type=Path, default=Path('/etc/mezzo-traffic-source-hashes.json'))
    p.add_argument('--backup-dir', type=Path, default=Path('/var/backups/mezzo-traffic'))
    args = p.parse_args()
    try:
        with urllib.request.urlopen(args.url, timeout=20) as response:
            data = json.load(response)
        failures = assess(data)
        with urllib.request.urlopen(args.mcp_health, timeout=10) as response:
            health = json.load(response)
        telemetry = health.get('telemetry', {})
        if not telemetry.get('durableEnabled') or telemetry.get('lastWriteSucceeded') is not True:
            failures.append('mcp_durable_telemetry_not_healthy')
        total, used, _ = shutil.disk_usage('/')
        if used / total >= 0.85: failures.append('disk_usage_above_85_percent')
        r = data['reliability']
        if not args.expected_hashes.exists():
            failures.append('source_hash_baseline_missing')
        elif json.loads(args.expected_hashes.read_text()) != r['sourceHashes']:
            failures.append('deployed_source_drift')
        backups = list(args.backup_dir.glob('*.verification.json'))
        if not backups:
            failures.append('verified_backup_missing')
        else:
            latest = max(backups, key=lambda path:path.stat().st_mtime)
            if time.time() - latest.stat().st_mtime > 26 * 3600 or not json.loads(latest.read_text()).get('ok'):
                failures.append('verified_backup_stale_or_failed')
        previous = json.loads(args.state.read_text()) if args.state and args.state.exists() else {}
        diagnostics = r.get('diagnostics', {})
        for key in ('rejected_events', 'malformed_lines', 'checks_missing_outcome', 'spool_write_failures'):
            if diagnostics.get(key, 0) > previous.get('diagnostics', {}).get(key, 0):
                failures.append('new_' + key)
        result = {'ok': not failures, 'failures': failures, 'diagnostics': diagnostics,
                  'revision': r['revision'], 'sourceHashes': r['sourceHashes']}
    except Exception as error:
        result = {'ok': False, 'failures': ['monitor_request_failed'], 'errorType': type(error).__name__}
    result['checkedAt'] = int(time.time())
    if args.state:
        args.state.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.state.with_suffix('.tmp')
        temporary.write_text(json.dumps(result) + '\n')
        temporary.replace(args.state)
    print(json.dumps(result))
    return 0 if result['ok'] else 1

if __name__ == '__main__':
    sys.exit(main())

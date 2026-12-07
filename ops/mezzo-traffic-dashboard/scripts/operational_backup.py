#!/usr/bin/env python3
"""Daily private backup. Existing history is never deleted by this command."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from sqlite_snapshot import snapshot
from restore_rehearsal import rehearse

root = Path(os.environ.get('MEZZO_BACKUP_DIR', '/var/backups/mezzo-traffic'))
root.mkdir(parents=True, exist_ok=True, mode=0o700)
source = Path(os.environ.get('MEZZO_TRAFFIC_DB', '/var/lib/mezzo-traffic/traffic.sqlite'))
destination = root / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '.sqlite')
snapshot(source, destination)
report = rehearse(destination)
destination.with_suffix('.verification.json').write_text(json.dumps(report) + '\n')
print(json.dumps({'snapshot': str(destination), **report}))

#!/usr/bin/env python3
"""Private, low-overhead traffic dashboard for the Mezzo control plane."""
from __future__ import annotations

import argparse, json, os, re, sqlite3, subprocess, time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

DB = Path(os.environ.get('MEZZO_TRAFFIC_DB', '/var/lib/mezzo-traffic/traffic.sqlite'))
PUBLIC_SUMMARY_DIR = Path(os.environ.get('MEZZO_PUBLIC_SUMMARY_DIR', '/var/lib/mezzo-traffic/public'))
LOGS = {
    'pmlecuong.com': Path('/DATA/AppData/nginxproxymanager/data/logs/proxy-host-2_access.log'),
    'maytrevannguyen.com': Path('/DATA/AppData/nginxproxymanager/data/logs/proxy-host-3_access.log'),
    'trangluc.com': Path('/DATA/AppData/nginxproxymanager/data/logs/proxy-host-4_access.log'),
    'productvn.com': Path('/DATA/AppData/nginxproxymanager/data/logs/proxy-host-5_access.log'),
    'tranjstudio.com': Path('/DATA/AppData/nginxproxymanager/data/logs/proxy-host-6_access.log'),
}
MCP_CONTAINER = 'application-package-mcp'
LINE = re.compile(r'^\[([^]]+)\].*? - (\d{3}) \d{3} - .*? \[Length (\d+)\]')
UNITS = {'B': 1, 'KB': 1024, 'MB': 1024**2, 'GB': 1024**3, 'TB': 1024**4}

def db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB)
    c.execute('create table if not exists offsets (path text primary key, pos integer not null)')
    c.execute('create table if not exists web (bucket integer, site text, requests integer, bytes integer, errors integer, primary key(bucket,site))')
    c.execute('create table if not exists counters (name text primary key, rx integer, tx integer)')
    c.execute('create table if not exists containers (bucket integer, name text, rx integer, tx integer, primary key(bucket,name))')
    c.execute('create table if not exists mcp (bucket integer primary key, calls integer, initializations integer, errors integer, latency_ms integer)')
    c.execute('create table if not exists mcp_tools (bucket integer, tool text, calls integer, errors integer, primary key(bucket,tool))')
    c.execute('create table if not exists mcp_check_outcomes (bucket integer, tool text, attempts integer, successes integer, primary key(bucket,tool))')
    c.execute('create table if not exists mcp_cover_check_counts (bucket integer primary key, successes integer)')
    c.execute('create table if not exists mcp_city_operations (bucket integer, country text, region text, city text, category text, operation text, calls integer, errors integer, check_attempts integer, check_successes integer, primary key(bucket,country,region,city,category,operation))')
    c.execute('create table if not exists mcp_traffic_v2 (bucket integer, country text, region text, city text, client text, route_group text, method text, status integer, hits integer, primary key(bucket,country,region,city,client,route_group,method,status))')
    c.execute('create table if not exists mcp_log_cursor (path text primary key, device integer, inode integer, pos integer)')
    c.execute('create table if not exists analytics_meta (key text primary key, value text not null)')
    c.execute('create table if not exists analytics_diagnostics (name text primary key, count integer not null)')
    c.execute('create table if not exists telemetry_receipts (event_id text primary key, bucket integer not null)')
    c.execute('create index if not exists telemetry_receipts_bucket on telemetry_receipts(bucket)')
    cutover = c.execute('select min(bucket) from mcp_traffic_v2').fetchone()[0]
    if cutover is not None:
        c.execute("insert or ignore into analytics_meta values('traffic_cutover',?)", (str(cutover),))
    c.commit()
    return c

def diagnostic(c, name):
    c.execute('insert into analytics_diagnostics values(?,1) on conflict(name) do update set count=count+1', (name,))

def collect_web(c):
    for site, path in LOGS.items():
        if not path.exists(): continue
        size = path.stat().st_size
        old = c.execute('select pos from offsets where path=?', (str(path),)).fetchone()
        pos = old[0] if old else 0
        if pos > size: pos = 0
        with path.open('r', errors='replace') as f:
            f.seek(pos)
            for line in f:
                m = LINE.match(line)
                if not m: continue
                try: bucket = int(datetime.strptime(m.group(1), '%d/%b/%Y:%H:%M:%S %z').timestamp()) // 60 * 60
                except ValueError: continue
                status, length = int(m.group(2)), int(m.group(3))
                c.execute('insert into web values(?,?,?,?,?) on conflict(bucket,site) do update set requests=requests+1, bytes=bytes+excluded.bytes, errors=errors+excluded.errors', (bucket,site,1,length,int(status >= 400)))
            pos = f.tell()
        c.execute('insert into offsets values(?,?) on conflict(path) do update set pos=excluded.pos', (str(path),pos))

def as_bytes(value):
    m = re.match(r'([0-9.]+)\s*([KMGT]?B)', value.strip())
    return int(float(m.group(1)) * UNITS[m.group(2)]) if m else 0

def metric_location(value, uppercase=False):
    """Keep city dimensions bounded and safe for aggregate dashboard output."""
    text = str(value or 'unknown')
    text = re.sub(r'[^\w\s,.-]', '', text, flags=re.UNICODE)
    text = re.sub(r'\s+', ' ', text).strip()[:80]
    if not text:
        return 'unknown'
    return text.upper() if uppercase else text

def operation_category(method, operation):
    if method != 'tools/call':
        return 'protocol'
    if operation in CHECK_TOOLS:
        return 'feature_check'
    if operation in TOOL_NAMES:
        return 'setup_support'
    return 'other_tool'

def collect_containers(c):
    out = subprocess.run(['docker','stats','--no-stream','--format','{{.Name}}\t{{.NetIO}}'], capture_output=True, text=True, check=False).stdout
    bucket = int(time.time()) // 60 * 60
    for line in out.splitlines():
        if '\t' not in line: continue
        name, net = line.split('\t', 1)
        if name not in ('invidious','invidious-companion'): continue
        parts = net.split(' / ')
        if len(parts) != 2: continue
        rx, tx = as_bytes(parts[0]), as_bytes(parts[1])
        previous = c.execute('select rx,tx from counters where name=?',(name,)).fetchone()
        drx, dtx = (0,0) if not previous else (max(0,rx-previous[0]),max(0,tx-previous[1]))
        c.execute('insert into containers values(?,?,?,?) on conflict(bucket,name) do update set rx=rx+excluded.rx,tx=tx+excluded.tx',(bucket,name,drx,dtx))
        c.execute('insert into counters values(?,?,?) on conflict(name) do update set rx=excluded.rx,tx=excluded.tx',(name,rx,tx))

def collect_mcp(c):
    spool = Path(os.environ.get('MEZZO_MCP_SPOOL', '/var/lib/jobmcp-telemetry'))
    files = sorted(spool.glob('*.ndjson')) if spool.is_dir() else []
    if files:
        for path in files:
            collect_mcp_file(c, path)
        c.execute("insert or replace into analytics_meta values('input_source','durable_spool')")
        return
    path_text = subprocess.run(['docker', 'inspect', MCP_CONTAINER, '--format', '{{.LogPath}}'], capture_output=True, text=True, check=False).stdout.strip()
    if not path_text:
        raise RuntimeError('No MCP telemetry source available')
    path = Path(path_text)
    if not path.exists(): raise RuntimeError('MCP log source unavailable')
    # Drain retained Docker rotations oldest first while migrating to the spool.
    for rotated in sorted(path.parent.glob(path.name + '.[0-9]*'), reverse=True):
        if rotated.suffix != '.gz': collect_mcp_file(c, rotated)
    collect_mcp_file(c, path)
    c.execute("insert or replace into analytics_meta values('input_source','docker_fallback')")

def collect_mcp_file(c, path):
    # Serialize the cursor read with the count updates. The caller commits both.
    if not c.in_transaction:
        c.execute('begin immediate')
    with path.open('rb') as f:
        file = os.fstat(f.fileno())
        old = c.execute('select device,inode,pos from mcp_log_cursor where path=?', (str(path),)).fetchone()
        if not old or old[:2] != (file.st_dev, file.st_ino):
            old = c.execute('select device,inode,pos from mcp_log_cursor where device=? and inode=? order by pos desc limit 1',
                            (file.st_dev, file.st_ino)).fetchone()
        legacy = c.execute('select pos from offsets where path=?', (str(path),)).fetchone()
        pos = old[2] if old and old[:2] == (file.st_dev, file.st_ino) and old[2] <= file.st_size else 0
        if not old and legacy and legacy[0] <= file.st_size:
            pos = legacy[0]
        f.seek(pos)
        while True:
            start = f.tell()
            line = f.readline()
            if not line.endswith(b'\n'):
                f.seek(start)
                break
            try:
                message = line.decode('utf-8').strip()
                if message.startswith('{'):
                    entry = json.loads(message)
                    message = entry.get('log', '').strip()
            except (ValueError, TypeError, AttributeError):
                diagnostic(c, 'malformed_lines')
                continue
            if not message.startswith(('MCP_METRIC ', 'MCP_TRAFFIC_V2 ')):
                if message == 'MCP_TELEMETRY_WRITE_FAILED': diagnostic(c, 'spool_write_failures')
                continue
            try:
                packet = json.loads(message.split(' ', 1)[1])
                if not isinstance(packet, dict): raise ValueError()
                event_time = datetime.fromisoformat(packet['timestamp'].replace('Z', '+00:00'))
                if event_time.tzinfo is None: raise ValueError()
                bucket = int(event_time.timestamp()) // 60 * 60
                if bucket > int(time.time()) + 300: raise ValueError()
                if type(packet.get('status')) is not int or not 100 <= packet['status'] <= 599: raise ValueError()
                if message.startswith('MCP_METRIC ') and (
                    not isinstance(packet.get('rpcMethod'), str) or
                    type(packet.get('durationMs', 0)) is not int or packet.get('durationMs', 0) < 0
                ): raise ValueError()
                if message.startswith('MCP_TRAFFIC_V2 ') and (
                    packet.get('routeGroup') not in {*PAGE_ROUTES, 'mcp', 'health', 'kit', 'api', 'asset', 'other'} or
                    packet.get('method') not in ('GET', 'POST', 'OTHER') or
                    packet.get('client') not in ('agent_or_api', 'browser', 'bot_or_monitor', 'unknown', 'other')
                ): raise ValueError()
                if packet.get('schemaVersion') not in (None, 3): raise ValueError()
                event_id = packet.get('eventId')
                if event_id is not None:
                    if not re.fullmatch(r'[a-f0-9-]{36}', event_id): raise ValueError()
                    if not c.execute('insert or ignore into telemetry_receipts values(?,?)', (event_id, bucket)).rowcount:
                        diagnostic(c, 'duplicate_events')
                        continue
                if packet.get('synthetic') is True:
                    diagnostic(c, 'synthetic_events_excluded')
                    continue
                diagnostic(c, 'accepted_events')
            except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
                diagnostic(c, 'rejected_events')
                continue
            if message.startswith('MCP_METRIC '):
                try:
                    metric = json.loads(message[len('MCP_METRIC '):])
                    bucket = int(datetime.fromisoformat(metric['timestamp'].replace('Z', '+00:00')).timestamp()) // 60 * 60
                    method = str(metric.get('rpcMethod', 'invalid'))[:120]
                    tool = str(metric.get('tool') or method)[:120]
                    status = int(metric.get('status', 500))
                    duration = max(0, int(metric.get('durationMs', 0)))
                except (ValueError, TypeError, KeyError, json.JSONDecodeError):
                    continue
                country = metric_location(metric.get('country'), uppercase=True)
                region = metric_location(metric.get('region'))
                city = metric_location(metric.get('city'))
                is_error = int(status >= 400)
                is_initialization = int(method == 'initialize' and status < 400)
                c.execute('insert into mcp values(?,?,?,?,?) on conflict(bucket) do update set calls=calls+1,initializations=initializations+excluded.initializations,errors=errors+excluded.errors,latency_ms=latency_ms+excluded.latency_ms', (bucket, 1, is_initialization, is_error, duration))
                c.execute('insert into mcp_tools values(?,?,?,?) on conflict(bucket,tool) do update set calls=calls+1,errors=errors+excluded.errors', (bucket, tool, 1, is_error))
                category = operation_category(method, tool)
                is_check = method == 'tools/call' and tool in CHECK_TOOLS
                check_attempt = int(is_check and isinstance(metric.get('checkSucceeded'), bool))
                if is_check and not check_attempt: diagnostic(c, 'checks_missing_outcome')
                check_success = int(check_attempt and metric.get('checkSucceeded') is True and 200 <= status < 300)
                c.execute('insert into mcp_city_operations values(?,?,?,?,?,?,?,?,?,?) on conflict(bucket,country,region,city,category,operation) do update set calls=calls+excluded.calls,errors=errors+excluded.errors,check_attempts=check_attempts+excluded.check_attempts,check_successes=check_successes+excluded.check_successes', (bucket, country, region, city, category, tool, 1, is_error, check_attempt, check_success))
                if method == 'tools/call' and tool in CHECK_TOOLS and isinstance(metric.get('checkSucceeded'), bool):
                    success = int(metric['checkSucceeded'] and 200 <= status < 300)
                    c.execute('insert into mcp_check_outcomes values(?,?,1,?) on conflict(bucket,tool) do update set attempts=attempts+1,successes=successes+excluded.successes', (bucket, tool, success))
                    if success and tool != 'check_ats_resume_fit' and metric.get('coverLetter') is True:
                        c.execute('insert into mcp_cover_check_counts values(?,1) on conflict(bucket) do update set successes=successes+1', (bucket,))
            elif message.startswith('MCP_TRAFFIC_V2 '):
                try:
                    event = json.loads(message[len('MCP_TRAFFIC_V2 '):])
                    bucket = int(datetime.fromisoformat(event['timestamp'].replace('Z', '+00:00')).timestamp()) // 60 * 60
                    status = int(event['status'])
                    group = event['routeGroup']
                    method = event['method']
                    client = event['client']
                    if not 100 <= status <= 599 or group not in {*PAGE_ROUTES, 'mcp', 'health', 'kit', 'api', 'asset', 'other'}:
                        continue
                    if method not in ('GET', 'POST', 'OTHER') or client not in ('agent_or_api', 'browser', 'bot_or_monitor', 'unknown', 'other'):
                        continue
                except (ValueError, TypeError, KeyError, AttributeError):
                    continue
                c.execute('insert into mcp_traffic_v2 values(?,?,?,?,?,?,?,?,1) '
                          'on conflict(bucket,country,region,city,client,route_group,method,status) do update set hits=hits+1',
                          (bucket, metric_location(event.get('country'), True), metric_location(event.get('region')),
                           metric_location(event.get('city')), client, group, method, status))
                c.execute("insert or ignore into analytics_meta values('traffic_cutover',?)", (str(bucket),))
        pos = f.tell()
    c.execute('insert into mcp_log_cursor values(?,?,?,?) on conflict(path) do update set device=excluded.device,inode=excluded.inode,pos=excluded.pos',
              (str(path), file.st_dev, file.st_ino, pos))

def mcp_healthy():
    result = subprocess.run(['curl', '-fsS', '--max-time', '5', 'http://127.0.0.1:5920/health'], capture_output=True, text=True, check=False)
    return result.returncode == 0

def collect():
    c = db()
    try:
        collect_web(c); collect_containers(c); collect_mcp(c)
        c.execute("insert or replace into analytics_meta values('last_ingest_success',?)", (str(int(time.time())),))
        c.commit()
        write_public_usage_summary(c)
        c.execute("insert or replace into analytics_meta values('last_publish_success',?)", (str(int(time.time())),))
        c.commit()
    finally:
        c.close()


PAGE_ROUTES = ('landing', 'start', 'docs', 'examples', 'technical-flow', 'privacy', 'cv-template', 'handout')
PAGE_FILTER = ("route_group in (" + ','.join('?' for _ in PAGE_ROUTES)
               + ") and method = 'GET' and status >= 200 and status < 300 and client != 'bot_or_monitor'")
ORIGIN_FILTER = "route_group = 'mcp' and client != 'bot_or_monitor'"
CHECK_TOOLS = ('check_ats_resume_fit', 'check_writing_human_fit', 'suggest_writing_revision')
TOOL_NAMES = {*CHECK_TOOLS, 'health', 'audit_workspace_manifest', 'get_application_kit_bundle',
              'get_application_kit_manifest', 'get_client_skill', 'get_complete_bootstrap',
              'get_onboarding_instructions', 'get_sample_prompts', 'get_workspace_template'}
ANALYTICS_TIMEZONE = ZoneInfo('Europe/Berlin')
WEEKDAYS = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')

def private_traffic_sql(c):
    """Disjoint, per-route history and current traffic. Never project visitor hashes."""
    current = "select bucket,country,city,client,route_group,method,status,hits,'current' as source from mcp_traffic_v2"
    if not c.execute("select 1 from sqlite_master where name='mcp_visits' and type='table'").fetchone():
        return current
    legacy_columns = {row[1] for row in c.execute('pragma table_info(mcp_visits)')}
    method = 'method' if 'method' in legacy_columns else 'null'
    status = 'status' if 'status' in legacy_columns else 'null'
    return current + f'''
        union all
        select bucket,country,city,client,route_group,{method},{status},hits,'historical'
        from mcp_visits legacy
        where legacy.bucket < coalesce(
          (select cast(value as integer) from analytics_meta where key='traffic_cutover'), 9223372036854775807)
    '''


def analytics_series(c, start, end, now=None):
    """Return coarse time-series and weekday/hour aggregates without identities."""
    now = int(now if now is not None else time.time())
    start_candidates = [
        c.execute('select min(bucket) from mcp_tools').fetchone()[0],
        c.execute('select min(bucket) from (' + private_traffic_sql(c) + ') where ' + ORIGIN_FILTER).fetchone()[0],
    ]
    first_recorded = min((value for value in start_candidates if value is not None), default=None)
    start_bound = start if start is not None else (first_recorded if first_recorded is not None else now - 86400)
    end_bound = end if end is not None else now
    if start_bound >= end_bound:
        return {'timezone': 'Europe/Berlin', 'period': 'day', 'series': [], 'weekdayHours': []}

    use_months = end_bound - start_bound > 180 * 86400
    period = 'month' if use_months else 'day'

    def period_key(bucket):
        local = datetime.fromtimestamp(bucket, ANALYTICS_TIMEZONE)
        return local.strftime('%Y-%m') if use_months else local.date().isoformat()

    first_local = datetime.fromtimestamp(start_bound, ANALYTICS_TIMEZONE).date()
    last_local = datetime.fromtimestamp(end_bound - 1, ANALYTICS_TIMEZONE).date()
    keys = []
    if use_months:
        cursor = first_local.replace(day=1)
        last_month = last_local.replace(day=1)
        while cursor <= last_month:
            keys.append(cursor.strftime('%Y-%m'))
            cursor = cursor.replace(year=cursor.year + (cursor.month == 12),
                                    month=1 if cursor.month == 12 else cursor.month + 1)
    else:
        cursor = first_local
        while cursor <= last_local:
            keys.append(cursor.isoformat())
            cursor += timedelta(days=1)

    data = {key: {'period': key, 'endpointRequests': 0, 'featureToolCalls': 0,
                  'setupToolCalls': 0, 'protocolOperations': 0} for key in keys}
    bounds = [start_bound, end_bound]
    tool_rows = c.execute(
        'select bucket,tool,sum(calls) from mcp_tools where bucket >= ? and bucket < ? group by bucket,tool',
        bounds,
    ).fetchall()
    for bucket, tool, calls in tool_rows:
        row = data.get(period_key(bucket))
        if row is None:
            continue
        category = ('featureToolCalls' if tool in CHECK_TOOLS else
                    'setupToolCalls' if tool in TOOL_NAMES else 'protocolOperations')
        row[category] += calls

    heatmap = [[0 for _ in range(24)] for _ in range(7)]
    request_rows = c.execute(
        'select bucket,sum(hits) from (' + private_traffic_sql(c) + ') where ' + ORIGIN_FILTER
        + ' and bucket >= ? and bucket < ? group by bucket',
        bounds,
    ).fetchall()
    for bucket, requests in request_rows:
        row = data.get(period_key(bucket))
        if row is not None:
            row['endpointRequests'] += requests
        local = datetime.fromtimestamp(bucket, ANALYTICS_TIMEZONE)
        heatmap[local.weekday()][local.hour] += requests

    return {
        'timezone': 'Europe/Berlin',
        'period': period,
        'series': list(data.values()),
        'weekdayHours': [
            {'weekday': WEEKDAYS[weekday], 'hour': hour, 'requests': heatmap[weekday][hour]}
            for weekday in range(7) for hour in range(24)
        ],
    }


def verified_checks(c, start, end):
    where, bounds = bounded_where(start, end)
    rows = c.execute(
        'select tool,sum(attempts),sum(successes) from mcp_check_outcomes'
        + where + ' group by tool order by 3 desc,tool', bounds,
    ).fetchall()
    first, last = c.execute('select min(bucket),max(bucket) from mcp_check_outcomes').fetchone()
    return {
        'coverageStartedAt': datetime.fromtimestamp(first, timezone.utc).isoformat() if first is not None else None,
        'lastRecordedAt': datetime.fromtimestamp(last, timezone.utc).isoformat() if last is not None else None,
        'successfulChecks': sum(row[2] for row in rows),
        'attempts': sum(row[1] for row in rows),
        'coverLetterChecks': c.execute('select coalesce(sum(successes),0) from mcp_cover_check_counts' + where, bounds).fetchone()[0],
        'tools': [{'tool': tool, 'attempts': attempts, 'successes': successes} for tool, attempts, successes in rows],
    }


def public_usage_summary(c, now=None):
    """Keep verified checks separate from privacy-filtered MCP requests."""
    now = int(now if now is not None else time.time())
    start = now - 30 * 86400
    checks = verified_checks(c, start, now)
    origin_where = f'{ORIGIN_FILTER} and bucket >= ? and bucket < ?'
    params = [start, now]
    request_count = c.execute(
        'select coalesce(sum(hits),0) from mcp_traffic_v2 where ' + origin_where,
        params,
    ).fetchone()[0]
    def rounded(count):
        return ((count + 2) // 5) * 5

    threshold_text = os.environ.get('MEZZO_PUBLIC_CITY_MIN_REQUESTS', '')
    # No public city rows until the operator explicitly supplies an approved threshold.
    threshold = max(10, int(threshold_text)) if re.fullmatch(r'[0-9]{1,8}', threshold_text) else None
    coverage = c.execute('select min(bucket) from mcp_traffic_v2 where ' + ORIGIN_FILTER).fetchone()[0]
    top_cities = c.execute(
        'select city,country,sum(hits) as requests from mcp_traffic_v2 where '
        + origin_where + " and lower(city) not in ('unknown','') and country glob '[A-Z][A-Z]'"
        + ' group by city,country having sum(hits) >= ? order by requests desc,city,country limit 5',
        [*params, threshold],
    ).fetchall() if threshold is not None else []
    return {
        'generatedAt': datetime.fromtimestamp(now, timezone.utc).isoformat(),
        'windowDays': 30,
        'coverageStartedAt': checks['coverageStartedAt'],
        'successfulChecks': checks['successfulChecks'],
        'snapshotVersion': 2,
        'mcpRequests': None if coverage is None else {
            'coverageStartedAt': datetime.fromtimestamp(coverage, timezone.utc).isoformat(),
            'total': rounded(request_count),
            'topCities': [{'city': city, 'country': country, 'requests': rounded(requests)}
                          for city, country, requests in top_cities],
        },
    }


def write_public_usage_summary(c):
    """Atomically publish the minimized summary for the public MCP container."""
    PUBLIC_SUMMARY_DIR.mkdir(parents=True, exist_ok=True)
    destination = PUBLIC_SUMMARY_DIR / 'jobmcp-usage.json'
    temporary = PUBLIC_SUMMARY_DIR / '.jobmcp-usage.json.tmp'
    temporary.write_text(json.dumps(public_usage_summary(c), ensure_ascii=False) + '\n', encoding='utf-8')
    os.chmod(temporary, 0o644)
    os.replace(temporary, destination)

def bounded_where(start, end, expression='bucket'):
    clauses, values = [], []
    if start is not None:
        clauses.append(f'{expression} >= ?')
        values.append(start)
    if end is not None:
        clauses.append(f'{expression} < ?')
        values.append(end)
    return (' where ' + ' and '.join(clauses) if clauses else ''), values


def payload(start=None, end=None):
    where, bounds = bounded_where(start, end)
    range_clause = where.strip()[6:] if where else ''
    visit_where = f' where {ORIGIN_FILTER}' + (f' and {range_clause}' if range_clause else '')
    page_where = f' where {PAGE_FILTER}' + (f' and {range_clause}' if range_clause else '')
    c = db()
    c.execute('begin')
    traffic = '(' + private_traffic_sql(c) + ')'

    sites = []
    for site in LOGS:
        row = c.execute(
            'select coalesce(sum(requests),0),coalesce(sum(bytes),0),coalesce(sum(errors),0) '
            'from web where site=?' + (f' and {range_clause}' if range_clause else ''),
            [site, *bounds],
        ).fetchone()
        sites.append({'site': site, 'requests': row[0], 'bytes': row[1], 'errors': row[2]})

    invidious = []
    for name in ('invidious', 'invidious-companion'):
        row = c.execute(
            'select coalesce(sum(rx),0),coalesce(sum(tx),0) from containers where name=?'
            + (f' and {range_clause}' if range_clause else ''),
            [name, *bounds],
        ).fetchone()
        invidious.append({'name': name, 'received': row[0], 'sent': row[1]})

    metrics = c.execute(
        'select coalesce(sum(calls),0),coalesce(sum(initializations),0),'
        'coalesce(sum(errors),0),coalesce(sum(latency_ms),0) from mcp' + where,
        bounds,
    ).fetchone()
    metrics_since = c.execute('select min(bucket) from mcp' + where, bounds).fetchone()[0]
    visit_totals = c.execute(
        f'select coalesce(sum(hits),0) from mcp_traffic_v2{visit_where}',
        bounds,
    ).fetchone()
    origin_since = c.execute("select min(bucket) from mcp_traffic_v2 where route_group='mcp'").fetchone()[0]
    historical_cities = []
    if c.execute("select 1 from sqlite_master where type='table' and name='mcp_visits'").fetchone():
        # Aggregate the legacy source in place; never select hashes or import
        # historical rows into the count-only store or public snapshot.
        historical_cities = [
            {'city': city, 'country': country, 'visits': hits}
            for city, country, hits in c.execute(
                f"select city,country,sum(hits) from {traffic}{visit_where} and source='historical'"
                + ' group by city,country order by sum(hits) desc,city',
                bounds)
        ]
    page_totals = c.execute(
        'select coalesce(sum(hits),0) from ' + traffic + page_where,
        [*PAGE_ROUTES, *bounds],
    ).fetchone()
    checks = verified_checks(c, start, end)
    city_usage_coverage = c.execute('select min(bucket) from mcp_city_operations').fetchone()[0]
    comparison_cities = []
    if city_usage_coverage is not None:
        comparison_cities = [
            {'city': city, 'country': country, 'visits': hits}
            for city, country, hits in c.execute(
                f'select city,country,sum(hits) from {traffic}{visit_where} and bucket >= ? '
                'group by city,country order by sum(hits) desc,city', [*bounds, city_usage_coverage])
        ]
    city_usage_operations = [
        {'country': country, 'region': region, 'city': city, 'category': category,
         'operation': operation, 'calls': calls, 'errors': errors,
         'checkAttempts': attempts, 'checkSuccesses': successes}
        for country, region, city, category, operation, calls, errors, attempts, successes in c.execute(
            'select country,region,city,category,operation,sum(calls),sum(errors),'
            'sum(check_attempts),sum(check_successes) from mcp_city_operations'
            + where + ' group by country,region,city,category,operation '
            'order by sum(calls) desc,city,operation', bounds,
        )
    ]
    tools = [
        {'tool': tool, 'calls': calls, 'errors': errors}
        for tool, calls, errors in c.execute(
            'select tool,coalesce(sum(calls),0),coalesce(sum(errors),0) from mcp_tools'
            + where + ' group by tool order by 2 desc,1', bounds,
        )
    ]
    countries = [
        {'country': country, 'visits': hits}
        for country, hits in c.execute(
            f'select country,sum(hits) from mcp_traffic_v2{visit_where} '
            'group by country order by 2 desc,country', bounds,
        )
    ]
    cities = [
        {'city': city, 'region': region, 'country': country,
         'visits': hits}
        for city, region, country, hits in c.execute(
            f'select city,region,country,sum(hits) '
            f'from mcp_traffic_v2{visit_where} group by city,region,country order by 4 desc,city', bounds,
        )
    ]
    routes = [
        {'routeGroup': route, 'visits': hits}
        for route, hits in c.execute(
            f'select route_group,sum(hits) from {traffic}{page_where} '
            'group by route_group order by 2 desc,route_group', [*PAGE_ROUTES, *bounds],
        )
    ]
    clients = [
        {'client': client, 'visits': hits}
        for client, hits in c.execute(
            f'select client,sum(hits) from {traffic}{visit_where} '
            'group by client order by 2 desc,client', bounds,
        )
    ]
    analytics = analytics_series(c, start, end)
    coverage = {}
    for metric, source, condition in (
        ('requests', traffic, ORIGIN_FILTER), ('website', traffic, PAGE_FILTER),
        ('operations', 'mcp_tools', '1=1'), ('cityOperations', 'mcp_city_operations', '1=1'),
    ):
        first, last = c.execute(f'select min(bucket), max(bucket) from {source} where {condition}',
                                PAGE_ROUTES if metric == 'website' else ()).fetchone()
        coverage[metric] = {key: datetime.fromtimestamp(value, timezone.utc).isoformat() if value is not None else None
                            for key, value in (('first', first), ('last', last))}
    feature_calls = sum(row['calls'] for row in tools if row['tool'] in CHECK_TOOLS)
    total_requests = visit_totals[0] + sum(row['visits'] for row in historical_cities)
    aligned_start = max(start or 0, city_usage_coverage or 0)
    aligned_checks = verified_checks(c, aligned_start, end) if city_usage_coverage is not None else None
    meta = dict(c.execute('select key,value from analytics_meta'))
    diagnostics = dict(c.execute('select name,count from analytics_diagnostics'))
    ingest_age = int(time.time()) - int(meta['last_ingest_success']) if meta.get('last_ingest_success') else None
    publish_age = int(time.time()) - int(meta['last_publish_success']) if meta.get('last_publish_success') else None
    reconciliation = {
        'requests_vs_clients': total_requests == sum(row['visits'] for row in clients),
        'requests_vs_trend': total_requests == sum(row['endpointRequests'] for row in analytics['series']),
        'requests_vs_heatmap': total_requests == sum(row['requests'] for row in analytics['weekdayHours']),
        'pages_vs_routes': page_totals[0] == sum(row['visits'] for row in routes),
        'operation_totals': metrics[0] == sum(row['calls'] for row in tools),
        'outcomes_bounded': 0 <= checks['successfulChecks'] <= checks['attempts'] <= feature_calls,
        'aligned_city_outcomes': aligned_checks is None or aligned_checks['successfulChecks'] == sum(row['checkSuccesses'] for row in city_usage_operations),
    }
    reliability = {
        'collectorAgeSeconds': ingest_age, 'publisherAgeSeconds': publish_age,
        'collectorState': 'unknown' if ingest_age is None else 'critical' if ingest_age > 600 else 'warning' if ingest_age > 180 else 'current',
        'inputSource': meta.get('input_source', 'unknown'),
        'cutoverAt': meta.get('traffic_cutover'), 'diagnostics': diagnostics,
        'reconciliation': reconciliation,
        'outcomeCoveragePercent': round(100 * checks['attempts'] / feature_calls, 1) if feature_calls else None,
        'unknownOutcomeCalls': max(0, feature_calls - checks['attempts']),
        'cityComparisonStartsAt': aligned_start if city_usage_coverage is not None else None,
        'alignedCompletedChecks': aligned_checks['successfulChecks'] if aligned_checks else None,
        'revision': os.environ.get('MEZZO_RELEASE_SHA', 'unversioned'),
        'sourceHashes': {name: __import__('hashlib').sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                         for name in ('traffic_dashboard.py', 'traffic_dashboard.html')},
    }
    try:
        monitor = json.loads(DB.with_name('reliability-status.json').read_text())
        reliability['monitor'] = {key: monitor.get(key) for key in ('ok', 'failures', 'checkedAt')}
    except (OSError, ValueError):
        reliability['monitor'] = None
    c.close()
    return {
        'updatedAt': datetime.now(timezone.utc).isoformat(),
        'range': {'from': start, 'to': end}, 'sites': sites, 'invidious': invidious,
        'website': {'pageViews': page_totals[0], 'routes': routes},
        'requestOrigin': {'requests': visit_totals[0], 'countries': countries, 'cities': cities, 'clients': clients,
                          'coverageStartedAt': datetime.fromtimestamp(origin_since, timezone.utc).isoformat() if origin_since is not None else None,
                          'historicalCities': historical_cities},
        'cityUsage': {
            'coverageStartedAt': datetime.fromtimestamp(city_usage_coverage, timezone.utc).isoformat()
            if city_usage_coverage is not None else None,
            'operations': city_usage_operations,
            'comparisonCities': comparison_cities,
        },
        'analytics': analytics, 'coverage': coverage, 'reliability': reliability,
        'mcp': {
            'healthy': mcp_healthy(), 'calls': metrics[0], 'sessionsStarted': metrics[1],
            'failures': metrics[2], 'averageResponseMs': round(metrics[3] / metrics[0]) if metrics[0] else 0,
            'metricsSince': datetime.fromtimestamp(metrics_since, timezone.utc).isoformat() if metrics_since else None,
            'checks': checks,
            'tools': [row for row in tools if row['tool'] in TOOL_NAMES],
            'protocol': [row for row in tools if row['tool'] not in TOOL_NAMES],
        },
    }

HTML = Path(__file__).with_name('traffic_dashboard.html').read_text()

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlsplit(self.path)
        if parsed.path.rstrip('/').endswith('/api/summary'):
            query = parse_qs(parsed.query)
            try:
                start = int(query['from'][0]) if query.get('from') else None
                end = int(query['to'][0]) if query.get('to') else None
                if any(value is not None and (value < 0 or value > int(time.time()) + 86400) for value in (start, end)):
                    raise ValueError('Dates must be between 1970 and tomorrow.')
                if start is not None and end is not None and end - start > 20 * 366 * 86400:
                    raise ValueError('Select a range no longer than 20 years.')
                if start is not None and end is not None and start >= end:
                    raise ValueError('The start date must be before the end date.')
                body = json.dumps(payload(start, end)).encode()
                self.send_response(200)
            except ValueError as error:
                body = json.dumps({'error': str(error) or 'Dates must be Unix timestamps in seconds.'}).encode()
                self.send_response(400)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        body = HTML.encode()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self,*args): pass

if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('--serve',action='store_true'); p.add_argument('--host',default='127.0.0.1'); p.add_argument('--port',type=int,default=3030); a=p.parse_args()
    if a.serve: ThreadingHTTPServer((a.host,a.port),Handler).serve_forever()
    else: collect()

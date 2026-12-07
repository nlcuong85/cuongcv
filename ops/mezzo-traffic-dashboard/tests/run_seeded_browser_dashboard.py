"""Disposable real dashboard for browser acceptance; never opens the configured DB."""
import os
from pathlib import Path
import sys
import tempfile
import time


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    with tempfile.TemporaryDirectory(prefix='mezzo-browser-') as tmp:
        os.environ['MEZZO_TRAFFIC_DB'] = str(Path(tmp) / 'traffic.sqlite')
        os.environ['MEZZO_PUBLIC_SUMMARY_DIR'] = str(Path(tmp) / 'public')
        import traffic_dashboard as dash
        stamp = int(time.time()) // 60 * 60 - 60
        with dash.db() as db:
            db.executemany('insert into mcp_traffic_v2 values (?,?,?,?,?,?,?,?,?)', [
                (stamp, 'US', 'OH', 'Columbus', 'agent_or_api', 'mcp', 'POST', 200, 15),
                (stamp, 'DE', 'BW', 'Heilbronn', 'agent_or_api', 'mcp', 'POST', 200, 3),
                (stamp, 'DE', 'BW', 'GermanyWebsiteOnly', 'browser', 'landing', 'GET', 200, 2),
            ])
            db.executemany('insert into mcp_check_outcomes values (?,?,?,?)', [
                (stamp, 'check_ats_resume_fit', 4, 3),
                (stamp, 'check_writing_human_fit', 3, 2),
                (stamp, 'suggest_writing_revision', 1, 1),
            ])
            db.execute('insert into mcp_cover_check_counts values (?,1)', (stamp,))
            db.executemany('insert into mcp_tools values (?,?,?,0)', [
                (stamp, 'check_ats_resume_fit', 4), (stamp, 'check_writing_human_fit', 3),
                (stamp, 'suggest_writing_revision', 1), (stamp, 'tools/list', 2)])
            db.execute('insert into mcp values (?,?,0,0,20)', (stamp, 10))
            for name, calls, success in [('check_ats_resume_fit',4,3),('check_writing_human_fit',3,2),('suggest_writing_revision',1,1)]:
                db.execute('insert into mcp_city_operations values (?,?,?,?,?,?,?,?,?,?)',
                    (stamp,'DE','BW','Heilbronn','feature_check',name,calls,0,calls,success))
            db.execute("insert into analytics_meta values('last_ingest_success',?)", (str(int(time.time())),))
            db.execute("insert into analytics_meta values('last_publish_success',?)", (str(int(time.time())),))
        dash.mcp_healthy = lambda: True
        dash.ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), dash.Handler).serve_forever()

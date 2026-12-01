import unittest
from datetime import datetime, timezone, timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from favourite_feed import database, refresh_jobs
from favourite_feed.smart_refresh import schedules


class SmartRefreshTests(unittest.TestCase):
    def test_recent_shop_deferred_but_full_includes_it(self):
        with TemporaryDirectory() as tmp, patch.object(database, "DB_PATH", Path(tmp)/"test.db"):
            database.setup_database()
            now = datetime.now(timezone.utc)
            with database.connect_database() as conn:
                refresh_jobs.ensure(conn)
                for sid, age in [(1,1),(2,8)]:
                    conn.execute("INSERT INTO monitored_shops(shop_id,shop_name,shop_url,added_at,last_checked) VALUES(?,?,?,?,?)",
                                 (sid,str(sid),"https://example.com",now.isoformat(),(now-timedelta(hours=age)).isoformat()))
                self.assertEqual([s["due"] for s in schedules(conn)], [False,True])
            self.assertEqual(refresh_jobs.start("smart")["total"],1)
            refresh_jobs.pause()
            self.assertEqual(refresh_jobs.start("full")["mode"],"smart")
            with database.connect_database() as conn:
                conn.execute("UPDATE refresh_runs SET status='completed'")
            self.assertEqual(refresh_jobs.start("full")["total"],2)

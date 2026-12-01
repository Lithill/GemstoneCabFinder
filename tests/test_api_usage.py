import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from requests import Response
from favourite_feed import api_usage, database


class ApiUsageTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = patch.object(database, "DB_PATH", Path(tmp.name) / "test.db")
        p.start()
        self.addCleanup(p.stop)

    def test_shared_cooldown(self):
        response = Response()
        response.status_code = 429
        response.headers["Retry-After"] = "120"
        with patch("favourite_feed.api_usage.time.time", return_value=1000):
            api_usage.record(response, 0.5)
            self.assertEqual(api_usage.snapshot()["cooldown_until"], 1120)
            with self.assertRaisesRegex(RuntimeError, "rate limit"):
                api_usage.check_cooldown("shops/1/listings/active")
        with patch("favourite_feed.api_usage.time.time", return_value=1121):
            api_usage.check_cooldown()

    def test_reserve_only_marketplace_and_recent_observation(self):
        response = Response()
        response.status_code = 200
        response.headers["x-remaining-today"] = "100"
        with patch.dict("os.environ", {"ETSY_DISCOVERY_RESERVE": "200"}):
            with patch("favourite_feed.api_usage.time.time", return_value=1000):
                api_usage.record(response, 0.5)
                with self.assertRaisesRegex(RuntimeError, "rate limit"):
                    api_usage.check_cooldown("listings/active")
                api_usage.check_cooldown("shops/1/listings/active")
                self.assertEqual(api_usage.snapshot()["requests"], 1)
            with patch("favourite_feed.api_usage.time.time", return_value=1301):
                api_usage.check_cooldown("listings/active")

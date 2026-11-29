import unittest
from datetime import date
from favourite_feed.health_social_patterns import compare


class SocialPatternTests(unittest.TestCase):
    def test_social_previous_day_alignment(self):
        data = {
            "2026-11-20": [{"name":"Light sensitivity","answer":"Severe"}],
            "2026-11-21": [{"name":"Did you socialise yesterday?","answer":"Online"},
                           {"name":"Light sensitivity","answer":"Mild"}],
            "2026-11-22": [{"name":"Did you socialise yesterday?","answer":"No"}],
        }
        read = lambda d: data.get(d, [])
        same = compare(date(2026,11,22),30,0,"social","Light sensitivity",read)
        self.assertEqual(same["rows"][1]["mean"],3)
        self.assertEqual(same["rows"][0]["mean"],1)
        self.assertEqual(same["unknown"],28)
        later = compare(date(2026,11,22),30,1,"social","Light sensitivity",read)
        self.assertEqual(later["rows"][1]["mean"],1)
        self.assertIsNone(later["rows"][0]["mean"])

    def test_work_and_legacy(self):
        data = {"2026-11-21":[{"name":"Did you work today?","answer":"Yes"},
                              {"name":"Did you socialise yesterday?","answer":"Yes"},
                              {"name":"Light sensitivity","answer":"Moderate"}]}
        read = lambda d: data.get(d, [])
        work = compare(date(2026,11,21),30,0,"work","Light sensitivity",read)
        self.assertEqual(work["rows"][1]["mean"],2)
        self.assertEqual(work["rows"][0]["n"],0)
        social = compare(date(2026,11,21),30,1,"social","Light sensitivity",read)
        self.assertEqual(social["rows"][-1]["mean"],2)
        self.assertEqual(social["rows"][1]["n"],0)

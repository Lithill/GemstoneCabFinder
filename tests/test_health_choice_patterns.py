import unittest
from datetime import date
from favourite_feed.health_choice_patterns import compare_choices


class ChoicePatternsTests(unittest.TestCase):
    def test_explicit_controls_and_previous_day(self):
        data = {
            "2026-11-20": {"Light sensitivity": {"answer": "Severe"}},
            "2026-11-21": {"Did you socialise yesterday?": {"answer": "Online"},
                           "Light sensitivity": {"answer": "Mild"}},
            "2026-11-22": {"Did you socialise yesterday?": {"answer": "No"}},
        }
        rows = compare_choices(date(2026,11,22),30,0,"Light sensitivity",
                               lambda d: data.get(d,{}), lambda d: None)
        row = next(r for r in rows if r["factor"] == "Socialising")
        self.assertEqual((row["a"],row["b"],row["a_n"],row["b_n"]),(1,3,1,1))
        self.assertFalse(any(r["factor"] == "Light sensitivity" for r in rows))
        self.assertFalse(any(r["factor"] == "Exercise" for r in rows))

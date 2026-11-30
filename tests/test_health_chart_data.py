import unittest
from datetime import date
from favourite_feed.health_chart_data import chart_data


class ChartDataTests(unittest.TestCase):
    def test_missing_and_explicit_none(self):
        data = {"2026-11-20": {"Light sensitivity": {"answer": "None"},
                               "Weight measurement": {"answer": 10, "unit": "st"},
                               "Difficulty sleeping / insomnia": {"answer": "Mild", "hours": 0}}}
        rows = chart_data(date(2026,11,20), date(2026,11,21),
                          ["Light sensitivity", "Weight measurement", "Difficulty sleeping / insomnia"],
                          lambda d: data.get(d, {}))
        self.assertEqual(rows[0]["values"]["Light sensitivity"]["value"], "None")
        self.assertAlmostEqual(rows[0]["values"]["Weight measurement"]["value"], 63.503)
        self.assertEqual(rows[0]["values"]["Difficulty sleeping / insomnia"]["hours"], 0)
        self.assertEqual(rows[1]["values"], {})

    def test_categorical_and_event_answers(self):
        rows = chart_data(date(2026,11,20), date(2026,11,20),
                          ["Did you socialise yesterday?", "Period start or end date"],
                          lambda d: {"Did you socialise yesterday?": {"answer": "Both"},
                                     "Period start or end date": {"answer": "2026-11-18", "detail": "Start"}})
        self.assertEqual(rows[0]["values"]["Did you socialise yesterday?"]["value"], "Both")
        self.assertEqual(rows[0]["values"]["Period start or end date"]["detail"], "Start")

"""Offline-only validation tests: no health routes or database writes."""
import math
import unittest
from favourite_feed.health_answers import QUESTIONS, validate_entry


class SymptomAnswerTests(unittest.TestCase):
    # Check the expected 53 questions and thirteen answer types.
    def test_all_current_question_types_are_covered(self):
        self.assertEqual(set(QUESTIONS.values()), {"yesno", "social", "period", "date", "severity", "sleep", "uti", "libido", "weight", "mood", "connection", "minutes", "exercise"})
        self.assertEqual(len(QUESTIONS), 53)

    # Validate examples of every answer type and ensure the returned answer is a separate object.
    def test_valid_answers_are_canonical_and_do_not_mutate_input(self):
        samples = [
            ("Did you exercise today?", {"answer": "No"}),
            ("Did you exercise today?", {"answer": "Yes", "detail": "Running, Swimming"}),
            ("Rash / skin irritation", {"answer": "Mild"}),  # Historical severity remains readable.
            ("Rash / skin irritation", {"answer": "Yes"}),
            ("Rash / skin irritation", {"answer": "No"}),
            ("Joint stiffness", {"answer": "Mild"}),
            ("Did you wake up refreshed?", {"answer": "No"}),
            ("Overall mood", {"answer": "Very good"}),
            ("Stress levels", {"answer": "Moderate"}),
            ("Feeling socially connected", {"answer": "Very"}),
            ("Noise sensitivity", {"answer": "Severe"}),
            ("Need for solitude", {"answer": "None"}),
            ("Difficulty managing everyday activities", {"answer": "Mild"}),
            ("Time spent outdoors", {"answer": 0}),
            ("Time spent outdoors", {"answer": 90}),
            ("Hot flushes", {"answer": "Yes"}),
            ("Did you drink alcohol yesterday?", {"answer": "Yes"}),
            ("Did you drink alcohol yesterday?", {"answer": "No"}),
            ("Did you have a nap today?", {"answer": "Yes"}),
            ("Did you have a nap today?", {"answer": "No"}),
            ("Did you socialise yesterday?", {"answer": "Yes"}),
            ("Did you socialise yesterday?", {"answer": "No"}),
            ("Did you socialise yesterday?", {"answer": "Online"}),
            ("Did you socialise yesterday?", {"answer": "In person"}),
            ("Did you socialise yesterday?", {"answer": "Both"}),
            ("Did you work today?", {"answer": "Yes"}),
            ("Did you work today?", {"answer": "No"}),
            ("Light sensitivity", {"answer": "None"}),
            ("Light sensitivity", {"answer": "Mild"}),
            ("Light sensitivity", {"answer": "Moderate"}),
            ("Light sensitivity", {"answer": "Severe"}),
            ("UTI episode / recurrent UTIs", {"answer": "None"}),
            ("Brain fog", {"answer": "Moderate"}),
            ("Period / bleeding today", {"answer": "Period", "flow": "Heavy"}),
            ("Period / bleeding today", {"answer": "None"}),
            ("Period start or end date", {"answer": "2026-11-20", "detail": "Start"}),
            ("Difficulty sleeping / insomnia", {"answer": "Mild", "hours": 6.5}),
            ("UTI episode / recurrent UTIs", {"answer": "Suspected", "detail": "Test"}),
            ("Sex drive / low libido / fluctuations", {"answer": "Fluctuating"}),
            ("Weight measurement", {"answer": 65.4, "unit": "kg"}),
        ]
        for question, answer in samples:
            with self.subTest(question=question):
                result = validate_entry("2026-11-21", question, answer)
                self.assertEqual(result["answer"], answer)
                self.assertIsNot(result["answer"], answer)

    # Reject unknown questions, unsupported fields, invalid choices and out-of-range or nonfinite numbers.
    def test_invalid_answers_fail_closed(self):
        samples = [
            ("Did you exercise today?", {"answer": "Yes"}),
            ("Did you exercise today?", {"answer": "No", "detail": "Running"}),
            ("Did you exercise today?", {"answer": "Yes", "detail": "Invalid"}),
            ("Time spent outdoors", {"answer": -1}),
            ("Time spent outdoors", {"answer": 1441}),
            ("Time spent outdoors", {"answer": True}),
            ("Overall mood", {"answer": "Severe"}),
            ("Not a symptom", {"answer": "Mild"}),
            ("Hot flushes", {"answer": "Maybe"}),
            ("Brain fog", {"answer": ""}),
            ("Brain fog", {"answer": "Mild", "notes": "secret"}),
            ("Period / bleeding today", {"answer": "None", "flow": "Heavy"}),
            ("Period / bleeding today", {"answer": "Period", "flow": "Invalid"}),
            ("Period start or end date", {"answer": "2026-02-30", "detail": "Start"}),
            ("Period start or end date", {"answer": "2026-11-20", "detail": "Other"}),
            ("Difficulty sleeping / insomnia", {"answer": "None", "hours": 25}),
            ("Difficulty sleeping / insomnia", {"answer": "None", "hours": float("nan")}),
            ("Weight measurement", {"answer": -1, "unit": "kg"}),
            ("Weight measurement", {"answer": float("inf"), "unit": "kg"}),
            ("Weight measurement", {"answer": True, "unit": "kg"}),
            ("Weight measurement", {"answer": 50, "unit": "invalid"}),
            ("UTI episode / recurrent UTIs", {"answer": "Resolved", "detail": "x" * 501}),
        ]
        for question, answer in samples:
            with self.subTest(question=question, answer=answer):
                with self.assertRaises(ValueError):
                    validate_entry("2026-11-21", question, answer)

    # Require real calendar dates in canonical YYYY-MM-DD format.
    def test_invalid_entry_date_rejected(self):
        for day in ("not-a-date", "2026-02-30", "2026-1-2"):
            with self.subTest(day=day):
                with self.assertRaises(ValueError):
                    validate_entry(day, "Brain fog", {"answer": "Mild"})


if __name__ == "__main__":
    unittest.main()

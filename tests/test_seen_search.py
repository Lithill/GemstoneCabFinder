import unittest
from favourite_feed.feed_routes import title_matches


class SeenSearchTests(unittest.TestCase):
    def test_all_terms_in_any_order(self):
        self.assertTrue(title_matches("Kyanite cabochon with Moss", "moss KYANITE"))
        self.assertTrue(title_matches("Kyanite cabochon with Moss", "moss, kyanite"))
        self.assertTrue(title_matches("Moss and Kyanite", "moss,  KYANITE"))
        self.assertFalse(title_matches("Moss agate", "moss, kyanite"))
        self.assertFalse(title_matches("Blue kyanite", "moss, kyanite"))
        self.assertFalse(title_matches("Moss agate", "moss kyanite"))
        self.assertFalse(title_matches("Blue kyanite", "moss kyanite"))
        self.assertTrue(title_matches("Moss agate", "  moss  "))
        self.assertTrue(title_matches("Any stone", ""))

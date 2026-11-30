import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from favourite_feed import database, shop_removal


class ShopRemovalPreservationTests(unittest.TestCase):
    def test_remove_only_unseen_and_unliked(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(database, "DB_PATH", Path(directory) / "test.db"):
            database.setup_database()
            with database.connect_database() as conn:
                conn.execute("INSERT INTO monitored_shops(shop_id,shop_name,shop_url,added_at) VALUES (1,'ExampleShop','https://www.etsy.com/shop/ExampleShop','2026-01-01')")
                for lid, seen, liked in ((1,None,0),(2,'2026-01-01',0),(3,None,1)):
                    conn.execute("INSERT INTO listings(listing_id,shop_id,title,published_at,discovered_at,seen_at,liked) VALUES (?,1,'Stone',1,'2026-01-01',?,?)", (lid,seen,liked))
                    conn.execute("INSERT INTO listing_images(image_id,listing_id,image_url) VALUES (?,?,'https://example.com/photo')", (lid,lid))
            self.assertEqual(shop_removal.remove_shop(1, "ExampleShop"), 1)
            with database.connect_database() as conn:
                self.assertEqual([r[0] for r in conn.execute("SELECT listing_id FROM listings ORDER BY listing_id")], [2,3])
                self.assertEqual([r[0] for r in conn.execute("SELECT listing_id FROM listing_images ORDER BY listing_id")], [2,3])
                self.assertEqual(conn.execute("SELECT is_active FROM monitored_shops WHERE shop_id=1").fetchone()[0], 0)
                self.assertIsNotNone(conn.execute("SELECT 1 FROM removed_shops WHERE shop_id=1").fetchone())

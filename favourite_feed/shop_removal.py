"""Remove a shop locally without contacting Etsy."""
from favourite_feed.database import connect_database
from favourite_feed import discovery


def remove_shop(sid, confirmation):
    with connect_database() as conn:
        discovery.setup(conn)
        conn.execute("BEGIN IMMEDIATE")
        shop = conn.execute("SELECT shop_name FROM monitored_shops WHERE shop_id=?", (sid,)).fetchone()
        if not shop or confirmation != shop["shop_name"]:
            raise ValueError("Enter the exact shop name to confirm removal.")
        # Delete dependent records first, including optional tables from older installations.
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table in ("feed_actions", "quiz_labels", "quiz_learning"):
            if table in tables and "listing_id" in {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}:
                conn.execute(f"DELETE FROM {table} WHERE listing_id IN (SELECT listing_id FROM listings WHERE shop_id=?)", (sid,))
        conn.execute("DELETE FROM listing_images WHERE listing_id IN (SELECT listing_id FROM listings WHERE shop_id=?)", (sid,))
        count = conn.execute("DELETE FROM listings WHERE shop_id=?", (sid,)).rowcount
        for table in ("shop_name_mappings", "shop_import_jobs", "etsy_favourite_confirmations", "discovery_queue"):
            if table in tables:
                conn.execute(f"DELETE FROM {table} WHERE shop_id=?", (sid,))
        # Keep a rejected discovery record so the removed shop is not suggested again.
        conn.execute("INSERT INTO discovery_shops(shop_id,name,status) VALUES (?,?, 'reject') ON CONFLICT(shop_id) DO UPDATE SET status='reject'", (sid, shop["shop_name"]))
        conn.execute("DELETE FROM monitored_shops WHERE shop_id=?", (sid,))
        return count

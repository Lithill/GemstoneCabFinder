"""Remove a shop locally without contacting Etsy."""
from favourite_feed.database import connect_database
from favourite_feed import discovery


def setup(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS removed_shops (shop_id INTEGER PRIMARY KEY)")


def remove_shop(sid, confirmation):
    with connect_database() as conn:
        # Start the transaction before setup, which writes default discovery settings.
        conn.execute("BEGIN IMMEDIATE")
        discovery.setup(conn)
        setup(conn)
        shop = conn.execute("SELECT shop_name FROM monitored_shops WHERE shop_id=?", (sid,)).fetchone()
        if not shop or confirmation != shop["shop_name"]:
            raise ValueError("Enter the exact shop name to confirm removal.")
        # Delete dependent records first, including optional tables from older installations.
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table in ("feed_actions", "quiz_labels", "quiz_learning"):
            if table in tables and "listing_id" in {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}:
                conn.execute(f"DELETE FROM {table} WHERE listing_id IN (SELECT listing_id FROM listings WHERE shop_id=? AND seen_at IS NULL AND liked=0)", (sid,))
        conn.execute("DELETE FROM listing_images WHERE listing_id IN (SELECT listing_id FROM listings WHERE shop_id=? AND seen_at IS NULL AND liked=0)", (sid,))
        count = conn.execute("DELETE FROM listings WHERE shop_id=? AND seen_at IS NULL AND liked=0", (sid,)).rowcount
        for table in ("shop_name_mappings", "shop_import_jobs", "etsy_favourite_confirmations", "discovery_queue"):
            if table in tables:
                conn.execute(f"DELETE FROM {table} WHERE shop_id=?", (sid,))
        # Keep a rejected discovery record so the removed shop is not suggested again.
        conn.execute("INSERT INTO discovery_shops(shop_id,name,status) VALUES (?,?, 'reject') ON CONFLICT(shop_id) DO UPDATE SET status='reject'", (sid, shop["shop_name"]))
        conn.execute("UPDATE monitored_shops SET is_active=0 WHERE shop_id=?", (sid,))
        conn.execute("INSERT OR IGNORE INTO removed_shops VALUES (?)", (sid,))
        return count

"""Manual refresh of favourite shops; first check establishes a baseline."""
import argparse
import html
from requests.exceptions import HTTPError
from datetime import datetime, timezone, timedelta
from favourite_feed.database import ensure_shop_baseline, connect_database, setup_database
from favourite_feed.api_usage import tracked
from favourite_feed.etsy_api import etsy_get

# Request up to 100 listings per API page. Scan an extra day to catch delayed results.
PAGE_SIZE = 100
OVERLAP = timedelta(hours=24)
ACTIVATION_WINDOW_SECONDS = 120

# Compare Etsy timestamps to distinguish new listings from possible renewals; this is not a guarantee.
def inclusion_reason(item, baseline, cutoff, upper):
    """Conservative signal for newly activated drafts; not proof of publication."""
    original = int(item.get("original_creation_timestamp") or 0)
    created = int(item.get("creation_timestamp") or 0)
    state = int(item.get("state_timestamp") or 0)
    if not cutoff <= created <= upper:
        return "outside scan window"
    if baseline <= original <= upper:
        return "original creation after baseline"
    # An older draft may be newly published if its activation and creation timestamps are close.
    if baseline <= state <= upper and abs(state - created) <= ACTIVATION_WINDOW_SECONDS:
        return "possible draft publication: activation matches creation"
    return "older original creation; no matching activation (possible renewal)"


# Batch only new listing photos, without changing the listing selection rules.
def batch_images(ids):
    result = {}
    for start in range(0, len(ids), 100):
        chunk = ids[start:start+100]
        if len(chunk) < 2:
            continue
        try:
            data = etsy_get("listings/batch", {"listing_ids": ",".join(map(str, chunk)), "includes": "Images"})
        except HTTPError as exc:
            # Unsupported batch requests fall back to the existing image endpoint.
            # Rate limits and transient failures must still pause or fail normally.
            if exc.response is None or exc.response.status_code not in (400, 403, 404):
                raise
            break
        for item in data["results"]:
            images = item.get("images")
            if item.get("listing_id") in chunk and isinstance(images, list) and images and all(
                isinstance(i, dict) and i.get("listing_image_id") and
                (i.get("url_fullxfull") or i.get("url_570xN")) for i in images
            ):
                result[item["listing_id"]] = images
    return result


# Fetch photos and save the listing and its images together; existing listing IDs are not overwritten.
def store_listing(shop_id, item, published_at, started, *, images=None):
    listing_id = item["listing_id"]
    if images is None:
        images = etsy_get(f"listings/{listing_id}/images")["results"]
    price = item.get("price") or {}
    with connect_database() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("CREATE TABLE IF NOT EXISTS removed_shops (shop_id INTEGER PRIMARY KEY)")
        if conn.execute("SELECT 1 FROM removed_shops WHERE shop_id=?", (shop_id,)).fetchone():
            return 0
        result = conn.execute("""
            INSERT INTO listings (listing_id, shop_id, title, description,
                listing_url, price_amount, price_divisor, currency_code,
                published_at, discovered_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(listing_id) DO NOTHING
        """, (listing_id, shop_id, html.unescape(item["title"]),
              html.unescape(item.get("description") or ""), item.get("url"),
              price.get("amount"), price.get("divisor"), price.get("currency_code"),
              published_at, started.isoformat()))
        # Only save photos when a new listing was actually inserted.
        if result.rowcount:
            # Insert the photo rows together within the existing atomic listing transaction.
            photo_rows = [(image["listing_image_id"], listing_id,
                           image.get("url_fullxfull") or image.get("url_570xN"), image.get("rank"))
                          for image in images if image.get("url_fullxfull") or image.get("url_570xN")]
            conn.executemany("""INSERT OR IGNORE INTO listing_images
                (image_id, listing_id, image_url, image_rank) VALUES (?, ?, ?, ?)""", photo_rows)
            return 1
    return 0


# Refresh one monitored seller, using its previous check and original monitoring baseline.
@tracked("Refresh")
def refresh_shop(shop):
    shop_id = shop["shop_id"]
    started = datetime.now(timezone.utc)
    with connect_database() as conn:
        conn.execute("BEGIN IMMEDIATE")
        ensure_shop_baseline(conn)
    # For a seller never checked before, establish a starting date without importing old stock.
    if not shop["last_checked"]:
        with connect_database() as conn:
            conn.execute("UPDATE monitored_shops SET last_checked=?, baseline_at=? WHERE shop_id=?",
                         (started.isoformat(), started.isoformat(), shop_id))
        return "Baseline established (no backlog)"
    # Convert dates to Unix timestamps (seconds since 1970) for comparison with Etsy's data.
    cutoff = int((datetime.fromisoformat(shop["last_checked"]) - OVERLAP).timestamp())
    upper = int(started.timestamp())
    offset = 0
    candidates = {}
    # Fetch newest listings first, stopping when the search reaches older stock or the final page.
    while True:
        data = etsy_get(f"shops/{shop_id}/listings/active", {
            "limit": PAGE_SIZE, "offset": offset,
            "sort_on": "created", "sort_order": "desc",
        })
        rows = data["results"]
        if not rows:
            break
        for item in rows:
            created = int(item.get("creation_timestamp") or 0)
            if cutoff <= created <= upper:
                candidates[item["listing_id"]] = item
        offset += len(rows)
        if offset >= data["count"] or int(rows[-1]["creation_timestamp"]) < cutoff:
            break
    # Read known IDs and the baseline together, without holding a connection during Etsy requests.
    with connect_database() as conn:
        known = {row[0] for row in conn.execute(
            "SELECT listing_id FROM listings WHERE shop_id=?", (shop_id,))}
        baseline = conn.execute("SELECT baseline_at FROM monitored_shops WHERE shop_id=?",
                                (shop_id,)).fetchone()[0]
    baseline_ts = int(datetime.fromisoformat(baseline).timestamp())
    new_count = 0
    # Skip known listings and candidates that fail the timestamp rules.
    eligible = {listing_id: item for listing_id, item in candidates.items()
                if listing_id not in known and not inclusion_reason(item, baseline_ts, cutoff, upper).startswith(("outside", "older"))}
    photos = batch_images(list(eligible))
    for listing_id, item in eligible.items():
        published_at = item["state_timestamp"] if int(item.get("original_creation_timestamp") or 0) < baseline_ts else item["original_creation_timestamp"]
        if listing_id in photos:
            new_count += store_listing(shop_id, item, published_at, started, images=photos[listing_id])
        else:
            new_count += store_listing(shop_id, item, published_at, started)
    with connect_database() as conn:
        # Record actual successful checks, including individual and command-line refreshes.
        conn.execute("""CREATE TABLE IF NOT EXISTS seller_check_history (
            shop_id INTEGER, checked_at TEXT, new_listings INTEGER,
            PRIMARY KEY(shop_id,checked_at))""")
        conn.execute("INSERT OR REPLACE INTO seller_check_history VALUES(?,?,?)", (shop_id,started.isoformat(),new_count))
        # Advance the last checked date only after the scan and saves finish successfully.
        conn.execute("UPDATE monitored_shops SET last_checked=? WHERE shop_id=?",
                     (started.isoformat(), shop_id))
    return f"{new_count} new listings"


# Command-line alternative to the website refresh; optionally select specific sellers or limit their number.
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    parser.add_argument("--shop", action="append", help="Exact shop name; repeat to select multiple shops")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    setup_database()
    with connect_database() as conn:
        shops = conn.execute("SELECT * FROM monitored_shops WHERE is_active=1 ORDER BY shop_id").fetchall()
    if args.shop:
        shops = [shop for shop in shops if shop["shop_name"] in args.shop]
        missing = set(args.shop) - {shop["shop_name"] for shop in shops}
        if missing:
            parser.error("Unknown active shops: " + ", ".join(sorted(missing)))
    shops = shops[:args.limit]
    failures = []
    for i, shop in enumerate(shops, 1):
        print(f"[{i}/{len(shops)}] {shop['shop_name']}", flush=True)
        try:
            print(" ", refresh_shop(shop), flush=True)
        except Exception as exc:
            failures.append(shop["shop_name"])
            print("  Failed:", exc, flush=True)
            if "rate limit" in str(exc).lower():
                break
    print("Failed shops:", failures)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())

"""Local smart-refresh scheduling; never contacts Etsy."""
from datetime import datetime, timezone, timedelta


def schedule(conn, shop, now=None, maximum=72):
    now = now or datetime.now(timezone.utc)
    # Only completed checks that actually ran count towards activity.
    rows = conn.execute("""SELECT r.started_at, s.new_listings FROM refresh_run_shops s
        JOIN refresh_runs r ON r.run_id=s.run_id
        WHERE s.shop_id=? AND s.status='done' AND s.message NOT LIKE 'Skipped%'
        AND s.message NOT LIKE 'Baseline%'
        ORDER BY r.started_at DESC LIMIT 30""", (shop["shop_id"],)).fetchall()
    # Prefer actual per-shop timestamps once the new history is available.
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name='seller_check_history' AND type='table'").fetchone():
        actual = conn.execute("SELECT checked_at AS started_at,new_listings FROM seller_check_history WHERE shop_id=? ORDER BY checked_at DESC LIMIT 30", (shop["shop_id"],)).fetchall()
        if actual:
            rows = actual
    recent = [r for r in rows if datetime.fromisoformat(r["started_at"]) >= now-timedelta(days=30)]
    hours, reason = 6, "Learning seller activity"
    weekly = None
    if len(recent) >= 4:
        span = (now-datetime.fromisoformat(recent[-1]["started_at"])).total_seconds()/86400
        if span >= 3:
            weekly = sum(r["new_listings"] for r in recent)*7/span
            positive = sum(r["new_listings"] > 0 for r in recent)
            if not positive:
                hours, reason = (72, "No new stones in recent checks") if span >= 14 else (24, "No recent new stones")
            elif weekly >= 14 and positive >= 2:
                hours, reason = 3, "Frequent new stones"
            elif weekly >= 7:
                hours, reason = 6, "Regular new stones"
            elif weekly >= 3:
                hours, reason = 12, "Several new stones per week"
            elif weekly >= 1:
                hours, reason = 24, "Occasional new stones"
            else:
                hours, reason = 48, "Rare new stones"
    hours = min(hours, maximum)
    last = shop["last_checked"]
    due = datetime.fromisoformat(last)+timedelta(hours=hours) if last else now
    if due.tzinfo is None:
        due = due.replace(tzinfo=timezone.utc)
    return {"shop_id":shop["shop_id"], "shop_name":shop["shop_name"], "last_checked":last,
            "hours":hours, "reason":reason, "due":due <= now, "next_due":due.isoformat(),
            "weekly":round(weekly,1) if weekly is not None else None}


def schedules(conn, maximum=72):
    return [schedule(conn, shop, maximum=maximum) for shop in conn.execute(
        "SELECT * FROM monitored_shops WHERE is_active=1 ORDER BY shop_id")]

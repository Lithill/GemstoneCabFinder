"""Resumable manual refresh. A browser request processes one shop at a time."""
from datetime import datetime, timezone
from favourite_feed.database import connect_database
from favourite_feed.refresh import refresh_shop
from favourite_feed.smart_refresh import schedules

# Store dates in UTC using ISO format so progress timestamps are consistent.
def now():
    return datetime.now(timezone.utc).isoformat()

# Create one table for overall refresh runs and another for the individual shops in each run.
def ensure(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS refresh_runs (
            run_id INTEGER PRIMARY KEY, started_at TEXT NOT NULL,
            finished_at TEXT, status TEXT NOT NULL,
            total INTEGER NOT NULL, done INTEGER NOT NULL DEFAULT 0,
            new_listings INTEGER NOT NULL DEFAULT 0, baselines INTEGER NOT NULL DEFAULT 0,
            failures INTEGER NOT NULL DEFAULT 0, last_shop TEXT, error TEXT
        );
        CREATE TABLE IF NOT EXISTS refresh_run_shops (
            run_id INTEGER NOT NULL, position INTEGER NOT NULL, shop_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending', claimed_at TEXT, message TEXT,
            new_listings INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(run_id, position)
        );
    """)
    if "mode" not in {r[1] for r in conn.execute("PRAGMA table_info(refresh_runs)")}:
        conn.execute("ALTER TABLE refresh_runs ADD COLUMN mode TEXT NOT NULL DEFAULT 'full'")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_refresh_history_shop ON refresh_run_shops(shop_id,status)")

# Read saved progress for the website without contacting Etsy.
def snapshot():
    with connect_database() as conn:
        ensure(conn)
        return _snapshot(conn)


# Return the latest run and its failed-shop details using the existing database connection.
def _snapshot(conn):
    row = conn.execute("SELECT * FROM refresh_runs ORDER BY run_id DESC LIMIT 1").fetchone()
    if not row:
        return {"status":"never","total":0,"done":0}
    data = dict(row)
    data["issues"] = [dict(r) for r in conn.execute(
        "SELECT s.shop_id, m.shop_name, s.message FROM refresh_run_shops s "
        "JOIN monitored_shops m ON m.shop_id=s.shop_id "
        "WHERE s.run_id=? AND s.status='failed' ORDER BY s.position", (row["run_id"],))]
    return data

# Resume an unfinished run or create a new queue of currently active shops.
def start(mode='full', maximum=72):
    if mode not in ('full','smart') or maximum not in (12,24,48,72):
        raise ValueError('Invalid refresh settings.')
    with connect_database() as conn:
        ensure(conn)
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute("SELECT run_id FROM refresh_runs WHERE status IN ('running','paused') ORDER BY run_id DESC LIMIT 1").fetchone()
        if existing:
            # Reclaim a shop only if its request was interrupted long ago.
            conn.execute("""UPDATE refresh_run_shops SET status='pending', claimed_at=NULL
                WHERE run_id=? AND status='working' AND claimed_at < datetime('now', '-10 minutes')""", (existing["run_id"],))
            conn.execute("UPDATE refresh_runs SET status='running', error=NULL WHERE run_id=?", (existing["run_id"],))
            return snapshot_after(conn, existing["run_id"])
        # Take a snapshot of active sellers so the run has a fixed total.
        shops = conn.execute("SELECT shop_id FROM monitored_shops WHERE is_active=1 ORDER BY shop_id").fetchall()
        if mode == "smart":
            shops = [s for s in schedules(conn, maximum) if s["due"]]
        cur = conn.execute("INSERT INTO refresh_runs(started_at,status,total,mode) VALUES(?,'running',?,?)", (now(),len(shops),mode))
        run_id = cur.lastrowid
        conn.executemany("INSERT INTO refresh_run_shops(run_id,position,shop_id) VALUES(?,?,?)",
                         [(run_id,i,r["shop_id"]) for i,r in enumerate(shops)])
        if not shops:
            conn.execute("UPDATE refresh_runs SET status='completed', finished_at=? WHERE run_id=?", (now(),run_id))
        return snapshot_after(conn, run_id)

# Read the updated run within the current transaction.
def snapshot_after(conn, run_id):
    return dict(conn.execute("SELECT * FROM refresh_runs WHERE run_id=?", (run_id,)).fetchone())

# Prevent further steps from claiming shops; an already running request may still finish.
def pause():
    with connect_database() as conn:
        ensure(conn)
        conn.execute("UPDATE refresh_runs SET status='paused' WHERE status='running'")
    return snapshot()

def step():
    # A transaction claim prevents two tabs from processing the same shop.
    with connect_database() as conn:
        ensure(conn)
        conn.execute("BEGIN IMMEDIATE")
        run = conn.execute("SELECT * FROM refresh_runs WHERE status='running' ORDER BY run_id DESC LIMIT 1").fetchone()
        if not run:
            return _snapshot(conn)
        conn.execute("""UPDATE refresh_run_shops SET status='pending', claimed_at=NULL
            WHERE run_id=? AND status='working' AND claimed_at < datetime('now', '-10 minutes')""", (run["run_id"],))
        pending = conn.execute("SELECT * FROM refresh_run_shops WHERE run_id=? AND status='pending' ORDER BY position LIMIT 1", (run["run_id"],)).fetchone()
        if not pending:
            if not conn.execute("SELECT 1 FROM refresh_run_shops WHERE run_id=? AND status='working'", (run["run_id"],)).fetchone():
                conn.execute("UPDATE refresh_runs SET status='completed', finished_at=? WHERE run_id=?", (now(),run["run_id"]))
            return snapshot_after(conn,run["run_id"])
        # Mark the selected shop as claimed before releasing the database transaction.
        conn.execute("UPDATE refresh_run_shops SET status='working', claimed_at=datetime('now') WHERE run_id=? AND position=?", (run["run_id"],pending["position"]))
        shop = conn.execute("SELECT * FROM monitored_shops WHERE shop_id=?", (pending["shop_id"],)).fetchone()
        before = conn.execute("SELECT COUNT(*) FROM listings WHERE shop_id=?", (pending["shop_id"],)).fetchone()[0]
    # Perform the potentially slow Etsy work outside the database write transaction.
    error = None
    try:
        message = refresh_shop(shop) if shop['is_active'] else 'Skipped paused shop'
    except Exception as exc:
        error = str(exc)[:300]
        message = error
    with connect_database() as conn:
        conn.execute("BEGIN IMMEDIATE")
        after = conn.execute("SELECT COUNT(*) FROM listings WHERE shop_id=?", (pending["shop_id"],)).fetchone()[0]
        # Count newly saved listings even when a refresh only partially succeeds.
        count = max(0,after-before)
        # On an API rate limit, preserve partial progress, put the shop back in the queue and pause the run.
        if error and ("rate limit" in error.lower() or "429" in error):
            conn.execute("UPDATE refresh_run_shops SET status='pending',claimed_at=NULL,message=?,new_listings=new_listings+? WHERE run_id=? AND position=?",(error,count,run["run_id"],pending["position"]))
            conn.execute("UPDATE refresh_runs SET status='paused',error=?,new_listings=new_listings+? WHERE run_id=?",(error,count,run["run_id"]))
            return snapshot_after(conn,run["run_id"])
        conn.execute("UPDATE refresh_run_shops SET status=?,message=?,new_listings=new_listings+? WHERE run_id=? AND position=?",
                     ("failed" if error else "done",message,count,run["run_id"],pending["position"]))
        conn.execute("""UPDATE refresh_runs SET done=done+1, new_listings=new_listings+?,
            baselines=baselines+?, failures=failures+?,last_shop=? WHERE run_id=?""",
            (count,int(not error and shop["is_active"] and not shop["last_checked"]),int(bool(error)),
             shop["shop_name"],run["run_id"]))
        # Finish the run only when no shops are pending or working.
        remaining = conn.execute("SELECT 1 FROM refresh_run_shops WHERE run_id=? AND status IN ('pending','working') LIMIT 1", (run["run_id"],)).fetchone()
        if not remaining:
            conn.execute("UPDATE refresh_runs SET status='completed',finished_at=? WHERE run_id=?", (now(),run["run_id"]))
        return snapshot_after(conn,run["run_id"])

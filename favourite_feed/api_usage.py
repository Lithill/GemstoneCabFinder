"""Shared Etsy API observations, without storing credentials or request parameters."""
import time
import os
import sqlite3
from contextvars import ContextVar
from functools import wraps

operation = ContextVar('etsy_operation', default='')


def tracked(name):
    # Scope the operation to the current request, including nested photo calls.
    def decorate(fn):
        @wraps(fn)
        def run(*args, **kwargs):
            token = operation.set(name)
            try:
                return fn(*args, **kwargs)
            finally:
                operation.reset(token)
        return run
    return decorate
from favourite_feed.database import connect_database


def setup(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS etsy_api_usage (
        id INTEGER PRIMARY KEY CHECK(id=1), observed REAL,
        daily_limit INTEGER, daily_remaining INTEGER,
        second_limit INTEGER, second_remaining INTEGER,
        cooldown_until REAL NOT NULL DEFAULT 0,
        requests INTEGER NOT NULL DEFAULT 0,
        elapsed REAL NOT NULL DEFAULT 0)""")
    conn.execute("INSERT OR IGNORE INTO etsy_api_usage(id) VALUES(1)")


def snapshot():
    with connect_database() as conn:
        # Most reads need no schema writes or write lock.
        try:
            row = conn.execute("SELECT * FROM etsy_api_usage WHERE id=1").fetchone()
        except sqlite3.OperationalError as exc:
            if "no such table" not in str(exc):
                raise
            row = None
        if row is None:
            setup(conn)
            row = conn.execute("SELECT * FROM etsy_api_usage WHERE id=1").fetchone()
        return dict(row)


def check_cooldown(endpoint=""):
    state = snapshot()
    if state["cooldown_until"] > time.time():
        raise RuntimeError("Etsy API rate limit reached; stopping.")


    # Reserve requests for monitored shops; stale observations must not block forever.
    # Discovery marketplace searches and seller lookups are optional work.
    reserve = max(0, int(os.getenv("ETSY_DISCOVERY_RESERVE", "200")))
    if (endpoint.lstrip("/") == "listings/active" or operation.get() in ("Bulk import", "Discovery")) and state["daily_remaining"] is not None and state["observed"] and time.time() - state["observed"] < 300 and state["daily_remaining"] <= reserve:
        raise RuntimeError("Etsy API rate limit reached; stopping.")


def record(response, elapsed, endpoint=''):
    headers = response.headers if response is not None else {}
    def number(name):
        try:
            return max(0, int(headers[name]))
        except (KeyError, ValueError, TypeError):
            return None
    now = time.time()
    cooldown = 0
    if response is not None and response.status_code == 429:
        # Do not sleep through a potentially long quota reset in a web request.
        cooldown = now + max(1, number("Retry-After") or 60)
    # Group endpoints without retaining seller IDs, search terms or credentials.
    parts = endpoint.strip("/").split("/")
    category = ("Marketplace discovery" if endpoint == "listings/active" else
                "Batch photos" if endpoint == "listings/batch" else
                "Individual photos" if parts[-1] == "images" else
                "Shop listings (refresh/import)" if parts[-1] == "active" else
                "Shop lookup" if parts[0] == "shops" else "Other")
    if operation.get():
        category = operation.get() + " / " + category
    with connect_database() as conn:
        setup(conn)
        conn.execute("""CREATE TABLE IF NOT EXISTS etsy_daily_performance (
            day TEXT, category TEXT, attempts INTEGER, seconds REAL, errors INTEGER,
            PRIMARY KEY(day,category))""")
        conn.execute("""INSERT INTO etsy_daily_performance VALUES(date('now'),?,?,?,?)
            ON CONFLICT(day,category) DO UPDATE SET attempts=attempts+1,
            seconds=seconds+excluded.seconds,errors=errors+excluded.errors""",
            (category,1,elapsed,int(response is None or response.status_code>=400)))
        conn.execute("""UPDATE etsy_api_usage SET
            observed=CASE WHEN ? THEN ? ELSE observed END,
            daily_limit=COALESCE(?,daily_limit),
            daily_remaining=COALESCE(?,daily_remaining),
            second_limit=COALESCE(?,second_limit),
            second_remaining=COALESCE(?,second_remaining),
            cooldown_until=MAX(cooldown_until,?),
            requests=requests+1,elapsed=elapsed+? WHERE id=1""",
            (int(number("x-remaining-today") is not None), now, number("x-limit-per-day"),
             number("x-remaining-today"), number("x-limit-per-second"),
             number("x-remaining-this-second"), cooldown, elapsed))

def performance():
    with connect_database() as conn:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='etsy_daily_performance'").fetchone():
            return []
        return [dict(r) for r in conn.execute("""SELECT category,SUM(attempts) AS attempts,
            SUM(seconds) AS seconds,SUM(errors) AS errors FROM etsy_daily_performance
            WHERE day>=date('now','-6 days') GROUP BY category ORDER BY category""")]

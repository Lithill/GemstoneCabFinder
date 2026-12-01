"""Seller management routes, registered with the shared refresh lock."""
import json
from werkzeug.exceptions import HTTPException
from flask import request, abort, jsonify, render_template, redirect, url_for
from favourite_feed.database import connect_database


# Register both seller pages using the lock shared with the refresh section.
def register_seller_routes(app, refresh_lock):
    @app.route("/discover", methods=["GET","POST"])
    # Display pending discoveries or process a submitted search or review action.
    def discover():
        from favourite_feed import discovery
        from urllib.parse import urlsplit
        message = "Search started." if request.method == "GET" and request.args.get("started") == "1" else ""
        if request.method == "POST":
            # Check that the submitted request came from the same website origin.
            source = urlsplit(request.headers.get("Origin") or request.headers.get("Referer") or "")
            expected = urlsplit(request.host_url)
            if (source.scheme,source.netloc)!=(expected.scheme,expected.netloc):
                abort(403)
            # Return a conflict immediately rather than waiting for another locked operation to finish.
            if not refresh_lock.acquire(blocking=False):
                return jsonify(error="Another operation is running."),409
            try:
                operation=request.form.get("operation")
                if operation=="settings":
                    terms=discovery.terms_from_text(request.form.get("terms",""))
                    with connect_database() as conn:
                        discovery.setup(conn)
                        conn.execute("UPDATE discovery_settings SET terms=? WHERE id=1",(json.dumps(terms),))
                    message="Search terms saved."
                elif operation=="start":
                    discovery.start()
                    return redirect(url_for("discover", started=1), code=303)
                # The browser requests one search step at a time and receives a JSON progress message.
                elif operation=="step":
                    message=discovery.step()
                    return jsonify(message=message, progress=discovery.progress())
                elif operation=="retry_failed":
                    discovery.retry_failed()
                    return redirect(url_for("discover"), code=303)
                elif operation == "favourite_import_all":
                    from favourite_feed import shop_import_jobs
                    sid = int(request.form.get("shop_id",""))
                    discovery.review(sid,"favourite")
                    shop_import_jobs.start(sid)
                    return redirect(url_for("shop_import", sid=sid))
                elif operation in ("favourite","reject"):
                    discovery.review(int(request.form.get("shop_id","")),operation)
                    message="Shop added to favourites." if operation=="favourite" else "Shop rejected."
                else:
                    abort(400)
            except ValueError as exc:
                if request.form.get("operation")=="step":
                    return jsonify(error=str(exc)),400
                message=str(exc)
            except HTTPException:
                raise
            except RuntimeError as exc:
                if request.form.get("operation") == "step" and str(exc) == "Etsy API rate limit reached; stopping.":
                    return jsonify(error="Etsy API rate limit reached. Wait for Etsy to reset the limit before continuing; saved progress is retained."), 429
                app.logger.exception("Discovery operation failed")
                message = "Operation failed. Search progress retained; try again later."
                if request.form.get("operation") == "step":
                    return jsonify(error=message), 503
            except Exception:
                app.logger.exception("Discovery operation failed")
                message="Operation failed. Search progress retained; try again later."
                if request.form.get("operation")=="favourite_import_all":
                    message="Import could not finish. If the shop was added, retry Import all from Favourite shops; saved listings are retained."
                if request.form.get("operation")=="step":
                    return jsonify(error=message),503
            # Release the lock even if the operation fails or returns early.
            finally:
                refresh_lock.release()
        with connect_database() as conn:
            discovery.setup(conn)
            terms=json.loads(conn.execute("SELECT terms FROM discovery_settings WHERE id=1").fetchone()[0])
            run=conn.execute("SELECT * FROM discovery_run WHERE id=1").fetchone()
            # Show only pending sellers not already monitored, with likely pictured-stone sellers first.
            pending=conn.execute("""SELECT * FROM discovery_shops d WHERE status='pending'
                AND NOT EXISTS (SELECT 1 FROM monitored_shops m WHERE m.shop_id=d.shop_id)
                ORDER BY CASE evidence WHEN 'Likely WYSIWYG' THEN 0 WHEN 'Likely random selection' THEN 2 ELSE 1 END, name""").fetchall()
            queued=conn.execute("SELECT COUNT(*) FROM discovery_queue").fetchone()[0]
        return render_template("discover.html",terms=terms,run=run,pending=pending,queued=queued,message=message,progress=discovery.progress())


    @app.route("/favourite-shops", methods=["GET", "POST"])
    # Display monitored sellers and handle adding, pausing, resuming or importing recent listings.
    def favourite_shops():
        from favourite_feed.shop_management import add_shop, import_recent
        from urllib.parse import urlsplit
        message = ""
        if request.method == "POST":
            # Check the request origin before allowing a change to saved sellers.
            origin = request.headers.get("Origin")
            referer = request.headers.get("Referer")
            expected = urlsplit(request.host_url)
            source = urlsplit(origin or referer or "")
            if (source.scheme, source.netloc) != (expected.scheme, expected.netloc):
                abort(403)
            if not refresh_lock.acquire(blocking=False):
                return "A refresh is in progress. Try again shortly.", 409
            try:
                operation = request.form.get("operation")
                if operation == "add":
                    sid, created = add_shop(request.form.get("shop",""))
                    message = "Shop added. Future listings will be monitored." if created else "Shop already exists; its monitoring status is unchanged."
                elif operation == "remove":
                    from favourite_feed.shop_removal import remove_shop
                    count = remove_shop(int(request.form.get("shop_id","")), request.form.get("confirmation",""))
                    message = f"Shop removed; {count} unseen stones deleted. Seen and favourite stones retained."
                elif operation in ("pause","resume","import","import_all","etsy_confirm","etsy_unconfirm"):
                    sid = int(request.form.get("shop_id",""))
                    if operation in ("etsy_confirm","etsy_unconfirm"):
                        from favourite_feed.etsy_favourite_status import set_confirmed
                        set_confirmed(sid, operation=="etsy_confirm")
                        return redirect(url_for("favourite_shops")+"#shop-"+str(sid))
                    elif operation == "import_all":
                        from favourite_feed import shop_import_jobs
                        shop_import_jobs.start(sid)
                        return redirect(url_for("shop_import", sid=sid))
                    elif operation == "import":
                        count = import_recent(sid,int(request.form.get("limit","0")))
                        message = f"Imported {count} additional listings."
                    # Pause or resume monitoring by changing the active flag, not deleting the shop or its listings.
                    else:
                        with connect_database() as conn:
                            conn.execute("UPDATE monitored_shops SET is_active=? WHERE shop_id=?", (int(operation=="resume"),sid))
                        message = "Monitoring resumed." if operation=="resume" else "Monitoring paused. Existing listings retained."
                else:
                    abort(400)
            except ValueError as exc:
                message = str(exc)
            except HTTPException:
                raise
            except Exception:
                app.logger.exception("Favourite shop operation failed")
                message = "Shop operation could not finish. Check the list below; partial imports can be retried."
            finally:
                refresh_lock.release()
        with connect_database() as conn:
            # Count saved listings for each seller and show active sellers before paused ones.
            from favourite_feed.etsy_favourite_status import setup
            setup(conn)
            from favourite_feed.shop_removal import setup as setup_removed
            setup_removed(conn)
            shops = conn.execute("""SELECT s.*, EXISTS(SELECT 1 FROM etsy_favourite_confirmations e WHERE e.shop_id=s.shop_id) AS etsy_confirmed, (SELECT COUNT(*) FROM listings l WHERE l.shop_id=s.shop_id) AS listing_count
                FROM monitored_shops s WHERE NOT EXISTS (SELECT 1 FROM removed_shops r WHERE r.shop_id=s.shop_id) ORDER BY etsy_confirmed, is_active DESC, shop_name COLLATE NOCASE""").fetchall()
        return render_template("favourite_shops.html", shops=shops, message=message)


    @app.route("/shop-import/<int:sid>", methods=["GET","POST"])
    def shop_import(sid):
        from favourite_feed import shop_import_jobs
        from urllib.parse import urlsplit
        if request.method == "POST":
            source = urlsplit(request.headers.get("Origin") or request.headers.get("Referer") or "")
            expected = urlsplit(request.host_url)
            if (source.scheme,source.netloc)!=(expected.scheme,expected.netloc):
                abort(403)
            if not refresh_lock.acquire(blocking=False):
                return jsonify(error="Another operation is running. Resume shortly."),409
            try:
                return jsonify(shop_import_jobs.step(sid))
            except ValueError as exc:
                return jsonify(error=str(exc)),400
            except Exception:
                app.logger.exception("Shop import step failed")
                return jsonify(error="Import paused after an error. Saved progress retained; resume later."),503
            finally:
                refresh_lock.release()
        try:
            progress = shop_import_jobs.status(sid)
        except ValueError:
            abort(404)
        with connect_database() as conn:
            shop = conn.execute("SELECT shop_name FROM monitored_shops WHERE shop_id=?", (sid,)).fetchone()
        if not shop:
            abort(404)
        return render_template("shop_import.html", shop=shop, progress=progress)


    # A read-only overview makes saved imports discoverable after leaving their progress pages.
    @app.get("/shop-imports")
    def shop_imports():
        from favourite_feed.shop_import_jobs import list_jobs
        return render_template("shop_imports.html", jobs=list_jobs())

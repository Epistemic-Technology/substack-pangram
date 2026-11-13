"""Stage 3: publication context. Author public profiles (followers, bestseller tier, leaderboard category)
for the sampled publications, and the category leaderboards as a category lookup for the ranked tier."""
from __future__ import annotations

import json
import logging

from . import db, substack
from .context import Ctx

log = logging.getLogger(__name__)


def reparse_profiles(ctx: Ctx) -> None:
    """Re-map every stored profile response with the current profile_fields, without any request. Used
    when a new field is added to the mapper."""
    import json

    rows = ctx.conn.execute("SELECT substack_id, profile_raw_ref, profile_status FROM publications WHERE profile_raw_ref IS NOT NULL").fetchall()
    log.info("reparsing %d stored profiles", len(rows))
    for row in rows:
        try:
            prof = json.loads(ctx.raw.get(row[1]))
        except Exception:
            ctx.bump("reparse_unreadable")
            continue
        fields = substack.profile_fields(prof if isinstance(prof, dict) else {}, row[2], row[1])
        fields.pop("profile_fetched_at", None)
        sets = ", ".join(f"{k}=?" for k in fields)
        ctx.conn.execute(f"UPDATE publications SET {sets} WHERE substack_id=?", [*fields.values(), int(row[0])])
        ctx.bump("reparsed")
    ctx.commit()


def profiles(ctx: Ctx, limit: int | None = None, refresh: bool = False, reparse: bool = False) -> None:
    if reparse:
        reparse_profiles(ctx)
        return
    # Only publications reached through an in-population post: those reached only via a pre-cutoff post
    # entered through their pre-cutoff output, which is the wrong sample for the before-and-after analysis.
    sql = """SELECT substack_id, author_handle FROM publications WHERE author_handle IS NOT NULL AND author_handle != ''
             AND substack_id IN (SELECT DISTINCT publication_id FROM posts WHERE post_date >= ?)""" + ("" if refresh else " AND profile_fetched_at IS NULL") + " ORDER BY substack_id"
    rows = ctx.conn.execute(sql + (f" LIMIT {int(limit)}" if limit else ""), (ctx.cutoff,)).fetchall()
    log.info("profiles for %d publications", len(rows))
    for row in rows:
        sid, handle = int(row[0]), row[1]
        r = substack.public_profile(ctx.client, handle)
        ctx.bump("profile_requests")
        if r.status == 429 or r.status == 0:
            ctx.bump("profile_deferred")
            continue
        prof = None
        if r.ok:
            try:
                prof = r.json()
            except ValueError:
                prof = None
        raw_ref = ctx.store_raw(r) if r.ok and r.content else None
        fields = substack.profile_fields(prof if isinstance(prof, dict) else {}, r.status, raw_ref)
        sets = ", ".join(f"{k}=?" for k in fields)
        ctx.conn.execute(f"UPDATE publications SET {sets} WHERE substack_id=?", [*fields.values(), sid])
        ctx.bump("profile_ok" if prof else f"profile_http_{r.status}")
        ctx.commit()


def categories(ctx: Ctx, max_pages: int | None = None) -> None:
    max_pages = int(max_pages if max_pages is not None else ctx.settings.get("categories", "max_pages", default=30))
    r = substack.categories(ctx.client)
    ctx.bump("category_requests")
    if not r.ok:
        raise RuntimeError(f"categories endpoint -> HTTP {r.status}")
    cats = [c for c in r.json() if isinstance(c, dict) and c.get("id") is not None]
    for c in cats:
        ctx.conn.execute("INSERT OR REPLACE INTO categories(id, name, slug, fetched_at) VALUES (?,?,?,?)", (str(c["id"]), c.get("name"), c.get("slug"), db.now()))
    ctx.commit()
    log.info("%d categories", len(cats))
    for c in cats:
        cid = str(c["id"])
        done = ctx.conn.execute("SELECT MAX(page) FROM category_rankings WHERE category_id=? AND run_id=?", (cid, ctx.run_id)).fetchone()[0]
        start = (done + 1) if done is not None else 0
        seen: set[int] = set()
        for page in range(start, max_pages):
            r = substack.category_page(ctx.client, cid, page)
            ctx.bump("category_requests")
            if not r.ok:
                break   # 400 past the last page
            d = r.json()
            pubs = [p for p in (d.get("publications") or []) if isinstance(p, dict) and p.get("id") is not None]
            ids = {p["id"] for p in pubs}
            if not pubs or ids <= seen:
                break
            seen |= ids
            for i, p in enumerate(pubs):
                trimmed = {k: p.get(k) for k in ("name", "subdomain", "custom_domain", "freeSubscriberCountOrderOfMagnitude", "tier", "author_name", "language", "type")}
                ctx.conn.execute(
                    "INSERT OR REPLACE INTO category_rankings(category_id, publication_id, rank, page, fetched_at, run_id, pub_json) VALUES (?,?,?,?,?,?,?)",
                    (cid, int(p["id"]), page * 25 + i + 1, page, db.now(), ctx.run_id, json.dumps(trimmed)),
                )
            ctx.commit()
            if not d.get("more"):
                break
        ctx.bump("category_pages_" + cid, 0)
        log.info("category %s (%s): %d publications", c.get("name"), cid, len(seen))


def bodies(ctx: Ctx, limit: int | None = None, refresh: bool = False) -> None:
    """Stage 5: the full record of every public post that was scanned (detections.type = 'success') or whose
    writer disabled detection ('disabled', added 2026-11-13 so that group can be compared on the same features),
    body_html included, with fresh engagement counts. One request per post on the publication's own host, with
    the cookie."""
    sql = """SELECT p.substack_post_id, u.host, p.slug FROM posts p JOIN publications u ON u.substack_id=p.publication_id
             JOIN detections d ON d.substack_post_id=p.substack_post_id AND d.type IN ('success', 'disabled')
             WHERE u.host IS NOT NULL AND p.slug IS NOT NULL AND p.audience = 'everyone'""" + ("" if refresh else " AND p.substack_post_id NOT IN (SELECT substack_post_id FROM post_bodies WHERE error IS NULL)") + " ORDER BY p.substack_post_id"
    rows = ctx.conn.execute(sql + (f" LIMIT {int(limit)}" if limit else "")).fetchall()
    log.info("bodies for %d scanned or detection-disabled posts", len(rows))
    for row in rows:
        pid, host, slug = int(row[0]), row[1], row[2]
        r = substack.post_by_slug(ctx.client, host, slug, ctx.cookie)
        ctx.bump("body_requests")
        if r.status == 429 or r.status == 0:
            ctx.bump(f"body_http_{r.status}")
            ctx.commit()
            continue   # left for the next run
        d = None
        error = None
        if r.ok:
            try:
                d = r.json()
            except ValueError:
                error = "bad_json"
            if d is not None and not isinstance(d, dict):
                d, error = None, "bad_shape"
        else:
            error = f"http_{r.status}"
        raw_ref = ctx.store_raw(r) if r.ok and d is not None else None
        fields = substack.body_fields(pid, r.status, d, ctx.run_id, raw_ref, db.now(), error)
        cols = list(fields)
        ctx.conn.execute(f"INSERT OR REPLACE INTO post_bodies({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [fields[c] for c in cols])
        ctx.bump("body_error" if error else ("body_truncated" if fields["truncated"] else "body_ok"))
        ctx.commit()


def archive(ctx: Ctx, limit: int | None = None, refresh: bool = False, update: bool = False) -> None:
    """Page each sampled publication's archive back to cutoff - window_days, storing every post's metadata
    (and, with the cookie, its stored AI flags). Pinned posts can appear out of order, so the stop rule is
    'every post on the page is older than the window start', not 'the last one is'. Pages follow the server's
    nextCursor (see substack.archive_page); a page repeating ids already seen also ends the crawl, which is
    what caught the 2026-11-05 switch away from offset paging (every crawl then stopped at two pages)."""
    from datetime import datetime, timedelta
    cfg = ctx.settings["archive"]
    window = timedelta(days=int(cfg.get("window_days", 105)))
    page_size = int(cfg.get("page_size", 20))
    max_pages = int(cfg.get("max_pages", 200))
    cookie = ctx.cookie if cfg.get("use_cookie", True) else None
    cutoff = datetime.fromisoformat(ctx.cutoff.replace("Z", "+00:00"))
    st = cutoff - window
    start = st.strftime("%Y-%m-%dT%H:%M:%S.") + f"{st.microsecond // 1000:03d}Z"
    sql = """SELECT substack_id, host FROM publications WHERE host IS NOT NULL
             AND substack_id IN (SELECT DISTINCT publication_id FROM posts WHERE post_date >= ?)"""
    if update:
        # Bring crawled archives up to date: newest pages again until one holds only posts already stored, which
        # also refreshes the counts and AI flags of the recent posts on those pages.
        sql += " AND archive_fetched_at IS NOT NULL AND (archive_updated_at IS NULL OR archive_updated_at < archive_fetched_at)"
    elif not refresh:
        sql += " AND archive_fetched_at IS NULL"
    sql += " ORDER BY substack_id"
    rows = ctx.conn.execute(sql + (f" LIMIT {int(limit)}" if limit else ""), (ctx.cutoff,)).fetchall()
    log.info("archives for %d publications back to %s%s", len(rows), start, " (update: newest pages only)" if update else "")
    for row in rows:
        sid, host = int(row[0]), row[1]
        pages = stored = 0
        reached = 0
        error = None
        cursor: str | None = None
        seen: set[int] = set()
        known: set[int] = {int(r[0]) for r in ctx.conn.execute("SELECT post_id FROM archive_posts WHERE publication_id=?", (sid,))} if update else set()
        new = 0
        while pages < max_pages:
            r = substack.archive_page(ctx.client, host, cursor, page_size, cookie)
            ctx.bump("archive_requests")
            if r.status == 429 or r.status == 0:
                error = f"http_{r.status}"
                break
            if not r.ok:
                error = f"http_{r.status}"
                break
            try:
                parsed = substack.archive_posts(r.json())
            except ValueError:
                error = "bad_json"
                break
            if parsed is None:
                error = "bad_shape"
                break
            posts, cursor = parsed
            pages += 1
            if not posts:
                reached = 1   # ran off the end of the archive
                break
            ids = {p.get("id") for p in posts if isinstance(p, dict)}
            if ids <= seen:
                reached = 1
                break
            seen |= ids
            raw_ref = ctx.store_raw(r)
            for p in posts:
                if not isinstance(p, dict) or p.get("id") is None or (p.get("post_date") or "") < start:
                    continue
                fields = substack.archive_post_fields(p, sid, db.now(), raw_ref)
                cols = list(fields)
                ctx.conn.execute(f"INSERT OR REPLACE INTO archive_posts({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [fields[c] for c in cols])
                stored += 1
                if update and int(p["id"]) not in known:
                    new += 1
            ctx.commit()
            if update and ids <= known:
                reached = 1   # this page held nothing new; everything older is already stored
                break
            if all((p.get("post_date") or "") < start for p in posts if isinstance(p, dict)):
                reached = 1
                break
            if not cursor:
                reached = 1   # the server reports no further page
                break
        if error and error.startswith("http_429"):
            ctx.bump("archive_deferred")
            ctx.commit()
            continue   # left unfetched for the next run
        if update:
            if error:
                ctx.bump("archive_update_errors")
                ctx.commit()
                continue
            ctx.conn.execute("UPDATE publications SET archive_updated_at=?, archive_posts=COALESCE(archive_posts, 0)+? WHERE substack_id=?", (db.now(), new, sid))
            ctx.bump("archive_updated")
            ctx.bump("archive_new_posts", new)
            ctx.bump("archive_refreshed_posts", stored - new)
            ctx.commit()
            continue
        ctx.conn.execute("UPDATE publications SET archive_fetched_at=?, archive_pages=?, archive_posts=?, archive_reached_start=?, archive_error=? WHERE substack_id=?",
                         (db.now(), pages, stored, reached, error, sid))
        ctx.bump("archive_publications")
        ctx.bump("archive_posts", stored)
        ctx.commit()

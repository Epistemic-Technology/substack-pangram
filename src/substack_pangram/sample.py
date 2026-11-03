"""Stage 1: the sampling frame (frontier, draw) and the screen (by-id for every drawn id)."""
from __future__ import annotations

import json
import logging
import random

from . import db, substack
from .context import Ctx

log = logging.getLogger(__name__)


def frontier(ctx: Ctx) -> tuple[int, dict[str, int]]:
    """The highest post id visible in recency-ranked site search for a few common words. Posts are
    assigned ids at draft creation, so this slightly trails the true newest id; ids above it that are
    published later are outside the wave, by construction."""
    cfg = ctx.settings["frame"]
    seen: dict[str, int] = {}
    for q in cfg["frontier_queries"]:
        best = 0
        for page in range(int(cfg.get("frontier_pages", 1))):
            r = substack.search_posts(ctx.client, q, page)
            ctx.bump("frontier_requests")
            if not r.ok:
                break
            for p in r.json().get("results") or []:
                if isinstance(p.get("id"), int):
                    best = max(best, p["id"])
        seen[q] = best
    ctx.commit()
    return max(seen.values(), default=0), seen


def draw(ctx: Ctx, n: int, id_min: int | None = None, id_max: int | None = None, seed: int | None = None, note: str | None = None) -> int:
    """Create a wave of n distinct random ids in [id_min, id_max] (ids already in the frame are skipped,
    so later waves extend the sample without overlap). Returns the wave id."""
    cfg = ctx.settings["frame"]
    lo = int(id_min if id_min is not None else cfg["id_min"])
    fr: dict[str, int] = {}
    if id_max is None:
        id_max, fr = frontier(ctx)
        if not id_max:
            raise RuntimeError("could not determine the id frontier")
    hi = int(id_max)
    if hi <= lo:
        raise ValueError(f"id_max {hi} must exceed id_min {lo}")
    seed = int(seed if seed is not None else random.SystemRandom().randrange(2**31))
    rng = random.Random(seed)
    existing = {int(r[0]) for r in ctx.conn.execute("SELECT post_id FROM frame")}
    ids: list[int] = []
    tries = 0
    while len(ids) < n and tries < n * 20:
        tries += 1
        pid = rng.randint(lo, hi)
        if pid in existing:
            continue
        existing.add(pid)
        ids.append(pid)
    cur = ctx.conn.execute(
        "INSERT INTO waves(created_at, run_id, id_min, id_max, seed, n, frontier_json, note) VALUES (?,?,?,?,?,?,?,?)",
        (db.now(), ctx.run_id, lo, hi, seed, len(ids), json.dumps(fr), note),
    )
    wave_id = int(cur.lastrowid)
    ctx.conn.executemany("INSERT INTO frame(post_id, wave_id, draw_order, status) VALUES (?,?,?,'pending')", [(pid, wave_id, i) for i, pid in enumerate(ids)])
    ctx.commit()
    ctx.bump("drawn", len(ids))
    log.info("wave %d: %d ids in [%d, %d], seed %d", wave_id, len(ids), lo, hi, seed)
    return wave_id


def screen(ctx: Ctx, limit: int | None = None, wave_id: int | None = None) -> None:
    """by-id for every pending frame id. 200 -> published (post + publication stored), 404 -> missing,
    451 -> blocked, other 4xx/5xx -> error; a 429 that outlived the client's retries stays pending."""
    cookie = ctx.cookie if ctx.settings.get("screen", "use_cookie", default=True) else None
    if cookie:
        ctx.require_live_cookie()
    else:
        log.warning("screening anonymously by configuration: no stored AI flags on posts")
    sql = "SELECT post_id FROM frame WHERE status='pending'" + (" AND wave_id=?" if wave_id else "") + " ORDER BY wave_id, draw_order"
    rows = ctx.conn.execute(sql + (f" LIMIT {int(limit)}" if limit else ""), (wave_id,) if wave_id else ()).fetchall()
    log.info("screening %d ids", len(rows))
    for row in rows:
        pid = int(row[0])
        r = substack.post_by_id(ctx.client, pid, cookie)
        ctx.bump("screen_requests")
        if r.status == 429 or r.status == 0:
            ctx.bump("screen_deferred")
            ctx.commit()
            continue
        raw_ref = ctx.store_raw(r) if r.content else None
        status = "error"
        if r.ok:
            try:
                d = r.json()
            except ValueError:
                d = None
            post = (d or {}).get("post") if isinstance(d, dict) else None
            pub = (d or {}).get("publication") if isinstance(d, dict) else None
            if isinstance(post, dict) and post.get("id") == pid:
                if isinstance(pub, dict) and pub.get("id") is not None:
                    db.upsert_publication(ctx.conn, substack.pub_fields(pub, ctx.run_id, raw_ref))
                fields = substack.post_fields(post, db.now(), raw_ref)
                if fields["publication_id"] is None and isinstance(pub, dict):
                    fields["publication_id"] = pub.get("id")
                db.upsert_post(ctx.conn, fields)
                status = "published"
        elif r.status == 404:
            status = "missing"
        elif r.status == 451:
            status = "blocked"
        ctx.conn.execute("UPDATE frame SET status=?, http_status=?, screened_at=?, run_id=?, raw_ref=? WHERE post_id=?",
                         (status, r.status, db.now(), ctx.run_id, raw_ref, pid))
        ctx.bump(f"screen_{status}")
        ctx.commit()

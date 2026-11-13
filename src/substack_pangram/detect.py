"""Stage 2: the stored Pangram result for every eligible post, paced well under the endpoint's limit."""
from __future__ import annotations

import logging
import time

from . import db, substack
from .context import Ctx

log = logging.getLogger(__name__)


def pick_extra(ctx: Ctx, per_publication: int | None = None, min_recent: int | None = None, seed: int | None = None) -> None:
    """Choose the extra posts to scan: for every sampled publication with at least `min_recent` post-cutoff
    free newsletter posts in its archive beyond those already scanned, `per_publication` of them at random (seeded),
    skipping posts whose author disabled detection (paywalled posts are refused by the endpoint, as in the survey). Idempotent: publications with picks are left alone."""
    import random

    cfg = ctx.settings.get("extra", default={}) or {}
    k = int(per_publication or cfg.get("per_publication", 3))
    min_recent = int(min_recent or cfg.get("min_recent_posts", 3))
    seed = int(seed if seed is not None else cfg.get("seed", 20261112))
    rng = random.Random(seed)
    pubs = [int(r[0]) for r in ctx.conn.execute("""
        SELECT DISTINCT p.publication_id FROM posts p JOIN publications u ON u.substack_id=p.publication_id
        WHERE p.post_date >= ? AND u.host IS NOT NULL AND u.archive_fetched_at IS NOT NULL
          AND p.publication_id NOT IN (SELECT publication_id FROM extra_scans) ORDER BY p.publication_id""", (ctx.cutoff,))]
    picked = short = 0
    for pub in pubs:
        cands = [(int(r[0]), r[1]) for r in ctx.conn.execute("""
            SELECT post_id, post_date FROM archive_posts WHERE publication_id=? AND post_date >= ? AND type='newsletter' AND audience='everyone'
              AND COALESCE(is_ai_detection_disabled, 0) = 0 AND post_id NOT IN (SELECT substack_post_id FROM detections)
            ORDER BY post_id""", (pub, ctx.cutoff))]
        if len(cands) < min_recent:
            short += 1
            continue
        for pid, date in rng.sample(cands, min(k, len(cands))):
            ctx.conn.execute("INSERT OR IGNORE INTO extra_scans(post_id, publication_id, post_date, seed, picked_at, run_id) VALUES (?,?,?,?,?,?)",
                             (pid, pub, date, seed, db.now(), ctx.run_id))
            picked += 1
    ctx.commit()
    ctx.bump("extra_publications", len(pubs) - short)
    ctx.bump("extra_publications_short", short)
    ctx.bump("extra_picked", picked)
    log.info("extra scans: %d posts picked for %d publications (%d had fewer than %d candidates), seed %d", picked, len(pubs) - short, short, min_recent, seed)


def detect(ctx: Ctx, limit: int | None = None, refresh: bool = False, extra: bool = False) -> None:
    cookie = ctx.cookie
    if not cookie:
        raise RuntimeError("COOKIES_STRING is required: the detection endpoint only answers logged-in requests")
    ctx.require_live_cookie()
    cfg = ctx.settings["detect"]
    interval = float(cfg.get("interval_seconds", 6))
    cooldown = float(cfg.get("cooldown_seconds", 300))
    max_cooldowns = int(cfg.get("max_cooldowns_per_run", 3))
    if extra:
        sql = """
            SELECT x.post_id, u.host FROM extra_scans x JOIN publications u ON u.substack_id=x.publication_id
            LEFT JOIN extra_detections d ON d.substack_post_id=x.post_id
            WHERE u.host IS NOT NULL AND (d.substack_post_id IS NULL OR d.type IS NULL OR d.type='pending'""" + (" OR 1" if refresh else "") + """)
            ORDER BY x.publication_id, x.post_id"""
    else:
        sql = """
            SELECT p.substack_post_id, u.host FROM posts p JOIN publications u ON u.substack_id=p.publication_id
            LEFT JOIN detections d ON d.substack_post_id=p.substack_post_id
            WHERE p.post_date >= ? AND u.host IS NOT NULL AND (d.substack_post_id IS NULL OR d.type IS NULL OR d.type='pending'""" + (" OR 1" if refresh else "") + """)
            ORDER BY p.substack_post_id"""
    rows = ctx.conn.execute(sql + (f" LIMIT {int(limit)}" if limit else ""), () if extra else (ctx.cutoff,)).fetchall()
    log.info("detection for %d posts at one request per %.0f s (about %.0f min)", len(rows), interval, len(rows) * interval / 60)
    cooldowns = 0
    last = 0.0
    for row in rows:
        pid, host = int(row[0]), row[1]
        wait = last + interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        r = substack.detection(ctx.client, host, pid, cookie)
        last = time.monotonic()
        ctx.bump("detect_requests")
        if r.status == 429:
            cooldowns += 1
            ctx.bump("detect_cooldowns")
            ctx.commit()
            if cooldowns > max_cooldowns:
                log.warning("stopping after %d cooldowns; remaining posts stay pending", cooldowns)
                break
            log.warning("429 from the detection endpoint; pausing %.0f s", cooldown)
            time.sleep(cooldown)
            continue
        raw_ref = ctx.store_raw(r) if r.content else None
        d = None
        if r.content:
            try:
                d = r.json()
            except ValueError:
                d = None
        if not isinstance(d, dict):
            d = None
        db.set_detection(ctx.conn, substack.detection_fields(pid, r.status, d, ctx.run_id, raw_ref), "extra_detections" if extra else "detections")
        ctx.bump(f"detect_{(d or {}).get('type') or 'http_' + str(r.status)}")
        ctx.commit()

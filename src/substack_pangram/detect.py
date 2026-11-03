"""Stage 2: the stored Pangram result for every eligible post, paced well under the endpoint's limit."""
from __future__ import annotations

import logging
import time

from . import db, substack
from .context import Ctx

log = logging.getLogger(__name__)


def detect(ctx: Ctx, limit: int | None = None, refresh: bool = False) -> None:
    cookie = ctx.cookie
    if not cookie:
        raise RuntimeError("COOKIES_STRING is required: the detection endpoint only answers logged-in requests")
    ctx.require_live_cookie()
    cfg = ctx.settings["detect"]
    interval = float(cfg.get("interval_seconds", 6))
    cooldown = float(cfg.get("cooldown_seconds", 300))
    max_cooldowns = int(cfg.get("max_cooldowns_per_run", 3))
    sql = """
        SELECT p.substack_post_id, u.host FROM posts p JOIN publications u ON u.substack_id=p.publication_id
        LEFT JOIN detections d ON d.substack_post_id=p.substack_post_id
        WHERE p.post_date >= ? AND u.host IS NOT NULL AND (d.substack_post_id IS NULL OR d.type IS NULL OR d.type='pending'""" + (" OR 1" if refresh else "") + """)
        ORDER BY p.substack_post_id"""
    rows = ctx.conn.execute(sql + (f" LIMIT {int(limit)}" if limit else ""), (ctx.cutoff,)).fetchall()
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
        db.set_detection(ctx.conn, substack.detection_fields(pid, r.status, d, ctx.run_id, raw_ref))
        ctx.bump(f"detect_{(d or {}).get('type') or 'http_' + str(r.status)}")
        ctx.commit()

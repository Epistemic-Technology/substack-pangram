"""Stage: classify each sampled publication into one of Substack's leaderboard categories with Claude, and
validate the classifier blind against publications Substack itself ranks.

Substack exposes a publication's category only through the category leaderboards (about 525 publications
per category), so for the typical sampled publication there is no label. The classifier reads a short
dossier (name, tagline, author bio, language, and the titles, subtitles and descriptions of the most recent
posts) and returns a primary category, an optional secondary, and a confidence. Validation draws ranked
publications outside the sample, builds the same kind of dossier from live requests, and compares the
prediction with the leaderboard category; the export turns that into agreement rates and a confusion matrix.
"""
from __future__ import annotations

import hashlib
import json
import logging
import random
from typing import Any

from . import db, substack
from .context import Ctx

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You classify Substack publications into Substack's own leaderboard categories, the ones a writer picks for their publication in its settings.

You are given a dossier: the publication's name, tagline, author bio, language, and the titles, subtitles and descriptions of its most recent posts. Choose the single category that a careful Substack editor would file the publication under, judging by what the publication is mostly about rather than by any one post. Use "Podcasts" only for publications whose posts are mainly podcast episodes. Use "International" for news and politics about a region other than the United States that is not better described by another topic; use "World Politics" for international political analysis; use "U.S. Politics" for American politics; use "News" for general reporting. Use "Culture" for commentary on society, media and ideas that is not Literature, Philosophy, Music, Film & TV, Humor or Fiction. A personal diary or general-life newsletter with no dominant topic is "Culture". If the dossier is too thin to tell, still pick the most plausible category and give a low confidence.

Return JSON only."""

CATEGORY_FIELD_DESC = "The primary category: exactly one of the names in the list."


def category_names(ctx: Ctx) -> list[str]:
    names = [r[0] for r in ctx.conn.execute("SELECT name FROM categories ORDER BY name")]
    if not names:
        raise RuntimeError("no categories in the database: run `substack-pangram categories` first")
    return names


def output_schema(names: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            "category": {"type": "string", "enum": names, "description": CATEGORY_FIELD_DESC},
            "secondary": {"anyOf": [{"type": "string", "enum": names}, {"type": "null"}], "description": "A second category the publication could also be filed under, or null."},
            "confidence": {"type": "number", "description": "How sure you are of the primary category, from 0 to 1."},
            "rationale": {"type": "string", "description": "One sentence."},
        },
        "required": ["category", "secondary", "confidence", "rationale"],
        "additionalProperties": False,
    }


def system_blocks(names: list[str]) -> list[dict[str, Any]]:
    text = SYSTEM_PROMPT + "\n\nCategories:\n" + "\n".join(f"- {n}" for n in names)
    return [{"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}]


def prompt_hash(names: list[str]) -> str:
    return hashlib.sha256(json.dumps({"system": system_blocks(names), "schema": output_schema(names)}, sort_keys=True).encode()).hexdigest()[:16]


# --- dossiers -------------------------------------------------------------------------------------------

def _clean(s: Any, limit: int) -> str:
    s = " ".join(str(s or "").split())
    return s[:limit]


def render_dossier(pub: dict[str, Any], posts: list[dict[str, Any]], max_posts: int) -> str:
    """The text the model sees. `pub` has name, hero_text, bio, language; posts have title, subtitle,
    description, type, post_date (newest first)."""
    lines = [f"Publication: {_clean(pub.get('name'), 200)}"]
    if pub.get("hero_text"):
        lines.append(f"Tagline: {_clean(pub['hero_text'], 500)}")
    if pub.get("bio"):
        lines.append(f"Author bio: {_clean(pub['bio'], 500)}")
    if pub.get("language"):
        lines.append(f"Language: {pub['language']}")
    lines.append("")
    lines.append(f"Recent posts ({min(len(posts), max_posts)} of the newest, newest first):")
    for p in posts[:max_posts]:
        bits = [_clean(p.get("title"), 200)]
        if p.get("subtitle"):
            bits.append(_clean(p["subtitle"], 300))
        desc = p.get("description")
        if desc and desc != p.get("subtitle"):
            bits.append(_clean(desc, 300))
        kind = p.get("type")
        tag = f" [{kind}]" if kind and kind != "newsletter" else ""
        lines.append(f"- {' / '.join(b for b in bits if b)}{tag}")
    return "\n".join(lines)


def _posts_from_pages(ctx: Ctx, refs: list[str], pub_id: int) -> list[dict[str, Any]]:
    out: dict[int, dict[str, Any]] = {}
    for ref in refs:
        try:
            page = json.loads(ctx.raw.get(ref))
        except Exception:
            continue
        parsed = substack.archive_posts(page)
        for p in parsed[0] if parsed else []:
            if p.get("publication_id") == pub_id and p.get("id") is not None:
                out[int(p["id"])] = {"title": p.get("title"), "subtitle": p.get("subtitle"), "description": p.get("description"),
                                     "type": p.get("type"), "post_date": p.get("post_date")}
    return sorted(out.values(), key=lambda p: p.get("post_date") or "", reverse=True)


def sample_dossier(ctx: Ctx, pub_id: int, max_posts: int) -> tuple[str, int]:
    """Dossier for a sampled publication from what is already stored: the archive crawl's newest pages,
    falling back to the sampled posts themselves."""
    pub = ctx.conn.execute("SELECT name, hero_text, profile_bio bio, language FROM publications WHERE substack_id=?", (pub_id,)).fetchone()
    refs = [r[0] for r in ctx.conn.execute(
        "SELECT DISTINCT raw_ref FROM archive_posts WHERE publication_id=? AND raw_ref IS NOT NULL ORDER BY post_date DESC LIMIT ?", (pub_id, max_posts))]
    posts = _posts_from_pages(ctx, refs, pub_id)
    if not posts:
        posts = [dict(r) for r in ctx.conn.execute(
            "SELECT title, subtitle, description, type, post_date FROM posts WHERE publication_id=? ORDER BY post_date DESC LIMIT ?", (pub_id, max_posts))]
    return render_dossier(dict(pub) if pub else {}, posts, max_posts), min(len(posts), max_posts)


def live_dossier(ctx: Ctx, host: str, pub_id: int, max_posts: int) -> tuple[str | None, int, str | None]:
    """Dossier for a publication outside the sample, from two requests: its newest archive page and the
    by-id record of its newest post (for the tagline and author bio). Returns (text, n_posts, error)."""
    r = substack.archive_page(ctx.client, host, None, max_posts, None)
    ctx.bump("validate_archive_requests")
    if not r.ok:
        return None, 0, f"archive_http_{r.status}"
    try:
        parsed = substack.archive_posts(r.json())
    except ValueError:
        return None, 0, "archive_bad_json"
    page = parsed[0] if parsed else []
    if not page:
        return None, 0, "archive_empty"
    ctx.store_raw(r)
    posts = [{"title": p.get("title"), "subtitle": p.get("subtitle"), "description": p.get("description"), "type": p.get("type"), "post_date": p.get("post_date")}
             for p in page if isinstance(p, dict)]
    pub: dict[str, Any] = {}
    newest = next((p for p in page if isinstance(p, dict) and p.get("id") is not None), None)
    if newest is not None:
        r2 = substack.post_by_id(ctx.client, int(newest["id"]), None)
        ctx.bump("validate_post_requests")
        if r2.ok:
            try:
                d = r2.json()
                pubobj = d.get("publication") or {}
                pub = {"name": pubobj.get("name"), "hero_text": pubobj.get("hero_text"), "bio": pubobj.get("author_bio"), "language": pubobj.get("language")}
            except ValueError:
                pass
    if not pub.get("name"):
        pub["name"] = ctx.conn.execute("SELECT json_extract(pub_json, '$.name') FROM category_rankings WHERE publication_id=? LIMIT 1", (pub_id,)).fetchone()[0]
    return render_dossier(pub, posts, max_posts), min(len(posts), max_posts), None


# --- the model call -------------------------------------------------------------------------------------

def _client():
    import anthropic

    return anthropic.Anthropic()


def classify_text(client, dossier: str, names: list[str], model: str, effort: str) -> dict[str, Any]:
    """One classification. Returns the parsed JSON plus request metadata; on a refusal or malformed
    output, `error` is set and the category fields are None."""
    import anthropic

    out: dict[str, Any] = {"category": None, "secondary": None, "confidence": None, "rationale": None, "request_id": None,
                           "input_tokens": None, "output_tokens": None, "stop_reason": None, "error": None, "model": model}
    try:
        resp = client.beta.messages.create(
            model=model,
            max_tokens=512,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": output_schema(names)}},
            system=system_blocks(names),
            messages=[{"role": "user", "content": dossier}],
        )
    except anthropic.RateLimitError as e:
        out["error"] = f"rate_limit: {e.message}"
        return out
    except anthropic.APIStatusError as e:
        out["error"] = f"api_{e.status_code}: {e.message}"
        return out
    except anthropic.APIConnectionError as e:
        out["error"] = f"connection: {e}"
        return out
    out["request_id"] = getattr(resp, "_request_id", None)
    out["model"] = getattr(resp, "model", model)
    out["stop_reason"] = resp.stop_reason
    if resp.usage:
        out["input_tokens"] = resp.usage.input_tokens
        out["output_tokens"] = resp.usage.output_tokens
    if resp.stop_reason == "refusal":
        cat = getattr(getattr(resp, "stop_details", None), "category", None)
        out["error"] = f"refusal: {cat}"
        return out
    text = next((b.text for b in resp.content if b.type == "text"), None)
    if text is None:
        out["error"] = "no_text"
        return out
    try:
        data = json.loads(text)
    except ValueError:
        out["error"] = "bad_json"
        return out
    if data.get("category") not in names:
        out["error"] = f"unknown_category: {data.get('category')!r}"
        return out
    out.update({"category": data["category"], "secondary": data.get("secondary") if data.get("secondary") in names else None,
                "confidence": float(data.get("confidence") or 0), "rationale": data.get("rationale")})
    return out


def _store(ctx: Ctx, pub_id: int, kind: str, truth: str | None, res: dict[str, Any], dossier: str | None, n_posts: int, phash: str, effort: str) -> None:
    ref = ctx.raw.put(dossier.encode("utf-8"), "txt") if dossier else None
    ctx.conn.execute(
        """INSERT OR REPLACE INTO classifications(publication_id, kind, truth_category_name, category_name, secondary_category_name, confidence, rationale,
             model, effort, prompt_hash, input_hash, input_posts, request_id, input_tokens, output_tokens, stop_reason, error, dossier_raw_ref, created_at, run_id)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (pub_id, kind, truth, res["category"], res["secondary"], res["confidence"], res["rationale"], res["model"], effort, phash,
         hashlib.sha256((dossier or "").encode()).hexdigest()[:16], n_posts, res["request_id"], res["input_tokens"], res["output_tokens"],
         res["stop_reason"], res["error"], ref, db.now(), ctx.run_id),
    )
    ctx.commit()


def _settings(ctx: Ctx) -> tuple[str, str, int]:
    return (str(ctx.settings.get("classify", "model", default="claude-opus-5-5")),
            str(ctx.settings.get("classify", "effort", default="low")),
            int(ctx.settings.get("classify", "max_posts", default=20)))


def classify(ctx: Ctx, limit: int | None = None, refresh: bool = False) -> None:
    """Classify every publication with an in-population post. Idempotent: publications with a stored
    result are skipped unless --refresh."""
    model, effort, max_posts = _settings(ctx)
    names = category_names(ctx)
    phash = prompt_hash(names)
    sql = """SELECT u.substack_id, u.leaderboard_category_name FROM publications u
             WHERE u.substack_id IN (SELECT DISTINCT publication_id FROM posts WHERE post_date >= ?)""" + \
          ("" if refresh else " AND u.substack_id NOT IN (SELECT publication_id FROM classifications WHERE error IS NULL)") + " ORDER BY u.substack_id"
    rows = ctx.conn.execute(sql + (f" LIMIT {int(limit)}" if limit else ""), (ctx.cutoff,)).fetchall()
    log.info("classifying %d publications with %s (effort %s)", len(rows), model, effort)
    client = _client()
    for row in rows:
        pid = int(row[0])
        truth = row[1] if row[1] and not str(row[1]).startswith("country:") else None
        dossier, n_posts = sample_dossier(ctx, pid, max_posts)
        res = classify_text(client, dossier, names, model, effort)
        _store(ctx, pid, "sample", truth, res, dossier, n_posts, phash, effort)
        ctx.bump("classify_error" if res["error"] else "classified")
        if res["error"] and res["error"].startswith("rate_limit"):
            log.warning("rate limited by the Claude API; stopping (rerun to resume)")
            break


def validate(ctx: Ctx, per_category: int | None = None, refresh: bool = False, seed: int | None = None) -> None:
    """Blind check against the leaderboards: for each category, a seeded random draw of ranked publications
    that are not in the sample, each classified from a live dossier."""
    model, effort, max_posts = _settings(ctx)
    per_category = int(per_category if per_category is not None else ctx.settings.get("classify", "validate_per_category", default=10))
    seed = int(seed if seed is not None else ctx.settings.get("classify", "seed", default=20261104))
    names = category_names(ctx)
    phash = prompt_hash(names)
    sampled = {int(r[0]) for r in ctx.conn.execute("SELECT DISTINCT publication_id FROM posts WHERE post_date >= ? AND publication_id IS NOT NULL", (ctx.cutoff,))}
    done = {int(r[0]) for r in ctx.conn.execute("SELECT publication_id FROM classifications WHERE kind='check' AND error IS NULL")}
    rng = random.Random(seed)
    client = _client()
    plan: list[tuple[int, str, str]] = []
    for cat in ctx.conn.execute("SELECT id, name FROM categories ORDER BY name"):
        rows = [(int(r[0]), r[1]) for r in ctx.conn.execute(
            "SELECT publication_id, pub_json FROM category_rankings WHERE category_id=? ORDER BY publication_id", (cat[0],))]
        rows = [r for r in rows if r[0] not in sampled]
        rng.shuffle(rows)
        for pid, pj in rows[:per_category]:
            plan.append((pid, cat[1], pj))
    log.info("validating %d leaderboard publications (%d per category, seed %d)", len(plan), per_category, seed)
    for pid, truth, pj in plan:
        if pid in done and not refresh:
            continue
        try:
            pub = json.loads(pj or "{}")
        except ValueError:
            pub = {}
        host = substack.host_for(pub)
        if not host:
            ctx.bump("validate_no_host")
            continue
        dossier, n_posts, err = live_dossier(ctx, host, pid, max_posts)
        if dossier is None:
            res = {"category": None, "secondary": None, "confidence": None, "rationale": None, "request_id": None, "input_tokens": None,
                   "output_tokens": None, "stop_reason": None, "error": err, "model": model}
            _store(ctx, pid, "check", truth, res, None, 0, phash, effort)
            ctx.bump("validate_dossier_error")
            continue
        res = classify_text(client, dossier, names, model, effort)
        _store(ctx, pid, "check", truth, res, dossier, n_posts, phash, effort)
        ctx.bump("validate_error" if res["error"] else "validated")
        if res["error"] and res["error"].startswith("rate_limit"):
            log.warning("rate limited by the Claude API; stopping (rerun to resume)")
            break

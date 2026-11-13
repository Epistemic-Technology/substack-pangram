"""Thin wrappers over the Substack endpoints this study uses, and field mappers onto our tables.

Verified 2026-11-03 (see PLAN.md §2). Only `post_by_id` and `detection` are sent the session cookie:
the AI-detection fields are served only to logged-in requests. Nothing here bypasses a paywall; gated
posts come back as "Subscription required" and are recorded as such.
"""
from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote_plus, urlsplit

from .db import now
from .http import Client, Response

SUBSTACK_SUFFIX = ".substack.com"


def host_for(pub: dict[str, Any]) -> str | None:
    base = pub.get("base_url")
    if base:
        h = urlsplit(base).hostname
        if h:
            return h.lower()
    if pub.get("custom_domain"):
        return str(pub["custom_domain"]).lower().strip().rstrip(".")
    if pub.get("subdomain"):
        return str(pub["subdomain"]).lower() + SUBSTACK_SUFFIX
    return None


def _int(v: Any) -> int | None:
    if v is None or v == "":
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _flag(v: Any) -> int | None:
    return None if v is None else int(bool(v))


# ------------------------------------------------------------------ endpoints

def post_by_id(client: Client, post_id: int, cookie: str | None = None) -> Response:
    """{"post": {...}, "publication": {...}, "publicationSettings": {...}}; 404 for drafts and deleted
    posts, 451 for geoblocked ones. With a cookie the post carries is_ai_generated_text /
    is_ai_detection_disabled (absent when unscanned, or when the post is gated for this viewer)."""
    return client.get(f"https://substack.com/api/v1/posts/by-id/{post_id}", headers={"Cookie": cookie} if cookie else None)


def detection(client: Client, host: str, post_id: int, cookie: str) -> Response:
    """The reader-facing "Scan for AI text" result. Served from Substack's store, not a live scan
    (~200 ms, identical on repeat, pre-cutoff posts refused outright). Heavily rate-limited."""
    return client.get(f"https://{host}/api/v1/pangram/detection/p-{post_id}", headers={"Cookie": cookie})


def public_profile(client: Client, handle: str) -> Response:
    return client.get(f"https://substack.com/api/v1/user/{quote_plus(handle)}/public_profile")


def categories(client: Client) -> Response:
    return client.get("https://substack.com/api/v1/categories")


def category_page(client: Client, category_id: int | str, page: int) -> Response:
    """25 publications a page, `more` flag; the page after the last returns 400."""
    return client.get(f"https://substack.com/api/v1/category/public/{category_id}/all?page={page}")


def post_by_slug(client: Client, host: str, slug: str, cookie: str | None = None) -> Response:
    """The full post record on its own host, body_html included (a paywall preview for posts the viewer
    cannot read, with truncated_body_text set). With a cookie the AI-flag keys are present too."""
    return client.get(f"https://{host}/api/v1/posts/{quote_plus(slug)}", headers={"Cookie": cookie} if cookie else None)


def body_fields(pid: int, status: int, d: dict[str, Any] | None, run_id: int, raw_ref: str | None, fetched_at: str, error: str | None = None) -> dict[str, Any]:
    from .text import html_to_text, word_count

    d = d or {}
    html = d.get("body_html") if isinstance(d.get("body_html"), str) else None
    words = word_count(html_to_text(html)) if html else None
    wc = _int(d.get("wordcount"))
    # truncated_body_text is set on paid posts even when the full body is served, so truncation is judged by the
    # word count alone: fewer than 80% of Substack's own count means a paywall preview.
    truncated = None
    if html is not None:
        truncated = 1 if (wc and words is not None and words < 0.8 * wc) else 0
    return {
        "substack_post_id": pid, "fetched_at": fetched_at, "run_id": run_id, "http_status": status,
        "body_chars": len(html) if html is not None else None, "body_words": words, "wordcount": wc, "truncated": truncated,
        "reaction_count": _int(d.get("reaction_count")), "comment_count": _int(d.get("comment_count")), "restack_count": _int(d.get("restacks")),
        "is_ai_generated_text": _flag(d["is_ai_generated_text"]) if "is_ai_generated_text" in d else None,
        "is_ai_detection_disabled": _flag(d["is_ai_detection_disabled"]) if "is_ai_detection_disabled" in d else None,
        "error": error, "raw_ref": raw_ref,
    }


def archive_page(client: Client, host: str, cursor: str | None = None, limit: int = 25, cookie: str | None = None) -> Response:
    """A publication's archive, newest first, paged by cursor. Substack dropped offset paging on 2026-11-05
    (any offset above 0 returns [] while offset=0 still answers, so a crawl silently stops after one page);
    its own archive page now sends `paging=cursor&cursor=<base64 {"post_date": ...}>` and gets back
    {"posts": [...], "nextCursor": str | None}. limit is capped at 25 since 2026-11-12 (50 before; 400 "Invalid value" above the cap). With a cookie each post
    carries the stored AI flags."""
    url = f"https://{host}/api/v1/archive?sort=new&search=&limit={limit}&paging=cursor" + (f"&cursor={cursor}" if cursor else "")
    return client.get(url, headers={"Cookie": cookie} if cookie else None)


def archive_posts(page: Any) -> tuple[list[dict[str, Any]], str | None] | None:
    """(posts, next cursor) from a decoded archive response: the cursor shape {"posts", "nextCursor"} or the
    bare list the offset endpoint returned until 2026-11-05 (stored raw pages). None for any other shape."""
    if isinstance(page, list):
        return [p for p in page if isinstance(p, dict)], None
    if isinstance(page, dict) and isinstance(page.get("posts"), list):
        return [p for p in page["posts"] if isinstance(p, dict)], (page.get("nextCursor") or None)
    return None


def archive_post_fields(p: dict[str, Any], publication_id: int, fetched_at: str, raw_ref: str | None) -> dict[str, Any]:
    return {
        "post_id": p.get("id"), "publication_id": publication_id, "post_date": p.get("post_date"), "type": p.get("type"),
        "audience": p.get("audience"), "wordcount": _int(p.get("wordcount")), "reaction_count": _int(p.get("reaction_count")),
        "comment_count": _int(p.get("comment_count")), "restack_count": _int(p.get("restacks")),
        "is_ai_generated_text": _flag(p["is_ai_generated_text"]) if "is_ai_generated_text" in p else None,
        "is_ai_detection_disabled": _flag(p["is_ai_detection_disabled"]) if "is_ai_detection_disabled" in p else None,
        "fetched_at": fetched_at, "raw_ref": raw_ref,
    }


def search_posts(client: Client, query: str, page: int) -> Response:
    """Site-wide post search, anonymous. Recency-ranked, so its top results carry the newest ids."""
    return client.get(
        f"https://substack.com/api/v1/post/search?query={quote_plus(query)}&includePlatformResults=true&filter=all&page={page}"
    )


def cookie_is_live(client: Client, cookie: str | None, flagged_post_id: int) -> bool:
    """True if a logged-in request to a known scanned post returns the AI-flag keys."""
    if not cookie:
        return False
    r = post_by_id(client, flagged_post_id, cookie)
    if not r.ok:
        return False
    try:
        post = r.json().get("post") or {}
    except ValueError:
        return False
    return "is_ai_generated_text" in post


# ------------------------------------------------------------------ field mappers

def pub_fields(pub: dict[str, Any], run_id: int | None, raw_ref: str | None) -> dict[str, Any]:
    return {
        "substack_id": pub.get("id"),
        "host": host_for(pub),
        "subdomain": pub.get("subdomain"),
        "custom_domain": pub.get("custom_domain"),
        "name": pub.get("name"),
        "hero_text": pub.get("hero_text"),
        "author_name": pub.get("author_name"),
        "author_handle": pub.get("author_handle"),
        "author_id": pub.get("author_id") or pub.get("primary_user_id"),
        "language": pub.get("language"),
        "type": pub.get("type"),
        "created_at_substack": pub.get("created_at"),
        "first_post_date": pub.get("first_post_date"),
        "free_subscriber_magnitude": _int(pub.get("freeSubscriberCountOrderOfMagnitude")),
        "ranking_detail": pub.get("rankingDetail"),
        "ranking_detail_free": pub.get("rankingDetailFreeIncluded"),
        "tier": _int(pub.get("tier")),
        "author_bestseller_tier": _int(pub.get("author_bestseller_tier")),
        "has_podcast": _flag(pub.get("has_podcast")),
        "payments_state": pub.get("payments_state"),
        "is_personal_mode": _flag(pub.get("is_personal_mode")),
        "explicit": _flag(pub.get("explicit")),
        "first_seen_run": run_id,
        "raw_ref": raw_ref,
    }


def post_fields(p: dict[str, Any], fetched_at: str, raw_ref: str | None) -> dict[str, Any]:
    bylines = [{"id": b.get("id"), "name": b.get("name"), "handle": b.get("handle")} for b in (p.get("publishedBylines") or []) if isinstance(b, dict)]
    tags = [t.get("name") for t in (p.get("postTags") or []) if isinstance(t, dict) and t.get("name")]
    return {
        "substack_post_id": p.get("id"),
        "publication_id": p.get("publication_id"),
        "slug": p.get("slug"),
        "canonical_url": p.get("canonical_url"),
        "title": p.get("title"),
        "subtitle": p.get("subtitle"),
        "description": p.get("description"),
        "post_date": p.get("post_date"),
        "updated_at": p.get("updated_at"),
        "type": p.get("type"),
        "audience": p.get("audience"),
        "wordcount": _int(p.get("wordcount")),
        "language": p.get("language"),
        "section_name": p.get("section_name"),
        "reaction_count": _int(p.get("reaction_count")),
        "comment_count": _int(p.get("comment_count")),
        "child_comment_count": _int(p.get("child_comment_count")),
        "restack_count": _int(p.get("restacks")),
        "cover_image": p.get("cover_image"),
        "has_voiceover": _flag(p.get("has_voiceover")),
        "podcast_duration": p.get("podcast_duration"),
        "has_video": _flag(p.get("video_upload_id") or p.get("videoUpload")),
        "bylines_json": json.dumps(bylines) if bylines else None,
        "tags_json": json.dumps(tags) if tags else None,
        # Distinguish "key absent" (NULL) from false (0): absence means unscanned or hidden from this viewer.
        "is_ai_generated_text": _flag(p["is_ai_generated_text"]) if "is_ai_generated_text" in p else None,
        "is_ai_detection_disabled": _flag(p["is_ai_detection_disabled"]) if "is_ai_detection_disabled" in p else None,
        "metadata_fetched_at": fetched_at,
        "raw_ref": raw_ref,
    }


def detection_fields(post_id: int, status: int, d: dict[str, Any] | None, run_id: int, raw_ref: str | None) -> dict[str, Any]:
    d = d or {}
    disc = d.get("disclosure") if isinstance(d.get("disclosure"), dict) else {}
    return {
        "substack_post_id": post_id,
        "fetched_at": now(),
        "run_id": run_id,
        "http_status": status,
        "type": d.get("type"),
        "header": d.get("header"),
        "details": d.get("details"),
        "fraction_ai": d.get("fraction_ai"),
        "fraction_ai_assisted": d.get("fraction_ai_assisted"),
        "fraction_human": d.get("fraction_human"),
        "can_disable": _flag(d.get("can_disable")),
        "disclosure_text": (disc.get("text") or None) if disc else None,
        "raw_ref": raw_ref,
    }


def profile_fields(prof: dict[str, Any], status: int, raw_ref: str | None) -> dict[str, Any]:
    lb = prof.get("leaderboardRanking") if isinstance(prof.get("leaderboardRanking"), dict) else None
    return {
        "profile_fetched_at": now(),
        "profile_status": status,
        "profile_follower_count": _int(prof.get("followerCount")),
        "profile_bestseller_tier": _int(prof.get("bestseller_tier")),
        # subscriberCountNumber is the publication's total subscriber count rounded to two significant figures
        # ("4.3K+ subscribers" -> 4300). It is 0 with the string "See subscribers" when hidden: stored as NULL.
        "profile_subscriber_count": (_int(prof.get("subscriberCountNumber")) or None) if prof.get("subscriberCountNumber") else None,
        "profile_subscriber_string": prof.get("subscriberCountString"),
        "profile_free_subscriber_floor": _int(prof.get("rough_num_free_subscribers_int")),
        "profile_bio": prof.get("bio"),
        "leaderboard_category_id": str(lb["category_id"]) if lb and lb.get("category_id") is not None else None,
        "leaderboard_category_name": lb.get("category_name") if lb else None,
        "leaderboard_json": json.dumps(lb) if lb else None,
        "profile_raw_ref": raw_ref,
    }

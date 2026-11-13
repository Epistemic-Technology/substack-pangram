"""Analysis population and outcome classification. Pure functions, so the export and the tests share them.

Outcome of a post in the frame, from the stored flags and the detection row:
  scanned        a Pangram result with fractions
  disabled       the writer turned detection off for the post
  gated          paid / subscriber / founding post: the result is not served to a non-subscriber
  unsupported    podcast or video post: not scanned
  too_short      "Not enough text": Pangram declined to score the post
  not_eligible   published before the cutoff instant (should not occur for in-population posts)
  paywalled      dated after the cutoff but not public: outside the population, listed for completeness
  pending        no detection row yet
  error          anything else (transport failure, unknown response type)
"""
from __future__ import annotations

from typing import Any

# Substack's own labels on a success response, from most to least AI. Bands are derived from the header
# text, not from thresholds we choose; the fraction is kept alongside.
# The labels step on fraction_human: <=0.01 fully AI, <=0.1 AI-assisted, <=0.5 partially, <0.9 mostly human,
# <0.99 human, else fully human (observed on 2,611 scanned posts, 2026-11-04).
BANDS = ["Fully AI-assisted text", "AI-assisted text", "Partially AI-assisted text", "Mostly Human-Written", "Human-Written", "Fully Human-Written"]
BAND_KEYS = {"Fully AI-assisted text": "fully_ai", "AI-assisted text": "ai_assisted", "Partially AI-assisted text": "partially_ai",
             "Mostly Human-Written": "mostly_human", "Human-Written": "human", "Fully Human-Written": "fully_human"}
BAND_ORDER = ["fully_ai", "ai_assisted", "partially_ai", "mostly_human", "human", "fully_human"]
# "Any AI": Substack's label is anything but "Fully Human-Written", i.e. at least 1% of the text was scored as AI
# or AI-assisted.
ANY_AI_BANDS = ("fully_ai", "ai_assisted", "partially_ai", "mostly_human", "human")


PUBLIC_AUDIENCE = "everyone"


def is_public(post: dict[str, Any] | Any) -> bool:
    """Readable without a subscription. Substack's ``audience`` is ``everyone`` for public posts; ``only_free``,
    ``only_paid``, ``only_subscribers`` and ``founding`` are gated for a non-subscriber. A missing value counts as
    public so that rows without the field are not dropped."""
    try:
        a = post["audience"]
    except (KeyError, IndexError, TypeError):
        a = None
    return a is None or a == PUBLIC_AUDIENCE


def in_population(post: dict[str, Any] | Any, cutoff: str) -> bool:
    """Public, published, dated at or after the cutoff instant. Paywalled and subscriber-only posts are recorded
    but out of scope (since 2026-11-13): the detection result is not served to a non-subscriber, so they can only
    ever be a gap, and the study is of what readers can see."""
    d = post["post_date"] if post is not None else None
    return bool(d) and d >= cutoff and is_public(post)


def outcome(post: dict[str, Any] | Any, det: dict[str, Any] | Any | None) -> str:
    if det is None:
        return "pending"
    t = det["type"]
    if t == "success" and det["fraction_ai"] is not None:
        return "scanned"
    if t == "disabled":
        return "disabled"
    header = (det["header"] or "").lower()
    details = (det["details"] or "").lower()
    if t == "error":
        if "subscription" in header or "subscriber" in details:
            return "gated"
        if "video" in header or "podcast" in header or "not currently support scanning video" in details:
            return "unsupported"
        if "not eligible" in header or "published before" in details:
            return "not_eligible"
        if "not enough text" in header or "requires more text" in details:
            return "too_short"
    if det["http_status"] == 403:
        return "gated"
    return "error"


def band(det: dict[str, Any] | Any | None) -> str | None:
    if det is None or det["type"] != "success":
        return None
    key = BAND_KEYS.get(det["header"] or "")
    if key:
        return key
    # Unknown label text: fall back on the human fraction, which is what the labels step on, so nothing is dropped.
    h = det["fraction_human"]
    if h is None:
        if det["fraction_ai"] is None:
            return None
        h = 1 - det["fraction_ai"] - (det["fraction_ai_assisted"] or 0)
    return ("fully_ai" if h <= 0.01 else "ai_assisted" if h <= 0.1 else "partially_ai" if h <= 0.5
            else "mostly_human" if h < 0.9 else "human" if h < 0.99 else "fully_human")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a proportion."""
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def frequency(dates: list[str], cutoff: str, window_days: int, now: str) -> dict[str, Any]:
    """Posting rates per week in the window before the cutoff and the matching window after it (capped at
    `now`). `dates` are ISO strings; comparison is lexical, which is safe for Substack's Z-suffixed format."""
    from datetime import datetime, timedelta

    c = datetime.fromisoformat(cutoff.replace("Z", "+00:00"))
    start = c - timedelta(days=window_days)
    end = min(c + timedelta(days=window_days), datetime.fromisoformat(now.replace("Z", "+00:00")))
    iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%S.") + f"{d.microsecond // 1000:03d}Z"  # noqa: E731  Substack's format
    before = sum(1 for d in dates if d and iso(start) <= d < cutoff)
    after = sum(1 for d in dates if d and cutoff <= d < iso(end))
    wb = window_days / 7
    wa = max((end - c).total_seconds() / 86400, 0) / 7
    rb = before / wb if wb else None
    ra = after / wa if wa else None
    return {"before": before, "after": after, "weeks_before": round(wb, 2), "weeks_after": round(wa, 2),
            "rate_before": rb, "rate_after": ra,
            "log_ratio": (__import__("math").log((ra + 0.05) / (rb + 0.05)) if rb is not None and ra is not None else None)}


# Substack's `freeSubscriberCountOrderOfMagnitude` is a rounded count, served only below 1,000; above that the
# publication carries a label ("Thousands of subscribers", ...). Both are folded into one ordered tier.
SUBS_TIERS = ["<10", "10-99", "100-999", "1k-9.9k", "10k-99k", "100k+"]
_LABEL_TIERS = {"Thousands of subscribers": "1k-9.9k", "Tens of thousands of subscribers": "10k-99k",
                "Hundreds of thousands of subscribers": "100k+", "Millions of subscribers": "100k+",
                "Hundreds of subscribers": "100-999"}


def subs_tier_from_count(n: int | None) -> str | None:
    """Size tier from a subscriber count (the profile's two-significant-figure total)."""
    if n is None or n <= 0:
        return None
    for lo, t in ((100_000, "100k+"), (10_000, "10k-99k"), (1_000, "1k-9.9k"), (100, "100-999"), (10, "10-99")):
        if n >= lo:
            return t
    return "<10"


def subs_tier(magnitude: int | None, label: str | None, count: int | None = None) -> str | None:
    """Subscriber size tier: from the profile's subscriber count when it is public, else from the rounded
    free count (served only below 1,000) or the ranking label."""
    t = subs_tier_from_count(count)
    if t:
        return t
    if magnitude is not None:
        if magnitude < 10:
            return "<10"
        if magnitude < 100:
            return "10-99"
        if magnitude < 1000:
            return "100-999"
    return _LABEL_TIERS.get(label or "")


def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    return xs[len(xs) // 2] if xs else None


def window_stats(posts: list[dict[str, Any]], cutoff: str, window_days: int, now: str) -> dict[str, Any]:
    """`frequency` plus per-post medians (word count, reactions, comments) in the matched windows.
    Each post is {"date", "wordcount", "reactions", "comments"}."""
    f = frequency([p.get("date") for p in posts], cutoff, window_days, now)
    from datetime import datetime, timedelta

    c = datetime.fromisoformat(cutoff.replace("Z", "+00:00"))
    start = c - timedelta(days=window_days)
    end = min(c + timedelta(days=window_days), datetime.fromisoformat(now.replace("Z", "+00:00")))
    iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%S.") + f"{d.microsecond // 1000:03d}Z"  # noqa: E731
    before = [p for p in posts if p.get("date") and iso(start) <= p["date"] < cutoff]
    after = [p for p in posts if p.get("date") and cutoff <= p["date"] < iso(end)]
    for key in ("wordcount", "reactions", "comments"):
        f[f"median_{key}_before"] = _median([p.get(key) for p in before])
        f[f"median_{key}_after"] = _median([p.get(key) for p in after])
    return f

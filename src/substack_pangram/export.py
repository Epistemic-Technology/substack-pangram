"""The analysis export: everything the site shows, computed from the SQLite file and written as JSON to
site/src/data/. Metadata, links and detection results only; no post bodies are ever fetched or stored.
"""
from __future__ import annotations

import json
import logging
from collections import Counter, defaultdict
from pathlib import Path

from .config import PROJECT_ROOT
from .context import Ctx
from .db import now
from .scope import ANY_AI_BANDS, BAND_KEYS, BAND_ORDER, SUBS_TIERS, band, in_population, is_public, outcome, subs_tier, wilson, window_stats  # noqa: F401

log = logging.getLogger(__name__)

OUTCOMES = ["scanned", "disabled", "gated", "unsupported", "too_short", "not_eligible", "pending", "error"]
BAND_LABELS = {v: k for k, v in BAND_KEYS.items()}


def _rows(ctx: Ctx):
    posts = ctx.conn.execute(
        """SELECT p.*, u.name pub_name, u.host, u.author_name, u.author_handle, u.language pub_language, u.type pub_type,
                  u.free_subscriber_magnitude, u.ranking_detail, u.ranking_detail_free, u.profile_subscriber_count,
                  c.category_name category_llm, c.secondary_category_name category_llm_secondary, c.confidence category_llm_confidence, u.tier, u.author_bestseller_tier, u.profile_follower_count,
                  u.profile_bestseller_tier, u.leaderboard_category_name, u.created_at_substack,
                  f.wave_id, f.status frame_status
           FROM posts p JOIN frame f ON f.post_id=p.substack_post_id LEFT JOIN publications u ON u.substack_id=p.publication_id
           LEFT JOIN classifications c ON c.publication_id=p.publication_id AND c.kind='sample' AND c.error IS NULL"""
    ).fetchall()
    dets = {int(r["substack_post_id"]): r for r in ctx.conn.execute("SELECT * FROM detections")}
    cats = {}
    for r in ctx.conn.execute("SELECT r.publication_id, c.name, r.rank FROM category_rankings r JOIN categories c ON c.id=r.category_id ORDER BY r.rank"):
        cats.setdefault(int(r["publication_id"]), (r["name"], int(r["rank"])))
    return posts, dets, cats


def _share(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "p": (k / n) if n else None, "lo": lo, "hi": hi}


def _breakdown(items: list[dict], key: str, min_n: int = 1) -> list[dict]:
    """Per group: scanned count, band counts, and the shares of fully-AI and any-AI among scanned."""
    groups: dict = defaultdict(list)
    for it in items:
        groups[it.get(key) if it.get(key) is not None else "unknown"].append(it)
    out = []
    for g, its in groups.items():
        scanned = [i for i in its if i["outcome"] == "scanned"]
        if len(its) < min_n:
            continue
        bands = Counter(i["band"] for i in scanned)
        out.append({
            "group": g, "posts": len(its), "scanned": len(scanned),
            "outcomes": dict(Counter(i["outcome"] for i in its)),
            "bands": {b: bands.get(b, 0) for b in BAND_ORDER},
            "fully_ai": _share(bands.get("fully_ai", 0), len(scanned)),
            "any_ai": _share(sum(bands.get(b, 0) for b in ANY_AI_BANDS), len(scanned)),
            "mean_fraction_ai": (sum(i["fraction_ai"] for i in scanned) / len(scanned)) if scanned else None,
        })
    return sorted(out, key=lambda o: -o["posts"])


def _category_table(ctx: Ctx, pop: list[dict]) -> list[dict]:
    """Every Substack category leaderboard, with how many sampled posts and publications fall in it."""
    by_cat = defaultdict(list)
    for i in pop:
        if i["category"]:
            by_cat[i["category"]].append(i)
    out = []
    for r in ctx.conn.execute("SELECT c.id, c.name, c.slug, COUNT(r.publication_id) ranked FROM categories c LEFT JOIN category_rankings r ON r.category_id=c.id GROUP BY c.id ORDER BY c.name"):
        its = by_cat.get(r["name"], [])
        scanned = [i for i in its if i["outcome"] == "scanned"]
        out.append({"name": r["name"], "slug": r["slug"], "url": f"https://substack.com/leaderboard/{r['slug']}", "ranked": int(r["ranked"]),
                    "publications": len({i["pub_id"] for i in its}), "posts": len(its), "scanned": len(scanned),
                    "any_ai": sum(1 for i in scanned if i["band"] in ANY_AI_BANDS),
                    "fully_ai": sum(1 for i in scanned if i["band"] == "fully_ai")})
    return out


def _classifier_report(ctx: Ctx, pop: list[dict]) -> dict:
    """How the Claude category classifier lines up with Substack's leaderboards. Checks are blind: the
    leaderboard category is never shown to the model. Two sources: ranked publications drawn outside the
    sample (`validate`), and sampled publications that happen to be ranked."""
    rows = [dict(r) for r in ctx.conn.execute(
        "SELECT kind, truth_category_name truth, category_name pred, secondary_category_name second, confidence, model, input_tokens, output_tokens, error FROM classifications")]
    sample_rows = [r for r in rows if r["kind"] == "sample"]
    checks = [r for r in rows if r["truth"] and r["pred"] and not r["error"]]
    names = [r[0] for r in ctx.conn.execute("SELECT name FROM categories ORDER BY name")]
    conf = Counter((r["truth"], r["pred"]) for r in checks)
    per_cat = []
    for n in names:
        truth_n = sum(1 for r in checks if r["truth"] == n)
        pred_n = sum(1 for r in checks if r["pred"] == n)
        hit = conf.get((n, n), 0)
        top2 = sum(1 for r in checks if r["truth"] == n and n in (r["pred"], r["second"]))
        per_cat.append({"category": n, "checks": truth_n, "correct": hit, "recall": (hit / truth_n) if truth_n else None,
                        "top2_recall": (top2 / truth_n) if truth_n else None,
                        "predicted": pred_n, "precision": (hit / pred_n) if pred_n else None,
                        "sampled_publications": sum(1 for r in sample_rows if r["pred"] == n and not r["error"])})
    k = sum(1 for r in checks if r["truth"] == r["pred"])
    k2 = sum(1 for r in checks if r["truth"] in (r["pred"], r["second"]))
    hi = [r for r in checks if (r["confidence"] or 0) >= 0.8]
    return {
        "model": next((r["model"] for r in rows if r["model"]), None),
        "classified": sum(1 for r in sample_rows if not r["error"]), "errors": sum(1 for r in sample_rows if r["error"]),
        "coverage": _share(sum(1 for i in pop if i["category_llm"]), len(pop)),
        "checks": len(checks), "checks_outside_sample": sum(1 for r in checks if r["kind"] == "check"),
        "checks_in_sample": sum(1 for r in checks if r["kind"] == "sample"),
        "agreement": _share(k, len(checks)), "top2_agreement": _share(k2, len(checks)),
        "agreement_high_confidence": _share(sum(1 for r in hi if r["truth"] == r["pred"]), len(hi)),
        "per_category": per_cat,
        "confusion": [{"truth": t, "predicted": p, "count": c} for (t, p), c in sorted(conf.items())],
        "tokens": {"input": sum(r["input_tokens"] or 0 for r in rows), "output": sum(r["output_tokens"] or 0 for r in rows)},
    }


# List prices in dollars per million tokens (input, output), as of 2026-11-14. Dollar amounts are never logged, only
# token counts per call, so cost is reconstructed here; an unlisted model gets no estimate. Jev's rate is the flat
# per-token rate noted in settings.yaml, assumed to apply to input and output alike.
MODEL_PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-opus-5": (5.0, 25.0), "jev-": (0.042, 0.042)}
_USAGE_TASKS = [
    ("Category classifier, sampled publications", "classifications", "kind = 'sample'"),
    ("Category classifier, blind checks", "classifications", "kind = 'check'"),
    ("Reference judge", "judgements", "judge = 'claude'"),
    ("Second judge, subsample and extension", "judgements", "judge = 'jev'"),
]


def _price(model: str | None) -> tuple[float, float] | None:
    return next((v for k, v in MODEL_PRICES.items() if model and (model == k or (k.endswith("-") and model.startswith(k)))), None)


def _model_usage(ctx: Ctx) -> dict:
    """Calls, tokens and estimated list-price cost per task and model, from the token counts stored with each call.
    Each table keeps the latest call per item, so a refreshed call replaces the one it repeats."""
    rows = []
    for task, table, where in _USAGE_TASKS:
        for r in ctx.conn.execute(
                f"SELECT model, COUNT(*) n, COALESCE(SUM(input_tokens), 0) i, COALESCE(SUM(output_tokens), 0) o FROM {table} "
                f"WHERE {where} AND model IS NOT NULL GROUP BY model ORDER BY n DESC"):
            price = _price(r["model"])
            rows.append({"task": task, "model": r["model"], "calls": int(r["n"]), "input_tokens": int(r["i"]), "output_tokens": int(r["o"]),
                         "price_in": price[0] if price else None, "price_out": price[1] if price else None,
                         "cost": (r["i"] * price[0] + r["o"] * price[1]) / 1e6 if price else None})
    return {"prices_as_of": "2026-11-14", "rows": rows, "calls": sum(r["calls"] for r in rows),
            "cost": sum(r["cost"] or 0 for r in rows), "unpriced": sorted({r["model"] for r in rows if r["cost"] is None})}


def export(ctx: Ctx, out_dir: Path | None = None) -> dict:
    out_dir = out_dir or PROJECT_ROOT / "site" / "src" / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    cutoff = ctx.cutoff
    posts, dets, cats = _rows(ctx)
    frame = Counter(r[0] for r in ctx.conn.execute("SELECT status FROM frame"))
    waves = [dict(r) for r in ctx.conn.execute("SELECT id, created_at, id_min, id_max, seed, n, note FROM waves ORDER BY id")]

    items = []
    for p in posts:
        pop = in_population(p, cutoff)
        d = dets.get(int(p["substack_post_id"]))
        oc = outcome(p, d) if pop else ("paywalled" if (p["post_date"] or "") >= cutoff and not is_public(p) else "not_eligible")
        cat = cats.get(int(p["publication_id"])) if p["publication_id"] is not None else None
        items.append({
            "id": int(p["substack_post_id"]), "title": p["title"], "url": p["canonical_url"], "date": p["post_date"],
            "month": (p["post_date"] or "")[:7] or None, "type": p["type"], "audience": p["audience"],
            "gated": 0 if p["audience"] == "everyone" else 1, "wordcount": p["wordcount"], "language": p["language"] or p["pub_language"],
            "reactions": p["reaction_count"], "comments": p["comment_count"], "restacks": p["restack_count"],
            "pub_id": p["publication_id"], "pub": p["pub_name"], "host": p["host"], "author": p["author_name"],
            "subs_magnitude": p["free_subscriber_magnitude"], "ranking_detail": p["ranking_detail"],
            "subs_tier": subs_tier(p["free_subscriber_magnitude"], p["ranking_detail_free"], p["profile_subscriber_count"]),
            "subs_count": p["profile_subscriber_count"],
            "category_llm": p["category_llm"], "category_llm_secondary": p["category_llm_secondary"], "category_llm_confidence": p["category_llm_confidence"],
            "bestseller_tier": p["profile_bestseller_tier"] if p["profile_bestseller_tier"] is not None else p["author_bestseller_tier"],
            "followers": p["profile_follower_count"],
            "category": (p["leaderboard_category_name"] if p["leaderboard_category_name"] and not p["leaderboard_category_name"].startswith("country:") else None) or (cat[0] if cat else None),
            "category_rank": cat[1] if cat else None,
            "pub_created": (p["created_at_substack"] or "")[:10] or None,
            "in_population": pop, "outcome": oc,
            "stored_flag": p["is_ai_generated_text"], "stored_disabled": p["is_ai_detection_disabled"],
            "fraction_ai": d["fraction_ai"] if d else None, "fraction_assisted": d["fraction_ai_assisted"] if d else None,
            "fraction_human": d["fraction_human"] if d else None, "band": band(d) if oc == "scanned" else None,
            "label": d["header"] if d else None, "has_disclosure": 1 if (d and d["disclosure_text"]) else 0,
        })
    pop = [i for i in items if i["in_population"]]
    since_cutoff = [i for i in items if (i["date"] or "") >= cutoff]
    scanned = [i for i in pop if i["outcome"] == "scanned"]
    bands = Counter(i["band"] for i in scanned)
    hist = Counter((min(int((i["fraction_ai"] or 0) * 10), 9), i["band"]) for i in scanned)
    stored = Counter((i["stored_flag"], i["band"]) for i in scanned)

    summary = {
        "generated_at": now(),
        "cutoff": cutoff,
        "waves": waves,
        "frame": {"drawn": sum(frame.values()), **{k: frame.get(k, 0) for k in ("pending", "published", "missing", "blocked", "error")}},
        "published": len(items),
        "population": len(pop),
        "since_cutoff": len(since_cutoff),
        "paywalled": sum(1 for i in since_cutoff if i["outcome"] == "paywalled"),
        "paywalled_by_audience": dict(Counter(i["audience"] for i in since_cutoff if i["outcome"] == "paywalled")),
        "population_rule": "Public posts (audience = everyone) dated at or after the cutoff instant. Paywalled and subscriber-only posts are out of scope.",
        "outcomes": {k: sum(1 for i in pop if i["outcome"] == k) for k in OUTCOMES},
        "outcome_shares": {k: _share(sum(1 for i in pop if i["outcome"] == k), len(pop)) for k in OUTCOMES},
        "scanned": len(scanned),
        "bands": {b: bands.get(b, 0) for b in BAND_ORDER},
        "band_labels": {b: BAND_LABELS[b] for b in BAND_ORDER},
        "band_shares": {b: _share(bands.get(b, 0), len(scanned)) for b in BAND_ORDER},
        "fully_ai": _share(bands.get("fully_ai", 0), len(scanned)),
        "any_ai": _share(sum(bands.get(b, 0) for b in ANY_AI_BANDS), len(scanned)),
        "fraction_ai_histogram": [{"bin": f"{k/10:.1f}-{(k+1)/10:.1f}", "lo": k / 10, "band": b, "count": hist.get((k, b), 0)} for k in range(10) for b in BAND_ORDER],
        "stored_flag_vs_band": [{"stored_flag": sf, "band": b, "count": c} for (sf, b), c in sorted(stored.items(), key=lambda kv: str(kv[0]))],
        "by_month": _breakdown(pop, "month"),
        "by_type": _breakdown(pop, "type"),
        "by_language": _breakdown(pop, "language", min_n=5),
        "by_subs_tier": sorted(_breakdown(pop, "subs_tier"), key=lambda o: SUBS_TIERS.index(o["group"]) if o["group"] in SUBS_TIERS else 99),
        "by_category": _breakdown(pop, "category", min_n=3),
        "by_category_llm": _breakdown(pop, "category_llm", min_n=3),
        "categories": _category_table(ctx, pop),
        "classifier": _classifier_report(ctx, pop),
        "by_bestseller_tier": _breakdown(pop, "bestseller_tier"),
        "disclosures": sum(i["has_disclosure"] for i in pop),
    }
    pubs: dict = {}
    for i in items:
        if i["pub_id"] is None:
            continue
        u = pubs.setdefault(i["pub_id"], {"id": i["pub_id"], "name": i["pub"], "host": i["host"], "author": i["author"], "subs_magnitude": i["subs_magnitude"], "subs_tier": i["subs_tier"], "subs_count": i["subs_count"],
                                          "category_llm": i["category_llm"], "category_llm_confidence": i["category_llm_confidence"],
                                          "ranking_detail": i["ranking_detail"], "bestseller_tier": i["bestseller_tier"], "followers": i["followers"],
                                          "category": i["category"], "created": i["pub_created"], "posts": 0, "scanned": 0, "fully_ai": 0, "any_ai": 0})
        u["posts"] += 1
        if i["outcome"] == "scanned":
            u["scanned"] += 1
            u["fully_ai"] += i["band"] == "fully_ai"
            u["any_ai"] += i["band"] in ANY_AI_BANDS
    # Posting frequency before and after the cutoff, from the archive crawl (stage 3).
    window_days = int(ctx.settings.get("archive", "window_days", default=105))
    now_s = now()
    arch: dict = defaultdict(list)
    flagged_after: dict = defaultdict(int)
    for r in ctx.conn.execute("SELECT publication_id, post_date, is_ai_generated_text, wordcount, reaction_count, comment_count FROM archive_posts WHERE type IN ('newsletter', 'podcast', 'video', 'thread')"):
        arch[int(r[0])].append({"date": r[1], "wordcount": r[3], "reactions": r[4], "comments": r[5]})
        if r[1] and r[1] >= cutoff and r[2] == 1:
            flagged_after[int(r[0])] += 1
    crawled = {int(r[0]): dict(r) for r in ctx.conn.execute("SELECT substack_id, archive_reached_start, archive_error FROM publications WHERE archive_fetched_at IS NOT NULL")}
    freq_rows = []
    for pid, u in pubs.items():
        if pid not in crawled:
            u.update({"freq": None})
            continue
        f = window_stats(arch.get(pid, []), cutoff, window_days, now_s)
        f["complete"] = bool(crawled[pid]["archive_reached_start"]) and not crawled[pid]["archive_error"]
        f["flagged_after"] = flagged_after.get(pid, 0)
        u["freq"] = f
        if f["complete"]:
            # Publications enter the sample through a post drawn at random from the after-window, so a publication
            # with k posts after the cutoff is k times as likely to appear as one with a single post. Weighting each
            # publication by 1/k (its count of eligible archive posts after the cutoff) undoes that length bias and gives
            # estimates for "publications that posted at least once after the cutoff". The raw medians are kept too.
            freq_rows.append({"pub_id": pid, "subs_tier": u["subs_tier"], "scanned": u["scanned"], "any_ai": u["any_ai"], "fully_ai": u["fully_ai"],
                              "weight": 1 / max(f["after"], 1), **f})
    def _med(xs):
        xs = sorted(x for x in xs if x is not None)
        return xs[len(xs) // 2] if xs else None
    def _wmed(pairs):
        pairs = sorted((x, w) for x, w in pairs if x is not None)
        total = sum(w for _, w in pairs)
        acc = 0.0
        for x, w in pairs:
            acc += w
            if acc >= total / 2:
                return x
        return None
    def _wmean(pairs):
        pairs = [(x, w) for x, w in pairs if x is not None]
        total = sum(w for _, w in pairs)
        return (sum(x * w for x, w in pairs) / total) if total else None
    def _freq_summary(rows):
        return {"publications": len(rows), "median_rate_before": _med([r["rate_before"] for r in rows]), "median_rate_after": _med([r["rate_after"] for r in rows]),
                "mean_rate_before": (sum(r["rate_before"] for r in rows) / len(rows)) if rows else None,
                "mean_rate_after": (sum(r["rate_after"] for r in rows) / len(rows)) if rows else None,
                "median_log_ratio": _med([r["log_ratio"] for r in rows]),
                "weighted_mean_rate_before": _wmean([(r["rate_before"], r["weight"]) for r in rows]),
                "weighted_mean_rate_after": _wmean([(r["rate_after"], r["weight"]) for r in rows]),
                "weighted_median_log_ratio": _wmed([(r["log_ratio"], r["weight"]) for r in rows]),
                "weighted_share_started": _wmean([(1.0 if (r["before"] == 0 and r["after"] > 0) else 0.0, r["weight"]) for r in rows]),
                "weighted_share_up": _wmean([(1.0 if r["rate_after"] > r["rate_before"] else 0.0, r["weight"]) for r in rows]),
                "stopped": sum(1 for r in rows if r["before"] > 0 and r["after"] == 0), "started": sum(1 for r in rows if r["before"] == 0 and r["after"] > 0),
                **{f"median_{k}_{w}": _med([r.get(f"median_{k}_{w}") for r in rows]) for k in ("wordcount", "reactions", "comments") for w in ("before", "after")},
                "up": sum(1 for r in rows if r["rate_after"] > r["rate_before"]), "down": sum(1 for r in rows if r["rate_after"] < r["rate_before"])}
    summary["frequency"] = {
        "window_days": window_days, "all": _freq_summary(freq_rows),
        "by_any_ai": {"with_ai_detected": _freq_summary([r for r in freq_rows if r["any_ai"] > 0]), "none_detected": _freq_summary([r for r in freq_rows if r["scanned"] > 0 and r["any_ai"] == 0])},
        "by_subs_tier": {t: _freq_summary([r for r in freq_rows if r["subs_tier"] == t]) for t in SUBS_TIERS},
        # Publications that already posted in the before-window: the only ones for which "faster or slower" is a question.
        "existing": {"all": _freq_summary([r for r in freq_rows if r["before"] > 0]),
                     "with_ai_detected": _freq_summary([r for r in freq_rows if r["before"] > 0 and r["any_ai"] > 0]),
                     "none_detected": _freq_summary([r for r in freq_rows if r["before"] > 0 and r["scanned"] > 0 and r["any_ai"] == 0])},
        "selection_note": "Publications are reached through a random post from the after-window, so inclusion is proportional to posts after the cutoff; weighted_* figures use 1/(posts after) weights and describe publications that posted at least once after the cutoff. Publications that stopped posting before the cutoff cannot appear.",
        "log_ratio_histogram": [{"lo": lo / 2, "count": sum(1 for r in freq_rows if r["log_ratio"] is not None and lo / 2 <= r["log_ratio"] < (lo + 1) / 2)} for lo in range(-8, 8)],
    }
    runs = [dict(r) for r in ctx.conn.execute("SELECT id, stage, started_at, finished_at, status, counts_json FROM runs ORDER BY id")]
    for r in runs:
        r["counts"] = json.loads(r.pop("counts_json") or "{}")
    methods = {
        "settings": ctx.settings.raw,
        "config_hash": ctx.settings.config_hash(),
        "runs": runs,
        "requests": dict(Counter(r[0] for r in ctx.conn.execute("SELECT status FROM fetch_log"))),
        "request_total": ctx.conn.execute("SELECT COUNT(*) FROM fetch_log").fetchone()[0],
        "model_usage": _model_usage(ctx),
    }
    from .compare import build as build_comparisons
    # posts.json and publications.json (per-post and per-publication records with titles, names and links) were
    # dropped on 2026-11-13: the published study is anonymous, and the pages that used them are gone.
    files = {"summary.json": summary, "methods.json": methods, "comparisons.json": build_comparisons(ctx)}
    for name, obj in files.items():
        (out_dir / name).write_text(json.dumps(obj, ensure_ascii=False, indent=0, default=str))
        log.info("wrote %s", out_dir / name)
    return summary

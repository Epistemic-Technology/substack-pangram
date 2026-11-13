"""Comparisons between detection populations: descriptive statistics, rank tests, effect sizes, and the
multiple-comparisons bookkeeping, written to site/src/data/comparisons.json by the export stage.

Methods are described for a general reader in docs/statistics-primer.md. In brief: medians with bootstrap
intervals; Kruskal-Wallis as a gate, then pairwise Mann-Whitney U with Cliff's delta and a bootstrap interval;
chi-square with Cramér's V for categorical variables; four pre-registered primary tests at 0.05; everything
else Benjamini-Hochberg at 0.05 with 'borderline' for raw < 0.05 but adjusted >= 0.05.
"""
from __future__ import annotations

import json
import logging
import math
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

import numpy as np
from scipy import stats

from .context import Ctx
from .judge import QUESTIONS, agreement as judge_agreement, population_of
from .scope import band

log = logging.getLogger(__name__)

POPS = ["human", "mixed", "ai"]
POP_LABELS = {"human": "Fully human", "mixed": "Mixed", "ai": "Fully AI"}
BUCKETS = ["never", "sometimes", "always"]
BUCKET_LABELS = {"never": "Never flagged", "sometimes": "Sometimes flagged", "always": "Always flagged"}
SCAN_BUCKETS = ["never_ai", "partial", "always_ai"]
SCAN_LABELS = {"never_ai": "Never any AI", "partial": "Partly AI", "always_ai": "Always fully AI"}
ALPHA = 0.05
B_MEDIAN = 1000
B_DELTA = 300
ENGAGEMENT_MIN_AGE_DAYS = 14
TEXT_MIN_WORDS = 200
STRATA_MIN = 20           # posts per group a category needs to count as a stratum of its own
CATEGORY_MIN_POSTS = 30   # posts a category needs to appear in the share-by-category table and test

# Pre-registered primary tests (variable key, level). Reported at ALPHA uncorrected; everything else is BH.
PRIMARY = {("wordcount", "post"), ("reactions", "post"), ("rate_after", "publication"), ("subscribers", "publication")}

POST_VARS: list[dict[str, Any]] = [
    {"key": "wordcount", "label": "Word count", "scope": "all", "log": True},
    {"key": "reactions", "label": "Reactions per post", "scope": "engagement", "log": True},
    {"key": "comments", "label": "Comments per post", "scope": "engagement", "log": True},
    {"key": "restacks", "label": "Restacks per post", "scope": "engagement", "log": True},
    {"key": "reactions_per_k_subs", "label": "Reactions per 1,000 subscribers", "scope": "engagement_subs", "log": True},
    {"key": "mean_sentence_words", "label": "Mean sentence length (words)", "scope": "text"},
    {"key": "cv_sentence_words", "label": "Sentence-length variation (CV)", "scope": "text"},
    {"key": "mean_paragraph_words", "label": "Mean paragraph length (words)", "scope": "text"},
    {"key": "share_one_sentence_paragraphs", "label": "Share of one-sentence paragraphs", "scope": "text"},
    {"key": "em_dash_per_k", "label": "Em-dashes per 1,000 words", "scope": "text"},
    {"key": "colon_per_k", "label": "Colons per 1,000 words", "scope": "text"},
    {"key": "semicolon_per_k", "label": "Semicolons per 1,000 words", "scope": "text"},
    {"key": "question_per_k", "label": "Question marks per 1,000 words", "scope": "text"},
    {"key": "exclamation_per_k", "label": "Exclamation marks per 1,000 words", "scope": "text"},
    {"key": "parenthesis_per_k", "label": "Parentheses per 1,000 words", "scope": "text"},
    {"key": "numeral_per_k", "label": "Numerals per 1,000 words", "scope": "text"},
    {"key": "bullets_per_k", "label": "List items per 1,000 words", "scope": "text"},
    {"key": "headings_per_k", "label": "Headings per 1,000 words", "scope": "text"},
    {"key": "bold_per_k", "label": "Bold spans per 1,000 words", "scope": "text"},
    {"key": "italic_per_k", "label": "Italic spans per 1,000 words", "scope": "text"},
    {"key": "links_per_k", "label": "Links per 1,000 words", "scope": "text"},
    {"key": "blockquotes_per_k", "label": "Block quotes per 1,000 words", "scope": "text"},
    {"key": "emoji_per_k", "label": "Emoji per 1,000 words", "scope": "text"},
    {"key": "tells_per_k", "label": "Listed 'AI tell' words per 1,000 words", "scope": "text"},
    {"key": "mattr", "label": "Vocabulary diversity (MATTR)", "scope": "text"},
    {"key": "contractions_per_k", "label": "Contractions per 1,000 words", "scope": "text"},
    {"key": "first_person_per_k", "label": "First-person pronouns per 1,000 words", "scope": "text"},
    {"key": "second_person_per_k", "label": "Second-person pronouns per 1,000 words", "scope": "text"},
    {"key": "conj_start_per_k", "label": "Sentences starting And/But/So per 1,000 words", "scope": "text"},
    {"key": "title_words", "label": "Title length (words)", "scope": "titles"},
]
POST_CATS: list[dict[str, Any]] = [
    {"key": "title_colon", "label": "Title contains a colon", "scope": "titles", "cats": ["no", "yes"]},
    {"key": "title_number", "label": "Title contains a number", "scope": "titles", "cats": ["no", "yes"]},
    {"key": "title_question", "label": "Title is a question", "scope": "titles", "cats": ["no", "yes"]},
    {"key": "audience", "label": "Paywall", "scope": "all", "cats": ["everyone", "only_paid", "founding"]},
]
PUB_VARS: list[dict[str, Any]] = [
    {"key": "rate_after", "label": "Posts per week after the cutoff", "log": True},
    {"key": "rate_before", "label": "Posts per week before the cutoff", "scope": "existing", "log": True},
    {"key": "log_ratio", "label": "Log ratio of posting rate, after / before", "scope": "existing"},
    {"key": "subscribers", "label": "Subscribers", "scope": "subs", "log": True},
    {"key": "median_reactions", "label": "Median reactions per post", "log": True},
    {"key": "reactions_per_k_subs", "label": "Median reactions per 1,000 subscribers", "scope": "subs", "log": True},
    {"key": "age_days", "label": "Publication age at the cutoff (days)", "log": True},
    {"key": "paid_share", "label": "Share of posts paywalled"},
]


# ----------------------------------------------------------------------------------------------- statistics

def _clean(xs) -> np.ndarray:
    a = np.asarray([x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))], dtype=float)
    return a


def _quantiles(a: np.ndarray, k: int = 50) -> list[float] | None:
    if a.size == 0:
        return None
    return [float(x) for x in np.quantile(a, np.linspace(0, 1, k + 1))]


def _median_ci(a: np.ndarray, rng: np.random.Generator, w: np.ndarray | None = None) -> dict[str, Any]:
    if a.size == 0:
        return {"n": 0}
    out: dict[str, Any] = {"n": int(a.size), "median": float(np.median(a)), "q1": float(np.quantile(a, 0.25)), "q3": float(np.quantile(a, 0.75)), "mean": float(a.mean())}
    if a.size >= 5:
        idx = rng.integers(0, a.size, size=(B_MEDIAN, a.size))
        meds = np.median(a[idx], axis=1)
        out["ci"] = [float(np.quantile(meds, 0.025)), float(np.quantile(meds, 0.975))]
    if w is not None and w.size == a.size and a.size:
        out["weighted_median"] = _wmedian(a, w)
        if a.size >= 5:
            idx = rng.integers(0, a.size, size=(B_MEDIAN, a.size))
            wm = np.array([_wmedian(a[i], w[i]) for i in idx])
            out["weighted_ci"] = [float(np.quantile(wm, 0.025)), float(np.quantile(wm, 0.975))]
    return out


def _wmedian(a: np.ndarray, w: np.ndarray) -> float:
    o = np.argsort(a)
    cw = np.cumsum(w[o])
    return float(a[o][np.searchsorted(cw, cw[-1] / 2)])


def cliffs_delta(a: np.ndarray, b: np.ndarray) -> float:
    """Share of (a, b) pairs with a > b minus share with a < b, from the Mann-Whitney U statistic."""
    if a.size == 0 or b.size == 0:
        return float("nan")
    u = stats.mannwhitneyu(a, b, alternative="two-sided").statistic
    return float(2 * u / (a.size * b.size) - 1)


def _pairwise(a: np.ndarray, b: np.ndarray, rng: np.random.Generator) -> dict[str, Any]:
    if a.size < 3 or b.size < 3:
        return {"n_a": int(a.size), "n_b": int(b.size)}
    res = stats.mannwhitneyu(a, b, alternative="two-sided")
    delta = float(2 * res.statistic / (a.size * b.size) - 1)
    ds = []
    for _ in range(B_DELTA):
        ds.append(cliffs_delta(a[rng.integers(0, a.size, a.size)], b[rng.integers(0, b.size, b.size)]))
    ds = np.array(ds)
    return {"n_a": int(a.size), "n_b": int(b.size), "p": float(res.pvalue), "delta": delta,
            "delta_ci": [float(np.quantile(ds, 0.025)), float(np.quantile(ds, 0.975))],
            "prob_a_gt_b": (delta + 1) / 2}


def stratified_delta(by_stratum: dict[str, tuple[np.ndarray, np.ndarray]], rng: np.random.Generator, min_n: int = 5) -> dict[str, Any]:
    """Cliff's delta over within-stratum pairs only: each stratum's delta weighted by its number of (a, b) pairs.
    Comparing posts only with posts on the same topic removes the part of the overall delta that comes from the
    two groups having different topic mixes. Bootstrap resamples within each stratum."""
    strata = {k: (a, b) for k, (a, b) in by_stratum.items() if a.size >= min_n and b.size >= min_n}
    if not strata:
        return {"n_strata": 0}
    w = {k: a.size * b.size for k, (a, b) in strata.items()}
    tot = sum(w.values())
    delta = sum(w[k] * cliffs_delta(a, b) for k, (a, b) in strata.items()) / tot
    ds = []
    for _ in range(B_DELTA):
        acc = 0.0
        for k, (a, b) in strata.items():
            acc += w[k] * cliffs_delta(a[rng.integers(0, a.size, a.size)], b[rng.integers(0, b.size, b.size)])
        ds.append(acc / tot)
    ds = np.array(ds)
    n_a, n_b = sum(a.size for a, _ in strata.values()), sum(b.size for _, b in strata.values())
    return {"n_strata": len(strata), "n_a": int(n_a), "n_b": int(n_b), "delta": float(delta),
            "delta_ci": [float(np.quantile(ds, 0.025)), float(np.quantile(ds, 0.975))], "prob_a_gt_b": (delta + 1) / 2}


def per_stratum(by_stratum: dict[str, tuple[np.ndarray, np.ndarray]], rng: np.random.Generator, min_n: int) -> list[dict[str, Any]]:
    out = []
    for k, (a, b) in by_stratum.items():
        if a.size >= min_n and b.size >= min_n:
            pw = _pairwise(a, b, rng)
            pw["stratum"] = k
            out.append(pw)
    out.sort(key=lambda d: -(d["n_a"] + d["n_b"]))
    return out


def numeric_block(values: dict[str, list[float]], groups: list[str], rng: np.random.Generator, weights: dict[str, list[float]] | None = None) -> dict[str, Any]:
    arrays = {g: _clean(values.get(g, [])) for g in groups}
    warr = {g: _clean(weights.get(g, [])) for g in groups} if weights else {}
    out: dict[str, Any] = {
        "summary": {g: _median_ci(arrays[g], rng, warr.get(g) if weights else None) for g in groups},
        "quantiles": {g: _quantiles(arrays[g]) for g in groups},
    }
    present = [g for g in groups if arrays[g].size >= 3]
    if len(present) >= 3:
        out["kw_p"] = float(stats.kruskal(*[arrays[g] for g in present]).pvalue)
    elif len(present) == 2:
        out["kw_p"] = float(stats.mannwhitneyu(arrays[present[0]], arrays[present[1]], alternative="two-sided").pvalue)
    pairs = []
    for i, g1 in enumerate(groups):
        for g2 in groups[i + 1:]:
            pw = _pairwise(arrays[g1], arrays[g2], rng)
            pw.update({"a": g1, "b": g2})
            pairs.append(pw)
    out["pairwise"] = pairs
    return out


def categorical_block(table: dict[str, dict[str, int]], groups: list[str], cats: list[str]) -> dict[str, Any]:
    m = np.array([[table.get(g, {}).get(c, 0) for c in cats] for g in groups], dtype=float)
    keep_rows = m.sum(axis=1) > 0
    keep_cols = m.sum(axis=0) > 0
    m2 = m[keep_rows][:, keep_cols]
    out: dict[str, Any] = {"table": {g: {c: int(table.get(g, {}).get(c, 0)) for c in cats} for g in groups},
                           "shares": {g: {c: (table.get(g, {}).get(c, 0) / max(sum(table.get(g, {}).values()), 1)) for c in cats} for g in groups}}
    if m2.shape[0] >= 2 and m2.shape[1] >= 2 and m2.sum() > 0:
        chi2, p, dof, expected = stats.chi2_contingency(m2)
        n = m2.sum()
        k = min(m2.shape) - 1
        out.update({"p": float(p), "cramers_v": float(math.sqrt(chi2 / (n * k))) if k > 0 else None, "min_expected": float(expected.min()),
                    "test": "chi2"})
        if m2.shape == (2, 2) and expected.min() < 5:
            out["p"] = float(stats.fisher_exact(m2.astype(int))[1])
            out["test"] = "fisher"
    return out


def benjamini_hochberg(ps: list[float]) -> list[float]:
    m = len(ps)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: ps[i])
    adj = [0.0] * m
    running = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        running = min(running, ps[i] * m / rank)
        adj[i] = min(running, 1.0)
    return adj


def status_of(p: float | None, p_adj: float | None, primary: bool, ci: list[float] | None = None) -> str:
    if p is None:
        return "untested"
    if primary:
        return "significant" if p < ALPHA else "none"
    if p_adj is not None and p_adj < ALPHA and (ci is None or not (ci[0] <= 0 <= ci[1])):
        return "discovery"
    if p < ALPHA:
        return "borderline"
    return "none"


# ----------------------------------------------------------------------------------------------- datasets

def _post_rows(ctx: Ctx, version: str) -> list[dict[str, Any]]:
    rows = ctx.conn.execute("""
        SELECT p.substack_post_id, p.publication_id, p.post_date, p.type, p.audience, p.wordcount, p.title,
               COALESCE(NULLIF(p.language, ''), NULLIF(u.language, ''), 'en') AS language,
               u.profile_subscriber_count AS subscribers,
               d.type AS d_type, d.header, d.fraction_ai, d.fraction_ai_assisted, d.fraction_human,
               b.fetched_at AS body_fetched_at, b.truncated, b.reaction_count AS b_reactions, b.comment_count AS b_comments, b.restack_count AS b_restacks, b.body_words,
               k.category_name AS category, k.confidence AS category_confidence,
               f.*
        FROM posts p JOIN frame fr ON fr.post_id=p.substack_post_id
        JOIN detections d ON d.substack_post_id=p.substack_post_id AND d.type='success'
        LEFT JOIN publications u ON u.substack_id=p.publication_id
        LEFT JOIN classifications k ON k.publication_id=p.publication_id AND k.kind='sample' AND k.error IS NULL
        LEFT JOIN post_bodies b ON b.substack_post_id=p.substack_post_id AND b.error IS NULL
        LEFT JOIN post_features f ON f.substack_post_id=p.substack_post_id AND f.version=?
        WHERE p.post_date >= ?""", (version, ctx.cutoff)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["population"] = population_of({"type": d["d_type"], "header": d["header"], "fraction_ai": d["fraction_ai"], "fraction_ai_assisted": d["fraction_ai_assisted"], "fraction_human": d["fraction_human"]})
        if d["population"] is None:
            continue
        d["english"] = d["language"] == "en"
        d["has_text"] = d.get("words") is not None and d["truncated"] == 0 and d["english"] and (d.get("words") or 0) >= TEXT_MIN_WORDS
        age_ok = False
        if d["body_fetched_at"] and d["post_date"]:
            try:
                fetched = datetime.fromisoformat(d["body_fetched_at"].replace("Z", "+00:00"))
                posted = datetime.fromisoformat(d["post_date"].replace("Z", "+00:00"))
                age_ok = fetched - posted >= timedelta(days=ENGAGEMENT_MIN_AGE_DAYS)
            except ValueError:
                age_ok = False
        d["engagement_ok"] = age_ok and d["b_reactions"] is not None
        d["reactions"], d["comments"], d["restacks"] = d["b_reactions"], d["b_comments"], d["b_restacks"]
        d["reactions_per_k_subs"] = (1000 * d["b_reactions"] / d["subscribers"]) if (d["engagement_ok"] and d["subscribers"]) else None
        out.append(d)
    return out


def _in_scope(d: dict[str, Any], scope: str) -> bool:
    return {"all": True, "engagement": d["engagement_ok"], "engagement_subs": d["engagement_ok"] and bool(d["subscribers"]),
            "text": d["has_text"], "titles": d["english"]}[scope]


def _pub_rows(ctx: Ctx) -> list[dict[str, Any]]:
    cutoff = datetime.fromisoformat(ctx.cutoff.replace("Z", "+00:00"))
    window = int(ctx.settings.get("archive", "window_days", default=105))
    start = cutoff - timedelta(days=window)
    latest = ctx.conn.execute("SELECT MAX(post_date) FROM posts WHERE post_date >= ?", (ctx.cutoff,)).fetchone()[0]
    end = min(datetime.fromisoformat(latest.replace("Z", "+00:00")), cutoff + timedelta(days=window)) if latest else cutoff + timedelta(days=window)
    after_days = max((end - cutoff).days, 1)
    cutoff_s, start_s, end_s = ctx.cutoff, start.strftime("%Y-%m-%dT%H:%M:%S.000Z"), end.strftime("%Y-%m-%dT%H:%M:%S.999Z")
    pubs = ctx.conn.execute("""
        SELECT u.substack_id, u.profile_subscriber_count AS subscribers, u.created_at_substack, u.archive_fetched_at
        FROM publications u WHERE u.archive_fetched_at IS NOT NULL AND u.archive_error IS NULL
          AND u.substack_id IN (SELECT DISTINCT publication_id FROM posts p JOIN detections d ON d.substack_post_id=p.substack_post_id AND d.type='success' WHERE p.post_date >= ?)""", (ctx.cutoff,)).fetchall()
    arch = defaultdict(list)
    for r in ctx.conn.execute("SELECT publication_id, post_date, audience, reaction_count, is_ai_generated_text, is_ai_detection_disabled FROM archive_posts WHERE post_date >= ?", (start_s,)):
        arch[int(r[0])].append(r)
    # Fraction-level labels per publication: the sampled post(s) plus the extra scans.
    labels = defaultdict(list)
    for r in ctx.conn.execute("""SELECT p.publication_id, d.type, d.header, d.fraction_ai, d.fraction_ai_assisted, d.fraction_human FROM detections d
                                 JOIN posts p ON p.substack_post_id=d.substack_post_id WHERE d.type='success' AND p.post_date >= ?""", (ctx.cutoff,)):
        labels[int(r[0])].append(band(dict(r)))
    for r in ctx.conn.execute("""SELECT x.publication_id, d.type, d.header, d.fraction_ai, d.fraction_ai_assisted, d.fraction_human FROM extra_detections d
                                 JOIN extra_scans x ON x.post_id=d.substack_post_id WHERE d.type='success'"""):
        labels[int(r[0])].append(band(dict(r)))
    out = []
    for pr in pubs:
        sid = int(pr["substack_id"])
        posts = arch.get(sid, [])
        after = [p for p in posts if cutoff_s <= p[1] <= end_s]
        before = [p for p in posts if start_s <= p[1] < cutoff_s]
        d: dict[str, Any] = {"publication_id": sid, "subscribers": pr["subscribers"], "after": len(after), "before": len(before),
                             "rate_after": 7 * len(after) / after_days, "rate_before": 7 * len(before) / window, "weight": 1 / max(len(after), 1)}
        d["log_ratio"] = math.log(d["rate_after"] / d["rate_before"]) if (len(after) and len(before)) else None
        reacts = [p[3] for p in after if p[3] is not None]
        d["median_reactions"] = float(np.median(reacts)) if reacts else None
        d["reactions_per_k_subs"] = (1000 * d["median_reactions"] / pr["subscribers"]) if (d["median_reactions"] is not None and pr["subscribers"]) else None
        d["paid_share"] = (sum(1 for p in after if p[2] and p[2] != "everyone") / len(after)) if after else None
        try:
            created = datetime.fromisoformat(pr["created_at_substack"].replace("Z", "+00:00"))
            d["age_days"] = max((cutoff - created).days, 0)
        except (TypeError, ValueError):
            d["age_days"] = None
        known = [p[4] for p in after if p[4] is not None]
        d["flag_known"] = len(known)
        d["flag_true"] = sum(1 for x in known if x)
        if len(known) >= 5 and len(known) == len(after):
            d["bucket_flag"] = "never" if d["flag_true"] == 0 else "always" if d["flag_true"] == len(known) else "sometimes"
        else:
            d["bucket_flag"] = None
        labs = [x for x in labels.get(sid, []) if x]
        d["labelled"] = len(labs)
        if len(labs) >= 3:
            d["bucket_scan"] = "never_ai" if all(x == "fully_human" for x in labs) else "always_ai" if all(x == "fully_ai" for x in labs) else "partial"
        else:
            d["bucket_scan"] = None
        out.append(d)
    return out


# ----------------------------------------------------------------------------------------------- build

def _no_nan(obj: Any) -> Any:
    """NaN (from a test on constant data) is not JSON; it becomes null."""
    if isinstance(obj, float):
        return None if math.isnan(obj) else obj
    if isinstance(obj, dict):
        return {k: _no_nan(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_no_nan(v) for v in obj]
    return obj


def build(ctx: Ctx) -> dict[str, Any]:
    return _no_nan(_build(ctx))


def _build(ctx: Ctx) -> dict[str, Any]:
    rng = np.random.default_rng(20261112)
    version = str(ctx.settings.get("features", "version", default="1"))
    posts = _post_rows(ctx, version)
    pubs = _pub_rows(ctx)
    family: list[tuple[dict[str, Any], str]] = []   # (pairwise/categorical dict, key) for BH

    # --- post level
    post_vars = []
    for v in POST_VARS:
        rows = [d for d in posts if _in_scope(d, v["scope"]) and d.get(v["key"]) is not None]
        values = {g: [d[v["key"]] for d in rows if d["population"] == g] for g in POPS}
        blk = numeric_block(values, POPS, rng)
        blk.update({k: v[k] for k in v})
        blk["primary"] = (v["key"], "post") in PRIMARY
        for pw in blk["pairwise"]:
            if "p" in pw and not blk["primary"]:
                family.append((pw, v["key"]))
        # Holding topic fixed: human vs AI within each publication category (exploratory, outside the family).
        by_cat: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        for cat in sorted({d["category"] for d in rows if d["category"]}):
            by_cat[cat] = (_clean([d[v["key"]] for d in rows if d["category"] == cat and d["population"] == "human"]),
                           _clean([d[v["key"]] for d in rows if d["category"] == cat and d["population"] == "ai"]))
        blk["stratified"] = stratified_delta(by_cat, rng)
        blk["per_category"] = per_stratum(by_cat, rng, STRATA_MIN)
        post_vars.append(blk)
    post_cats = []
    for c in POST_CATS:
        rows = [d for d in posts if _in_scope(d, c["scope"]) and d.get(c["key"]) is not None]
        table: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for d in rows:
            val = d[c["key"]]
            cat = ("yes" if val else "no") if c["cats"] == ["no", "yes"] else str(val)
            table[d["population"]][cat] += 1
        blk = categorical_block(table, POPS, c["cats"])
        blk.update({k: c[k] for k in c})
        blk["primary"] = False
        if "p" in blk:
            family.append((blk, c["key"]))
        post_cats.append(blk)

    # --- judged features
    jrows = ctx.conn.execute("""SELECT j.*, s.population FROM judgements j JOIN judge_sample s ON s.post_id=j.post_id WHERE j.judge='claude' AND j.error IS NULL""").fetchall()
    judged = []
    for q, opts in QUESTIONS.items():
        table = defaultdict(lambda: defaultdict(int))
        for r in jrows:
            table[r["population"]][r[q]] += 1
        blk = categorical_block(table, POPS, opts)
        blk.update({"key": q, "label": q.replace("_", " ").capitalize(), "cats": opts, "scope": "judged", "primary": False})
        if "p" in blk:
            family.append((blk, q))
        judged.append(blk)
    judge_n = {g: sum(1 for r in jrows if r["population"] == g) for g in POPS}

    # Second judge: agreement with the reference on the shared subsample, then the questions it reproduces well
    # enough extended to every eligible post. Those tests repeat pre-registered questions on a larger set, so they
    # are reported uncorrected and outside the family, as exploratory.
    jev_cfg = (ctx.settings.get("judge", "jev", default={}) or {})
    min_agree = float(jev_cfg.get("min_agreement", 0.85))
    agree = judge_agreement(ctx.conn, "claude", "jev")
    pop_of = {d["substack_post_id"]: d["population"] for d in posts}
    erows = ctx.conn.execute("SELECT * FROM judgements WHERE judge='jev' AND error IS NULL").fetchall()
    extended = []
    for q, opts in QUESTIONS.items():
        a = agree.get(q, {})
        if not a.get("n") or a["agreement"] is None or a["agreement"] < min_agree:
            continue
        table = defaultdict(lambda: defaultdict(int))
        for r in erows:
            pop = pop_of.get(r["post_id"])
            if pop:
                table[pop][r[q]] += 1
        blk = categorical_block(table, POPS, opts)
        blk.update({"key": q, "label": q.replace("_", " ").capitalize(), "cats": opts, "scope": "judged_extended", "primary": False,
                    "agreement": a["agreement"], "kappa": a["kappa"], "status": "exploratory" if "p" in blk else "untested"})
        extended.append(blk)
    extended_n = {g: sum(1 for r in erows if pop_of.get(r["post_id"]) == g) for g in POPS}

    # --- topic: AI share by publication category (post level, uniform sampling so shares need no weights)
    from .scope import wilson
    cat_rows = [d for d in posts if d["category"]]
    cats_all = sorted({d["category"] for d in cat_rows})
    topic_cats = []
    for cat in cats_all:
        ds = [d for d in cat_rows if d["category"] == cat]
        n = len(ds)
        k_ai = sum(1 for d in ds if d["population"] == "ai")
        k_any = sum(1 for d in ds if d["population"] != "human")
        lo_ai, hi_ai = wilson(k_ai, n)
        lo_any, hi_any = wilson(k_any, n)
        topic_cats.append({"category": cat, "n": n, "fully_ai": k_ai, "any_ai": k_any, "share_fully_ai": k_ai / n, "ci_fully_ai": [lo_ai, hi_ai],
                           "share_any_ai": k_any / n, "ci_any_ai": [lo_any, hi_any], "publications": len({d["publication_id"] for d in ds}),
                           "mean_confidence": float(np.mean([d["category_confidence"] or 0 for d in ds]))})
    big = [c for c in topic_cats if c["n"] >= CATEGORY_MIN_POSTS]
    topic_test: dict[str, Any] = {}
    if len(big) >= 2:
        m = np.array([[c["n"] - c["any_ai"], c["any_ai"] - c["fully_ai"], c["fully_ai"]] for c in big], dtype=float)
        chi2, pval, _, _ = stats.chi2_contingency(m)
        topic_test = {"chi2": float(chi2), "p": float(pval), "cramers_v": float(math.sqrt(chi2 / (m.sum() * (min(m.shape) - 1)))), "categories": len(big), "status": "exploratory"}
    topic = {"categories": topic_cats, "test": topic_test, "min_posts": CATEGORY_MIN_POSTS, "strata_min": STRATA_MIN,
             "coverage": len(cat_rows) / max(len(posts), 1), "posts_with_category": len(cat_rows),
             "classifier_note": "Categories are the classifier's (claude-opus-5-5 at low effort), 64% exact / 81% top-two agreement with Substack's leaderboard placement on a blind check."}

    # --- publication level, both bucketings
    def pub_level(bucket_key: str, groups: list[str]) -> dict[str, Any]:
        rows_all = [d for d in pubs if d.get(bucket_key)]
        out_vars = []
        for v in PUB_VARS:
            scope = v.get("scope", "all")
            rows = [d for d in rows_all if d.get(v["key"]) is not None and (scope != "existing" or d["before"] > 0) and (scope != "subs" or d["subscribers"])]
            values = {g: [d[v["key"]] for d in rows if d[bucket_key] == g] for g in groups}
            weights = {g: [d["weight"] for d in rows if d[bucket_key] == g] for g in groups}
            blk = numeric_block(values, groups, rng, weights)
            blk.update({k: v[k] for k in v})
            blk["primary"] = (v["key"], "publication") in PRIMARY and bucket_key == "bucket_flag"
            for pw in blk["pairwise"]:
                if "p" in pw and not blk["primary"] and bucket_key == "bucket_flag":
                    family.append((pw, f"{bucket_key}:{v['key']}"))
            out_vars.append(blk)
        counts = {g: sum(1 for d in rows_all if d[bucket_key] == g) for g in groups}
        wsum = {g: float(sum(d["weight"] for d in rows_all if d[bucket_key] == g)) for g in groups}
        return {"groups": groups, "counts": counts, "weighted_shares": {g: wsum[g] / max(sum(wsum.values()), 1e-9) for g in groups}, "variables": out_vars,
                "eligible": len(rows_all), "all_publications": len(pubs)}

    pub_flag = pub_level("bucket_flag", BUCKETS)
    pub_scan = pub_level("bucket_scan", SCAN_BUCKETS)

    # --- BH over the secondary family
    ps = [blk["p"] for blk, _ in family]
    adj = benjamini_hochberg(ps)
    for (blk, _), a in zip(family, adj):
        blk["p_adj"] = a
    def finalize(blocks: list[dict[str, Any]]) -> None:
        for blk in blocks:
            if "pairwise" in blk:
                for pw in blk["pairwise"]:
                    pw["status"] = status_of(pw.get("p"), pw.get("p_adj"), blk["primary"], pw.get("delta_ci"))
            else:
                blk["status"] = status_of(blk.get("p"), blk.get("p_adj"), blk["primary"])
    for blocks in (post_vars, post_cats, judged, pub_flag["variables"], pub_scan["variables"]):
        finalize(blocks)
    statuses = [pw["status"] for blk in post_vars + pub_flag["variables"] for pw in blk["pairwise"] if not blk["primary"]] + [b["status"] for b in post_cats + judged]

    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "definitions": {
            "populations": POP_LABELS, "buckets_flag": BUCKET_LABELS, "buckets_scan": SCAN_LABELS,
            "population_rule": "human = Fully Human-Written; ai = Fully AI-assisted text; mixed = the four labels between.",
            "bucket_flag_rule": "Publications with at least 5 post-cutoff archive posts, all carrying Substack's stored fully-AI flag: never = none flagged, always = all flagged, sometimes = otherwise.",
            "bucket_scan_rule": "Publications with at least 3 scanned post-cutoff posts (the sampled post plus extra scans): never_ai = all Fully Human-Written, always_ai = all Fully AI-assisted text, partial = otherwise.",
            "text_scope": f"English posts with a full body of at least {TEXT_MIN_WORDS} words.",
            "engagement_scope": f"Posts at least {ENGAGEMENT_MIN_AGE_DAYS} days old when their counts were refreshed.",
            "alpha": ALPHA, "bootstrap_median": B_MEDIAN, "bootstrap_delta": B_DELTA,
        },
        "post_level": {"counts": {g: sum(1 for d in posts if d["population"] == g) for g in POPS},
                       "text_counts": {g: sum(1 for d in posts if d["population"] == g and d["has_text"]) for g in POPS},
                       "engagement_counts": {g: sum(1 for d in posts if d["population"] == g and d["engagement_ok"]) for g in POPS},
                       "variables": post_vars, "categorical": post_cats},
        "topic": topic,
        "judged": {"counts": judge_n, "variables": judged,
                   "agreement": {q: {k: v for k, v in a.items() if k != "confusion"} for q, a in agree.items()},
                   "confusion": {q: a["confusion"] for q, a in agree.items()},
                   "min_agreement": min_agree, "extended": {"counts": extended_n, "variables": extended}},
        "publication_level": {"by_flag": pub_flag, "by_scan": pub_scan},
        "family": {"tests": len(family), "discoveries": statuses.count("discovery"), "borderline": statuses.count("borderline"), "none": statuses.count("none")},
        "primary": sorted(f"{k} ({lvl})" for k, lvl in PRIMARY),
    }

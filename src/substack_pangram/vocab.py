"""Vocabulary at two scales, computed at export time from the stored post bodies (2026-11-13).

Within a post: MATTR with a 300-word window beside the 100-word one in post_features, and the share of a
post's words that fall in its own group's 2,000 commonest words (how much it draws on the group's shared
stock). Across a group: rarefaction curves (distinct words against words drawn, averaged over random post
orders, so groups of different size compare at equal size), the mean pairwise overlap of post vocabularies
(Jaccard on each post's first 300 words, so length does not drive it), and the words whose rate differs
most between fully human and fully AI posts, for the relative word cloud. Everything here is exploratory.
Tokens: lower-cased runs of ASCII letters with an optional internal apostrophe, from the plain text of the
body; English posts only (the text scope)."""
from __future__ import annotations

import json
import logging
import math
import re
from collections import Counter, defaultdict
from typing import Any

import numpy as np
from scipy import sparse

from .context import Ctx
from .features import mattr
from .text import html_to_text

log = logging.getLogger(__name__)

TOKEN_RE = re.compile(r"[a-z]+(?:'[a-z]+)?")
MATTR_LONG_WINDOW = 300
TOP_K = 2000               # the group's commonest words, for the coverage share
JACCARD_WORDS = 300        # vocabulary of the first N words, so overlap is not a length effect
RAREFACTION_SHUFFLES = 20
CLOUD_WORDS = 80           # words per side in the relative word cloud
CLOUD_MIN_DOC_SHARE = 0.01 # a word must appear in at least this share of the two groups' posts (and MIN_DOCS)
CLOUD_MIN_DOCS = 10


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def load_tokens(ctx: Ctx, posts: list[dict[str, Any]]) -> dict[int, list[str]]:
    """Tokens for every post in the text scope, from the stored body record."""
    out: dict[int, list[str]] = {}
    for d in posts:
        if not d.get("has_text") or not d.get("body_raw_ref"):
            continue
        try:
            rec = json.loads(ctx.raw.get(d["body_raw_ref"]))
            html = rec.get("body_html") or ""
        except Exception:
            continue
        toks = tokenize(html_to_text(html))
        if toks:
            out[int(d["substack_post_id"])] = toks
    return out


def _checkpoints(max_tokens: int, lo: int = 5000) -> list[int]:
    if max_tokens < lo * 2:
        return []
    pts = []
    x = lo
    while x <= max_tokens:
        pts.append(int(x))
        x *= 1.25
    return pts


def rarefaction(groups: dict[str, list[np.ndarray]], vocab_size: int, rng: np.random.Generator, shuffles: int = RAREFACTION_SHUFFLES) -> dict[str, Any]:
    """Distinct words against words drawn, drawing whole posts in random order; mean and 95% band over
    shuffles; all groups cut at the smallest group's total so the curves are compared at equal size."""
    totals = {g: int(sum(a.size for a in arrs)) for g, arrs in groups.items() if arrs}
    if not totals:
        return {"checkpoints": [], "curves": {}}
    pts = _checkpoints(min(totals.values()))
    curves: dict[str, Any] = {}
    for g, arrs in groups.items():
        if not arrs or not pts:
            continue
        runs = np.zeros((shuffles, len(pts)), dtype=float)
        for s in range(shuffles):
            order = rng.permutation(len(arrs))
            seen = np.zeros(vocab_size, dtype=bool)
            types = 0
            tokens = 0
            k = 0
            for i in order:
                ids = arrs[i]
                new = ~seen[ids]
                if new.any():
                    seen[ids[new]] = True
                    types += int(np.unique(ids[new]).size)
                tokens += ids.size
                while k < len(pts) and tokens >= pts[k]:
                    runs[s, k] = types
                    k += 1
                if k >= len(pts):
                    break
        curves[g] = {"mean": [float(x) for x in runs.mean(axis=0)], "lo": [float(x) for x in np.quantile(runs, 0.025, axis=0)],
                     "hi": [float(x) for x in np.quantile(runs, 0.975, axis=0)], "posts": len(arrs), "tokens": totals[g]}
    return {"checkpoints": pts, "curves": curves}


def pairwise_jaccard(sets: list[np.ndarray], vocab_size: int, rng: np.random.Generator, b: int = 1000) -> dict[str, Any]:
    """Mean Jaccard overlap between every pair of posts' vocabularies (first JACCARD_WORDS words). The interval
    bootstraps each post's mean overlap with the others, which treats pairs as independent; a rough guide."""
    n = len(sets)
    if n < 20:
        return {"n": n}
    rows, cols = [], []
    for i, ids in enumerate(sets):
        u = np.unique(ids)
        rows.extend([i] * u.size)
        cols.extend(u.tolist())
    m = sparse.csr_matrix((np.ones(len(rows), dtype=np.float32), (rows, cols)), shape=(n, vocab_size))
    inter = (m @ m.T).toarray()
    sizes = np.asarray(m.sum(axis=1)).ravel()
    union = sizes[:, None] + sizes[None, :] - inter
    jac = inter / np.maximum(union, 1)
    np.fill_diagonal(jac, np.nan)
    per_post = np.nanmean(jac, axis=1)
    mean = float(np.nanmean(per_post))
    idx = rng.integers(0, n, size=(b, n))
    boots = per_post[idx].mean(axis=1)
    return {"n": n, "mean": mean, "ci": [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]}


def relative_words(counts_a: Counter, docs_a: Counter, n_a: int, tok_a: int, counts_b: Counter, docs_b: Counter, n_b: int, tok_b: int,
                   min_docs: int, k: int = CLOUD_WORDS) -> dict[str, Any]:
    """Words whose rate per million differs most between A (human) and B (AI), among words appearing in at least
    min_docs posts of the two groups together. Smoothed log2 ratio (add 0.5 to each count)."""
    out = []
    for w in set(counts_a) | set(counts_b):
        da, db = docs_a.get(w, 0), docs_b.get(w, 0)
        if da + db < min_docs:
            continue
        ca, cb = counts_a.get(w, 0), counts_b.get(w, 0)
        ra, rb = 1e6 * (ca + 0.5) / tok_a, 1e6 * (cb + 0.5) / tok_b
        out.append({"word": w, "log2_ratio": math.log2(ra / rb), "rate_a": 1e6 * ca / tok_a, "rate_b": 1e6 * cb / tok_b,
                    "docs_a": da, "docs_b": db, "share_a": da / n_a, "share_b": db / n_b})
    out.sort(key=lambda d: d["log2_ratio"])
    return {"a_words": sorted(out[-k:], key=lambda d: -d["log2_ratio"]), "b_words": out[:k], "min_docs": min_docs,
            "candidates": len(out), "n_a": n_a, "n_b": n_b, "tokens_a": tok_a, "tokens_b": tok_b}


def attach(ctx: Ctx, posts: list[dict[str, Any]], groups: list[str], big_cats: list[str], rng: np.random.Generator) -> dict[str, Any]:
    """Set the per-post vocabulary variables on `posts` and return the group-level block."""
    tokens = load_tokens(ctx, posts)
    log.info("vocabulary: tokens for %d posts", len(tokens))
    vocab: dict[str, int] = {}
    ids_of: dict[int, np.ndarray] = {}
    for pid, toks in tokens.items():
        ids_of[pid] = np.fromiter((vocab.setdefault(t, len(vocab)) for t in toks), dtype=np.int64, count=len(toks))
    V = len(vocab)
    by_group: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for d in posts:
        pid = int(d["substack_post_id"])
        if pid in tokens and d["population"] in groups:
            by_group[d["population"]].append(d)
    # Within a post.
    top_lists: dict[str, set[int]] = {}
    for g, ds in by_group.items():
        c = Counter()
        for d in ds:
            c.update(ids_of[int(d["substack_post_id"])].tolist())
        top_lists[g] = {w for w, _ in c.most_common(TOP_K)}
    for d in posts:
        pid = int(d["substack_post_id"])
        toks = tokens.get(pid)
        d["mattr_300"] = mattr(toks, MATTR_LONG_WINDOW) if toks else None
        top = top_lists.get(d["population"])
        d["top_share"] = float(np.isin(ids_of[pid], list(top)).mean()) if toks and top else None
    # Across a group.
    def group_block(ds_by_g: dict[str, list[dict[str, Any]]], min_docs: int) -> dict[str, Any]:
        rare = rarefaction({g: [ids_of[int(d["substack_post_id"])] for d in ds] for g, ds in ds_by_g.items()}, V, rng)
        jac = {g: pairwise_jaccard([ids_of[int(d["substack_post_id"])][:JACCARD_WORDS] for d in ds if ids_of[int(d["substack_post_id"])].size >= JACCARD_WORDS], V, rng)
               for g, ds in ds_by_g.items()}
        blk: dict[str, Any] = {"rarefaction": rare, "jaccard": jac}
        if ds_by_g.get("human") and ds_by_g.get("ai"):
            stats = {}
            for g in ("human", "ai"):
                cnt, docs, tok = Counter(), Counter(), 0
                for d in ds_by_g[g]:
                    toks = tokens[int(d["substack_post_id"])]
                    cnt.update(toks)
                    docs.update(set(toks))
                    tok += len(toks)
                stats[g] = (cnt, docs, len(ds_by_g[g]), tok)
            (ca, da, na, ta), (cb, db, nb, tb) = stats["human"], stats["ai"]
            blk["clouds"] = relative_words(ca, da, na, ta, cb, db, nb, tb, min_docs)
        return blk
    n_ha = len(by_group.get("human", [])) + len(by_group.get("ai", []))
    out = group_block(by_group, max(CLOUD_MIN_DOCS, round(CLOUD_MIN_DOC_SHARE * n_ha)))
    out["by_category"] = {}
    for cat in big_cats:
        ds_by_g = {g: [d for d in ds if d.get("category") == cat] for g, ds in by_group.items()}
        ds_by_g = {g: ds for g, ds in ds_by_g.items() if len(ds) >= 10}
        if not ds_by_g.get("human") or not ds_by_g.get("ai"):
            continue
        n = len(ds_by_g["human"]) + len(ds_by_g["ai"])
        out["by_category"][cat] = group_block(ds_by_g, max(CLOUD_MIN_DOCS, round(0.02 * n)))
    out.update({"vocabulary_size": V, "posts": len(tokens), "tokens": int(sum(len(t) for t in tokens.values())),
                "counts": {g: len(ds) for g, ds in by_group.items()},
                "note": "Tokens are lower-cased runs of letters with an optional internal apostrophe, from the plain text of the body, English posts of 200+ words only. "
                        f"MATTR here uses a {MATTR_LONG_WINDOW}-word window (posts shorter than that have no value). Coverage is the share of a post's words among its own group's {TOP_K:,} commonest. "
                        f"Rarefaction draws whole posts in random order, {RAREFACTION_SHUFFLES} times, and stops at the smallest group's total. Overlap is the mean Jaccard similarity of the first {JACCARD_WORDS} words' vocabularies over all pairs of posts in a group. "
                        f"The word lists keep words found in at least 1% of the two groups' posts (2% within a topic) and rank them by the smoothed log2 ratio of rates per million words."})
    return out

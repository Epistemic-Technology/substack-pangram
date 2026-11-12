"""Stage 6: programmatic text features of every scanned post with a full body.

Everything here is a count or a rate a script can take from the body, chosen before any comparison was run
(docs/judge-rubric.md lists what is judged by a model instead). Rates are per 1,000 words. The feature set
is versioned (settings.features.version); a new version recomputes every post.
"""
from __future__ import annotations

import json
import logging
import re
import statistics
from typing import Any

from . import db
from .context import Ctx
from .text import html_to_text

log = logging.getLogger(__name__)

# Words and phrases widely reported as over-represented in LLM prose. Matched case-insensitively on word
# boundaries; the list is fixed and its per-term counts are stored so any single term can be inspected.
TELLS = [
    "delve", "delves", "delving", "tapestry", "testament", "landscape", "crucial", "pivotal", "navigate", "navigating",
    "realm", "embark", "unlock", "harness", "leverage", "robust", "seamless", "seamlessly", "groundbreaking",
    "game-changer", "game changer", "foster", "fostering", "underscore", "underscores", "multifaceted", "vibrant",
    "nuanced", "resonate", "resonates", "elevate", "transformative", "intricate", "a testament to", "dive into",
    "the bottom line", "key takeaways", "in today's", "it's worth noting", "at its core", "ultimately",
    "in conclusion", "moreover", "furthermore", "additionally", "that being said", "it's important to note",
    "in the ever-evolving", "ever-evolving", "cutting-edge", "paradigm", "synergy", "holistic", "empower", "empowering",
    "unleash", "beacon", "bustling", "meticulous", "meticulously", "whimsical", "enigma", "indelible", "labyrinth",
    "symphony", "kaleidoscope", "not just", "isn't just",
]
_TELL_RES = [(t, re.compile(r"(?<!\w)" + re.escape(t) + r"(?!\w)", re.IGNORECASE)) for t in TELLS]

_EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F900-\U0001F9FF\U0001F1E6-\U0001F1FF]")
_CONTRACTION = re.compile(r"\b\w+(?:n[’']t|[’']ll|[’']re|[’']ve|[’']m|[’']d)\b", re.IGNORECASE)   # straight or curly apostrophe
_FIRST = re.compile(r"\b(?:I|me|my|mine|myself|I[’']m|I[’']ve|I[’']d|I[’']ll)\b")
_SECOND = re.compile(r"\b(?:you|your|yours|yourself|you[’']re|you[’']ve|you[’']ll|you[’']d)\b", re.IGNORECASE)
_NUMERAL = re.compile(r"\b\d[\d,.%]*\b")
_ABBREV = re.compile(r"\b(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|St|vs|etc|e\.g|i\.e|U\.S|U\.K|No|Fig|Inc|Ltd|Co)\.$", re.IGNORECASE)
_SENT_SPLIT = re.compile(r"(?:(?<=[.!?])|(?<=[.!?][\"'”’)\]]))\s+(?=[\"'“‘(\[]?[A-Z0-9])")


def sentences_of(paragraph: str) -> list[str]:
    """Rough sentence split: end punctuation followed by whitespace and a capital or digit, except after
    common abbreviations. Good enough for averages; not for anything that depends on single sentences."""
    out: list[str] = []
    buf = ""
    for piece in _SENT_SPLIT.split(paragraph):
        buf = (buf + " " + piece).strip() if buf else piece
        if _ABBREV.search(buf):
            continue
        out.append(buf)
        buf = ""
    if buf:
        out.append(buf)
    return [s for s in out if re.search(r"\w", s)]


def mattr(words: list[str], window: int = 100) -> float | None:
    """Moving-average type-token ratio: mean distinct share over every window of `window` words, which,
    unlike plain TTR, does not fall with text length. None for texts shorter than the window."""
    if len(words) < window:
        return None
    w = [x.lower() for x in words]
    total = 0.0
    counts: dict[str, int] = {}
    distinct = 0
    for i, x in enumerate(w):
        counts[x] = counts.get(x, 0) + 1
        if counts[x] == 1:
            distinct += 1
        if i >= window:
            y = w[i - window]
            counts[y] -= 1
            if counts[y] == 0:
                distinct -= 1
        if i >= window - 1:
            total += distinct / window
    return total / (len(w) - window + 1)


def compute(html: str, title: str | None, language: str | None) -> dict[str, Any]:
    text = html_to_text(html)
    paragraphs = [p for p in text.split("\n\n") if re.search(r"\w", p)]
    words = re.findall(r"\S+", text)
    n = len(words)
    k = n / 1000 if n else None

    def per_k(c: int) -> float | None:
        return (c / k) if k else None

    sents = [s for p in paragraphs for s in sentences_of(p)]
    sent_lens = [len(re.findall(r"\S+", s)) for s in sents]
    para_lens = [len(re.findall(r"\S+", p)) for p in paragraphs]
    para_sent_counts = [len(sentences_of(p)) for p in paragraphs]
    mean_sl = statistics.fmean(sent_lens) if sent_lens else None
    sd_sl = statistics.pstdev(sent_lens) if len(sent_lens) > 1 else None

    html_l = html.lower()

    def tags(*names: str) -> int:
        return sum(len(re.findall(rf"<{t}[\s>]", html_l)) for t in names)

    tells = {t: len(rx.findall(text)) for t, rx in _TELL_RES}
    tells = {t: c for t, c in tells.items() if c}
    conj_start = sum(1 for s in sents if re.match(r"(?:And|But|So|Or)\b", s))
    title = title or ""
    tw = re.findall(r"\S+", title)
    return {
        "language": language, "words": n, "sentences": len(sents), "paragraphs": len(paragraphs),
        "mean_sentence_words": mean_sl, "sd_sentence_words": sd_sl,
        "cv_sentence_words": (sd_sl / mean_sl) if (sd_sl is not None and mean_sl) else None,
        "mean_paragraph_words": statistics.fmean(para_lens) if para_lens else None,
        "share_one_sentence_paragraphs": (sum(1 for c in para_sent_counts if c == 1) / len(para_sent_counts)) if para_sent_counts else None,
        "em_dash_per_k": per_k(text.count("—")), "en_dash_per_k": per_k(text.count("–")),
        "colon_per_k": per_k(text.count(":")), "semicolon_per_k": per_k(text.count(";")),
        "question_per_k": per_k(text.count("?")), "exclamation_per_k": per_k(text.count("!")),
        "parenthesis_per_k": per_k(text.count("(")), "quote_per_k": per_k(text.count("“") + text.count('"') // 2),
        "numeral_per_k": per_k(len(_NUMERAL.findall(text))),
        "bullets_per_k": per_k(tags("li")), "headings_per_k": per_k(tags("h1", "h2", "h3", "h4", "h5", "h6")),
        "bold_per_k": per_k(tags("strong", "b")), "italic_per_k": per_k(tags("em", "i")), "links_per_k": per_k(tags("a")),
        "blockquotes_per_k": per_k(tags("blockquote")), "images": tags("img"),
        "emoji_per_k": per_k(len(_EMOJI.findall(text))),
        "tells_per_k": per_k(sum(tells.values())), "tells_json": json.dumps(tells, sort_keys=True), "mattr": mattr(words),
        "contractions_per_k": per_k(len(_CONTRACTION.findall(text))),
        "first_person_per_k": per_k(len(_FIRST.findall(text))), "second_person_per_k": per_k(len(_SECOND.findall(text))),
        "conj_start_per_k": per_k(conj_start),
        "title_words": len(tw), "title_colon": int(":" in title), "title_number": int(bool(re.search(r"\d", title))),
        "title_question": int("?" in title), "title_caps_words": sum(1 for w in tw if len(w) > 1 and w.isupper()),
    }


def features(ctx: Ctx, limit: int | None = None, refresh: bool = False) -> None:
    version = str(ctx.settings.get("features", "version", default="1"))
    sql = """SELECT b.substack_post_id, b.raw_ref, p.title, p.language FROM post_bodies b JOIN posts p ON p.substack_post_id=b.substack_post_id
             WHERE b.error IS NULL AND b.truncated=0 AND b.raw_ref IS NOT NULL"""
    if not refresh:
        sql += " AND b.substack_post_id NOT IN (SELECT substack_post_id FROM post_features WHERE version=?)"
    sql += " ORDER BY b.substack_post_id"
    rows = ctx.conn.execute(sql + (f" LIMIT {int(limit)}" if limit else ""), () if refresh else (version,)).fetchall()
    log.info("features v%s for %d posts", version, len(rows))
    for row in rows:
        try:
            d = json.loads(ctx.raw.get(row["raw_ref"]))
            html = d.get("body_html") or ""
        except Exception:
            ctx.bump("feature_unreadable")
            continue
        f = compute(html, row["title"], row["language"])
        f.update({"substack_post_id": int(row["substack_post_id"]), "version": version, "computed_at": db.now()})
        cols = list(f)
        ctx.conn.execute(f"INSERT OR REPLACE INTO post_features({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [f[c] for c in cols])
        ctx.bump("features_computed")
        # Commit in batches: one transaction over thousands of posts holds the write lock for over a minute and
        # starves the other stages (busy timeout is 60 s).
        if ctx.counts.get("features_computed", 0) % 200 == 0:
            ctx.commit()
    ctx.commit()

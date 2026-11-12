"""Stage 7: stylistic features judged by a model against docs/judge-rubric.md.

The rubric file is the system prompt, verbatim, so what is reviewed is what runs. The judge sees a post's
title and plain body text only. A seeded subsample per population (fully human, fully AI, mixed) is drawn
once from the eligible posts; judges are run over that sample and stored side by side, so a cheaper judge
can be scored against the reference on identical posts.
"""
from __future__ import annotations

import hashlib
import json
import logging
import random
from pathlib import Path
from typing import Any

from . import db
from .context import Ctx
from .scope import band
from .text import html_to_text

log = logging.getLogger(__name__)

RUBRIC_PATH = Path(__file__).resolve().parents[2] / "docs" / "judge-rubric.md"

QUESTIONS: dict[str, list[str]] = {
    "rhetorical_questions": ["none", "one_or_two", "repeated"],
    "contrastive_reframing": ["none", "present", "repeated"],
    "rule_of_three": ["none", "occasional", "pervasive"],
    "opening": ["grand_generalisation", "specific", "direct", "other"],
    "closing": ["moral_summary", "call_to_action", "specific_or_abrupt", "other"],
    "structure": ["list_structured", "mixed", "prose"],
    "personal_experience": ["none", "brief", "central"],
    "signposting": ["none", "present", "repeated"],
}


def population_of(det) -> str | None:
    """human | ai | mixed from a detections row: the clean extremes (Fully Human-Written, Fully AI-assisted
    text) and everything between."""
    b = band(det)
    if b == "fully_human":
        return "human"
    if b == "fully_ai":
        return "ai"
    if b is None:
        return None
    return "mixed"


def rubric_text() -> str:
    return RUBRIC_PATH.read_text()


def output_schema() -> dict[str, Any]:
    props: dict[str, Any] = {q: {"type": "string", "enum": opts} for q, opts in QUESTIONS.items()}
    props["confidence"] = {"type": "object", "properties": {q: {"type": "number"} for q in QUESTIONS}, "required": list(QUESTIONS), "additionalProperties": False}
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def system_blocks() -> list[dict[str, Any]]:
    return [{"type": "text", "text": rubric_text(), "cache_control": {"type": "ephemeral"}}]


def prompt_hash() -> str:
    return hashlib.sha256((rubric_text() + json.dumps(output_schema(), sort_keys=True)).encode()).hexdigest()[:16]


def render_input(title: str | None, text: str, max_words: int) -> tuple[str, int]:
    words = text.split()
    n = len(words)
    if n > max_words:
        text = " ".join(words[:max_words]) + "\n\n[The text continues; it was cut here for length.]"
    return f"Title: {title or '(untitled)'}\n\n{text}", n


def pick_sample(ctx: Ctx, per_population: int, min_words: int, seed: int) -> None:
    """Eligible: scanned posts with a full English body of at least min_words words (Substack leaves the
    language field empty for English, so empty on both post and publication counts as English). Seeded draw of
    per_population from each population, without regard to publication. Idempotent once drawn."""
    if ctx.conn.execute("SELECT 1 FROM judge_sample LIMIT 1").fetchone():
        return
    rows = ctx.conn.execute("""
        SELECT b.substack_post_id, d.type, d.header, d.fraction_ai, d.fraction_ai_assisted, d.fraction_human FROM post_bodies b
        JOIN detections d ON d.substack_post_id=b.substack_post_id AND d.type='success'
        JOIN posts p ON p.substack_post_id=b.substack_post_id LEFT JOIN publications u ON u.substack_id=p.publication_id
        WHERE b.error IS NULL AND b.truncated=0 AND b.body_words >= ?
          AND COALESCE(NULLIF(p.language, ''), NULLIF(u.language, ''), 'en') = 'en'
        ORDER BY b.substack_post_id""", (min_words,)).fetchall()
    pools: dict[str, list[int]] = {"human": [], "ai": [], "mixed": []}
    for r in rows:
        pop = population_of(r)
        if pop:
            pools[pop].append(int(r["substack_post_id"]))
    rng = random.Random(seed)
    for pop, ids in pools.items():
        chosen = rng.sample(ids, min(per_population, len(ids)))
        for pid in chosen:
            ctx.conn.execute("INSERT OR IGNORE INTO judge_sample(post_id, population, seed, picked_at, run_id) VALUES (?,?,?,?,?)", (pid, pop, seed, db.now(), ctx.run_id))
        ctx.bump(f"judge_sample_{pop}", len(chosen))
        log.info("judge sample: %s %d of %d eligible", pop, len(chosen), len(ids))
    ctx.commit()


def judge_claude(client, text: str, model: str, effort: str) -> dict[str, Any]:
    import anthropic

    out: dict[str, Any] = {"answers": None, "confidence": None, "request_id": None, "input_tokens": None, "output_tokens": None,
                           "stop_reason": None, "error": None, "model": model}
    try:
        resp = client.beta.messages.create(
            model=model, max_tokens=1024,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": output_schema()}},
            system=system_blocks(),
            messages=[{"role": "user", "content": text}],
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
        out["input_tokens"], out["output_tokens"] = resp.usage.input_tokens, resp.usage.output_tokens
    if resp.stop_reason == "refusal":
        out["error"] = f"refusal: {getattr(getattr(resp, 'stop_details', None), 'category', None)}"
        return out
    txt = next((b.text for b in resp.content if b.type == "text"), None)
    if txt is None:
        out["error"] = "no_text"
        return out
    try:
        data = json.loads(txt)
    except ValueError:
        out["error"] = "bad_json"
        return out
    if any(data.get(q) not in opts for q, opts in QUESTIONS.items()):
        out["error"] = "bad_answer"
        return out
    out["answers"] = {q: data[q] for q in QUESTIONS}
    out["confidence"] = data.get("confidence")
    return out


def judge(ctx: Ctx, limit: int | None = None, refresh: bool = False, judge_name: str = "claude") -> None:
    cfg = ctx.settings.get("judge", default={}) or {}
    model, effort = cfg.get("model", "claude-opus-5-5"), cfg.get("effort", "medium")
    max_words = int(cfg.get("max_words", 8000))
    pick_sample(ctx, int(cfg.get("per_population", 300)), int(cfg.get("min_words", 200)), int(cfg.get("seed", 20261112)))
    if judge_name != "claude":
        raise RuntimeError(f"judge {judge_name!r} is not implemented yet")
    import time

    import anthropic
    client = anthropic.Anthropic()
    phash = prompt_hash()
    sql = """SELECT s.post_id, s.population, b.raw_ref, p.title FROM judge_sample s
             JOIN post_bodies b ON b.substack_post_id=s.post_id JOIN posts p ON p.substack_post_id=s.post_id"""
    if not refresh:
        sql += " WHERE s.post_id NOT IN (SELECT post_id FROM judgements WHERE judge=? AND error IS NULL)"
    sql += " ORDER BY s.post_id"
    rows = ctx.conn.execute(sql + (f" LIMIT {int(limit)}" if limit else ""), () if refresh else (judge_name,)).fetchall()
    log.info("judging %d posts with %s (%s, effort %s), rubric %s", len(rows), judge_name, model, effort, phash)
    for row in rows:
        try:
            html = json.loads(ctx.raw.get(row["raw_ref"])).get("body_html") or ""
        except Exception:
            ctx.bump("judge_unreadable")
            continue
        text, n_words = render_input(row["title"], html_to_text(html), max_words)
        res = judge_claude(client, text, model, effort)
        if res["error"] and res["error"].startswith("rate_limit"):
            log.warning("rate limited; pausing 60 s")
            time.sleep(60)
            res = judge_claude(client, text, model, effort)
        ans = res["answers"] or {}
        ctx.conn.execute("""INSERT OR REPLACE INTO judgements(post_id, judge, model, effort, rhetorical_questions, contrastive_reframing, rule_of_three,
            opening, closing, structure, personal_experience, signposting, confidence_json, prompt_hash, input_words, request_id, input_tokens,
            output_tokens, stop_reason, error, created_at, run_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (int(row["post_id"]), judge_name, res["model"], effort, ans.get("rhetorical_questions"), ans.get("contrastive_reframing"), ans.get("rule_of_three"),
             ans.get("opening"), ans.get("closing"), ans.get("structure"), ans.get("personal_experience"), ans.get("signposting"),
             json.dumps(res["confidence"]) if res["confidence"] is not None else None, phash, n_words, res["request_id"], res["input_tokens"],
             res["output_tokens"], res["stop_reason"], res["error"], db.now(), ctx.run_id))
        ctx.bump("judge_errors" if res["error"] else "judged")
        if res["input_tokens"]:
            ctx.bump("judge_input_tokens", res["input_tokens"])
        if res["output_tokens"]:
            ctx.bump("judge_output_tokens", res["output_tokens"])
        ctx.commit()

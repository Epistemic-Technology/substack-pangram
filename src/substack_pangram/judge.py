"""Stage 7: stylistic features judged by a model against docs/judge-rubric.md.

The rubric file is the system prompt, verbatim, so what is reviewed is what runs. The judge sees a post's
title and plain body text only. A seeded subsample per population (fully human, fully AI, mixed) is drawn
once from the eligible posts; judges are run over that sample and stored side by side, so a cheaper judge
can be scored against the reference on identical posts.

Judges: "claude" (reference; the rubric is the system prompt) and "jev" (TypeSafe's System One decision model; the
rubric is parsed into typed choice questions, each option's definition becoming that option's criteria). Jev can be
extended to every eligible post; the comparison then uses only the questions on which it agrees with Claude well
enough (compare.py, JEV_MIN_AGREEMENT).
"""
from __future__ import annotations

import hashlib
import json
import logging
import random
import re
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


_Q_HEAD = re.compile(r"^### Q\d+\. (?P<title>.+?) \(`(?P<name>\w+)`\)\s*$")
_OPT = re.compile(r"^- `(?P<opt>\w+)`(?::\s*(?P<desc>.*))?$")


def parse_rubric(text: str | None = None) -> dict[str, Any]:
    """Structured view of docs/judge-rubric.md: the shared rules (the bullets under "Rules that apply to every
    question") and, per question, its title, the explanatory prose and each option's definition. Jev gets its
    questions from here, so both judges read the same definitions."""
    lines = (text if text is not None else rubric_text()).splitlines()
    rules: list[str] = []
    questions: dict[str, dict[str, Any]] = {}
    section = None
    cur: dict[str, Any] | None = None
    buf: list[str] = []
    for ln in lines:
        if ln.startswith("## "):
            section = ln[3:].strip()
            cur = None
            continue
        if section == "Instructions to the judge":
            if ln.startswith("- "):
                rules.append(ln[2:].strip())
            elif rules and ln.startswith("  "):
                rules[-1] += " " + ln.strip()
            continue
        if section != "Questions":
            continue
        m = _Q_HEAD.match(ln)
        if m:
            cur = {"title": m["title"], "instructions": "", "options": {}}
            questions[m["name"]] = cur
            buf = []
            continue
        if ln.startswith("### "):
            cur = None
            continue
        if cur is None:
            continue
        mo = _OPT.match(ln)
        if mo:
            cur["options"][mo["opt"]] = (mo["desc"] or "").strip()
            cur["_last"] = mo["opt"]
        elif ln.startswith("  ") and cur.get("_last"):
            cur["options"][cur["_last"]] += " " + ln.strip()
        elif ln.strip():
            buf.append(ln.strip())
            cur["instructions"] = " ".join(buf)
    for q in questions.values():
        q.pop("_last", None)
    return {"rules": rules, "questions": questions}


def jev_questions(rubric: dict[str, Any] | None = None) -> dict[str, dict[str, Any]]:
    """One Jev choice question per rubric question; the instructions are the question's prose, the criteria are
    the option definitions (the option name alone where the rubric gives none)."""
    rubric = rubric or parse_rubric()
    out: dict[str, dict[str, Any]] = {}
    for name, opts in QUESTIONS.items():
        q = rubric["questions"][name]
        crit = {o: (q["options"].get(o) or o.replace("_", " ")) for o in opts}
        out[name] = {"type": "choice", "instructions": f"{q['title']}. {q['instructions']}".strip(), "criteria": crit}
    return out


def jev_state(title: str | None, text: str, rules: list[str]) -> dict[str, Any]:
    return {"task": "Describe the style of one piece of writing as written. Judge the author's own prose, not who or what wrote it.",
            "rules": rules, "title": title or "(untitled)", "body": text}


def judge_jev(client, title: str | None, text: str, rules: list[str], questions: dict[str, dict[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {"answers": None, "confidence": None, "request_id": None, "input_tokens": None, "output_tokens": None,
                           "stop_reason": None, "error": None, "model": client.model}
    res = client.ask(jev_state(title, text, rules), questions)
    out.update({"model": res["model"], "input_tokens": res["input_tokens"], "output_tokens": res["output_tokens"], "error": res["error"]})
    if res["shrinks"]:
        out["stop_reason"] = f"shrunk_{res['shrinks']}"
    if res["error"]:
        return out
    ans = res["answers"] or {}
    if any(ans.get(q, {}).get("choice") not in opts for q, opts in QUESTIONS.items()):
        out["error"] = "bad_answer"
        return out
    out["answers"] = {q: ans[q]["choice"] for q in QUESTIONS}
    out["confidence"] = {q: ans[q]["confidence"] for q in QUESTIONS}
    out["probabilities"] = {q: ans[q]["probabilities"] for q in QUESTIONS}
    return out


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


def judge(ctx: Ctx, limit: int | None = None, refresh: bool = False, judge_name: str = "claude", extend: bool = False) -> None:
    """Score the judged subsample with one judge. With extend (jev only), score every eligible post instead, so the
    questions on which Jev agrees with the reference can be compared on the full set."""
    cfg = ctx.settings.get("judge", default={}) or {}
    model, effort = cfg.get("model", "claude-opus-5-5"), cfg.get("effort", "medium")
    max_words = int(cfg.get("max_words", 8000))
    min_words = int(cfg.get("min_words", 200))
    pick_sample(ctx, int(cfg.get("per_population", 300)), min_words, int(cfg.get("seed", 20261112)))
    import time

    if judge_name == "claude":
        if extend:
            raise RuntimeError("--extend is for the cheap judge; the reference judge scores the subsample only")
        import anthropic
        client = anthropic.Anthropic()
        score = lambda title, text: judge_claude(client, render_input(title, text, max_words)[0], model, effort)  # noqa: E731
    elif judge_name == "jev":
        from .jev import JevClient
        jcfg = cfg.get("jev", {}) or {}
        model, effort = jcfg.get("model", "jev-1.13.0"), None
        client = JevClient(ctx.creds.get("TYPESAFE_API_KEY"), model, jcfg.get("base_url", "https://api.typesafe.ai"), float(jcfg.get("timeout_seconds", 60)))
        rubric = parse_rubric()
        questions = jev_questions(rubric)
        score = lambda title, text: judge_jev(client, title, render_input(title, text, max_words)[0].split("\n\n", 1)[1], rubric["rules"], questions)  # noqa: E731
    else:
        raise RuntimeError(f"unknown judge {judge_name!r}")
    phash = prompt_hash()
    if extend:
        sql = """SELECT b.substack_post_id AS post_id, b.raw_ref, p.title FROM post_bodies b
                 JOIN detections d ON d.substack_post_id=b.substack_post_id AND d.type IN ('success', 'disabled')
                 JOIN posts p ON p.substack_post_id=b.substack_post_id LEFT JOIN publications u ON u.substack_id=p.publication_id
                 WHERE b.error IS NULL AND b.truncated=0 AND b.body_words >= ? AND p.audience = 'everyone'
                   AND COALESCE(NULLIF(p.language, ''), NULLIF(u.language, ''), 'en') = 'en'"""
        params: tuple = (min_words,)
    else:
        sql = """SELECT s.post_id, b.raw_ref, p.title FROM judge_sample s
                 JOIN post_bodies b ON b.substack_post_id=s.post_id JOIN posts p ON p.substack_post_id=s.post_id WHERE 1=1"""
        params = ()
    if not refresh:
        sql += " AND post_id NOT IN (SELECT post_id FROM judgements WHERE judge=? AND error IS NULL)"
        params += (judge_name,)
    sql += " ORDER BY post_id"
    rows = ctx.conn.execute(sql + (f" LIMIT {int(limit)}" if limit else ""), params).fetchall()
    log.info("judging %d posts with %s (%s, effort %s), rubric %s%s", len(rows), judge_name, model, effort, phash, " [extend]" if extend else "")
    for row in rows:
        try:
            html = json.loads(ctx.raw.get(row["raw_ref"])).get("body_html") or ""
        except Exception:
            ctx.bump("judge_unreadable")
            continue
        text = html_to_text(html)
        n_words = len(text.split())
        res = score(row["title"], text)
        if res["error"] and res["error"].startswith("rate_limit"):
            log.warning("rate limited; pausing 60 s")
            time.sleep(60)
            res = score(row["title"], text)
        ans = res["answers"] or {}
        conf = res["confidence"]
        if res.get("probabilities") is not None:
            conf = {"confidence": conf, "probabilities": res["probabilities"]}
        ctx.conn.execute("""INSERT OR REPLACE INTO judgements(post_id, judge, model, effort, rhetorical_questions, contrastive_reframing, rule_of_three,
            opening, closing, structure, personal_experience, signposting, confidence_json, prompt_hash, input_words, request_id, input_tokens,
            output_tokens, stop_reason, error, created_at, run_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (int(row["post_id"]), judge_name, res["model"], effort, ans.get("rhetorical_questions"), ans.get("contrastive_reframing"), ans.get("rule_of_three"),
             ans.get("opening"), ans.get("closing"), ans.get("structure"), ans.get("personal_experience"), ans.get("signposting"),
             json.dumps(conf) if conf is not None else None, phash, n_words, res["request_id"], res["input_tokens"],
             res["output_tokens"], res["stop_reason"], res["error"], db.now(), ctx.run_id))
        ctx.bump("judge_errors" if res["error"] else "judged")
        if res["input_tokens"]:
            ctx.bump("judge_input_tokens", res["input_tokens"])
        if res["output_tokens"]:
            ctx.bump("judge_output_tokens", res["output_tokens"])
        ctx.commit()


def agreement(conn, reference: str = "claude", other: str = "jev") -> dict[str, dict[str, Any]]:
    """Per question, over posts both judges scored without error: n, raw agreement, Cohen's kappa, and the
    other judge's confusion against the reference (reference answer -> other answer -> count)."""
    rows = conn.execute("""SELECT a.*, b.rhetorical_questions AS b_rhetorical_questions, b.contrastive_reframing AS b_contrastive_reframing,
        b.rule_of_three AS b_rule_of_three, b.opening AS b_opening, b.closing AS b_closing, b.structure AS b_structure,
        b.personal_experience AS b_personal_experience, b.signposting AS b_signposting
        FROM judgements a JOIN judgements b ON b.post_id=a.post_id AND b.judge=? AND b.error IS NULL
        WHERE a.judge=? AND a.error IS NULL""", (other, reference)).fetchall()
    out: dict[str, dict[str, Any]] = {}
    for q, opts in QUESTIONS.items():
        pairs = [(r[q], r["b_" + q]) for r in rows]
        n = len(pairs)
        if not n:
            out[q] = {"n": 0, "agreement": None, "kappa": None, "confusion": {}}
            continue
        agree = sum(1 for a, b in pairs if a == b) / n
        pa = {o: sum(1 for a, _ in pairs if a == o) / n for o in opts}
        pb = {o: sum(1 for _, b in pairs if b == o) / n for o in opts}
        pe = sum(pa[o] * pb[o] for o in opts)
        kappa = (agree - pe) / (1 - pe) if pe < 1 else None
        conf: dict[str, dict[str, int]] = {o: {o2: 0 for o2 in opts} for o in opts}
        for a, b in pairs:
            if a in conf and b in conf[a]:
                conf[a][b] += 1
        out[q] = {"n": n, "agreement": agree, "kappa": kappa, "confusion": conf}
    return out

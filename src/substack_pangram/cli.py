"""Command-line entry point. Each subcommand is one idempotent pipeline stage and records a run."""
from __future__ import annotations

import json
import logging

import typer

from . import classify as classify_mod
from . import detect as detect_mod
from . import enrich, export as export_mod, sample
from .context import Ctx

app = typer.Typer(help="Random-sample census of Substack's Pangram AI-detection results", no_args_is_help=True)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("urllib3").setLevel(logging.WARNING)
log = logging.getLogger("substack_pangram")


def _run(stage: str, fn, **kwargs):
    ctx = Ctx(stage, kwargs)
    log.info("run %d: %s %s", ctx.run_id, stage, kwargs)
    try:
        result = fn(ctx, **kwargs)
    except KeyboardInterrupt:
        ctx.finish("interrupted")
        raise typer.Exit(130)
    except Exception:
        ctx.finish("error")
        raise
    log.info("run %d done: %s", ctx.run_id, ctx.counts)
    ctx.finish()
    return result


@app.command()
def init() -> None:
    """Create the database and raw store; show credential status."""
    ctx = Ctx("init")
    typer.echo(f"db: {ctx.settings.path('db')}\nraw: {ctx.settings.path('raw')}\nconfig hash: {ctx.settings.config_hash()}")
    typer.echo("; ".join(f"{k}: {'set' if v else 'missing'}" for k, v in ctx.creds.items()))
    ctx.finish()


@app.command()
def frontier() -> None:
    """The highest post id visible in recency-ranked site search (upper bound for a new wave)."""
    def fn(ctx: Ctx, **_):
        hi, per_query = sample.frontier(ctx)
        typer.echo(json.dumps({"frontier": hi, "per_query": per_query}))
    _run("frontier", fn)


@app.command()
def draw(n: int = typer.Option(..., help="Number of ids to draw"),
         id_min: int | None = typer.Option(None, help="Lower bound (default: settings.frame.id_min)"),
         id_max: int | None = typer.Option(None, help="Upper bound (default: the live frontier)"),
         seed: int | None = typer.Option(None, help="Random seed (default: fresh; recorded in waves)"),
         note: str | None = typer.Option(None)) -> None:
    """Create a wave: n distinct random post ids, skipping ids already in the frame."""
    _run("draw", lambda ctx, **kw: sample.draw(ctx, **kw), n=n, id_min=id_min, id_max=id_max, seed=seed, note=note)


@app.command()
def screen(limit: int | None = None, wave: int | None = typer.Option(None, help="Only this wave")) -> None:
    """Stage 1: by-id for every pending frame id; stores posts and publications."""
    _run("screen", lambda ctx, limit=None, wave=None: sample.screen(ctx, limit, wave), limit=limit, wave=wave)


@app.command()
def detect(limit: int | None = None, refresh: bool = typer.Option(False, help="Re-request posts that already have a result"),
           extra: bool = typer.Option(False, help="Scan the extra posts chosen by `extra` instead of the sampled posts")) -> None:
    """Stage 2: the stored Pangram result for every eligible post. Paced at settings.detect.interval_seconds."""
    _run("detect", detect_mod.detect, limit=limit, refresh=refresh, extra=extra)


@app.command()
def profiles(limit: int | None = None, refresh: bool = False, reparse: bool = typer.Option(False, help="Re-map stored profile responses; no requests")) -> None:
    """Stage 3: author public profiles for sampled publications (followers, bestseller tier, leaderboard category)."""
    _run("profiles", lambda ctx, limit=None, refresh=False, reparse=False: enrich.profiles(ctx, limit, refresh, reparse), limit=limit, refresh=refresh, reparse=reparse)


@app.command()
def categories(max_pages: int | None = None) -> None:
    """Stage 3: every category leaderboard, paged to the end, as a category lookup."""
    _run("categories", lambda ctx, max_pages=None: enrich.categories(ctx, max_pages), max_pages=max_pages)


@app.command()
def archive(limit: int | None = None, refresh: bool = False, update: bool = typer.Option(False, help="Refetch newest pages of crawled archives until nothing new")) -> None:
    """Stage 3: each sampled publication's archive across the window either side of the cutoff (posting frequency)."""
    _run("archive", enrich.archive, limit=limit, refresh=refresh, update=update)


@app.command()
def bodies(limit: int | None = None, refresh: bool = False) -> None:
    """Stage 5: full post records with body text for every scanned post."""
    _run("bodies", enrich.bodies, limit=limit, refresh=refresh)


@app.command()
def extra(per_publication: int | None = None, min_recent: int | None = None, seed: int | None = None) -> None:
    """Choose extra post-cutoff posts per sampled publication for detection (then run `detect --extra`)."""
    _run("extra", detect_mod.pick_extra, per_publication=per_publication, min_recent=min_recent, seed=seed)


@app.command()
def features(limit: int | None = None, refresh: bool = False) -> None:
    """Stage 6: programmatic text features for every scanned post with a full body (no requests)."""
    from . import features as features_mod
    _run("features", features_mod.features, limit=limit, refresh=refresh)


@app.command()
def judge(limit: int | None = None, refresh: bool = False, judge_name: str = typer.Option("claude", "--judge", help="claude | jev"),
          extend: bool = typer.Option(False, "--extend", help="jev only: score every eligible post, not just the subsample")) -> None:
    """Stage 7: pick the judged subsample if not yet picked, then score it against docs/judge-rubric.md."""
    from . import judge as judge_mod
    _run("judge", judge_mod.judge, limit=limit, refresh=refresh, judge_name=judge_name, extend=extend)


@app.command()
def classify(limit: int | None = None, refresh: bool = typer.Option(False, help="Re-classify publications that already have a result")) -> None:
    """Stage 4: assign each sampled publication a Substack category with Claude (see settings.classify)."""
    _run("classify", lambda ctx, limit=None, refresh=False: classify_mod.classify(ctx, limit, refresh), limit=limit, refresh=refresh)


@app.command()
def validate(per_category: int | None = typer.Option(None, help="Ranked publications per category (default settings.classify.validate_per_category)"),
             refresh: bool = False, seed: int | None = None) -> None:
    """Blind check of the classifier against leaderboard publications outside the sample."""
    _run("validate", lambda ctx, per_category=None, refresh=False, seed=None: classify_mod.validate(ctx, per_category, refresh, seed),
         per_category=per_category, refresh=refresh, seed=seed)


@app.command()
def export() -> None:
    """Write the site's JSON data files from the database."""
    def fn(ctx: Ctx, **_):
        s = export_mod.export(ctx)
        typer.echo(json.dumps({k: s[k] for k in ("frame", "published", "population", "outcomes", "bands", "fully_ai", "any_ai")}, indent=1))
    _run("export", fn)


@app.command()
def status() -> None:
    """Counts: frame, posts, detections by outcome, runs."""
    ctx = Ctx("status")
    c = ctx.conn
    typer.echo("frame: " + ", ".join(f"{r[0]}={r[1]}" for r in c.execute("SELECT status, COUNT(*) FROM frame GROUP BY 1")))
    typer.echo(f"posts: {c.execute('SELECT COUNT(*) FROM posts').fetchone()[0]}, in population: {c.execute('SELECT COUNT(*) FROM posts WHERE post_date >= ?', (ctx.cutoff,)).fetchone()[0]}")
    typer.echo("detections: " + ", ".join(f"{r[0]}={r[1]}" for r in c.execute("SELECT COALESCE(type, 'http_' || http_status), COUNT(*) FROM detections GROUP BY 1")))
    typer.echo(f"publications: {c.execute('SELECT COUNT(*) FROM publications').fetchone()[0]}, profiled: {c.execute('SELECT COUNT(*) FROM publications WHERE profile_fetched_at IS NOT NULL').fetchone()[0]}")
    typer.echo(f"category rankings: {c.execute('SELECT COUNT(*) FROM category_rankings').fetchone()[0]}")
    typer.echo(f"archives: {c.execute('SELECT COUNT(*) FROM publications WHERE archive_fetched_at IS NOT NULL').fetchone()[0]} publications, {c.execute('SELECT COUNT(*) FROM archive_posts').fetchone()[0]} posts")
    typer.echo(f"requests logged: {c.execute('SELECT COUNT(*) FROM fetch_log').fetchone()[0]}")
    for r in c.execute("SELECT id, stage, started_at, status, counts_json FROM runs ORDER BY id DESC LIMIT 8"):
        typer.echo(f"  run {r[0]} {r[1]} {r[2]} {r[3]} {r[4] or ''}")
    ctx.finish()

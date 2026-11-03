# substack-pangram

A random-sample census of what Substack's AI detector reports across the platform. Substack runs every
post published since 21 July 2026 through Pangram and stores the result; this project draws post ids at
random, screens them, collects the stored detection result for each eligible post, and publishes the
aggregate picture with a companion site. See `PLAN.md` for the design and the verified endpoint behaviour.

## Setup

```bash
uv sync
# credentials (never committed): ~/.config/substack-publish/.env with COOKIES_STRING (a logged-in
# Substack session cookie string; the detection fields are only served to logged-in requests)
uv run substack-pangram init
```

## Pipeline

```bash
uv run substack-pangram frontier                 # current highest post id (upper bound of the frame)
uv run substack-pangram draw --n 5000            # a wave: random post ids in [id_min, frontier], seeded
uv run substack-pangram screen                   # stage 1: by-id for every pending id -> posts, publications
uv run substack-pangram detect                   # stage 2: stored Pangram result for every eligible post (slow by design)
uv run substack-pangram profiles                 # stage 3: author profiles -> followers, bestseller tier, category
uv run substack-pangram categories               # stage 3: category leaderboards -> category lookup
uv run substack-pangram export                   # JSON for the site (site/src/data)
uv run substack-pangram status
```

Every stage is idempotent and records a row in `runs` with the config hash; every HTTP request is in
`fetch_log`; every raw response is in `data/raw/`. Interrupt a stage and rerun the same command to resume.

## Politeness

One request a second at most, a single identified User-Agent with a contact address, exponential backoff
that honours `Retry-After`, no paywall circumvention, and the detection endpoint paced at one request per
six seconds, a quarter of the observed limit. A 5,000-id wave costs about 5,000 screen requests (an hour
and a half) and, at the observed yield, about 1,000 detection requests (an hour and forty minutes).

## Site

`site/` is an Observable Framework app fed by `substack-pangram export`. `cd site && npm install && npm run dev`
to preview; the Dockerfile builds the static site and serves it with Caddy (Railway).

## License

Code is MIT. The text, figures and exported data of the companion site are CC BY 4.0.

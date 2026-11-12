"""SQLite schema and small data-access helpers.

Design notes:
- `frame` is the sampling frame: one row per drawn post id, with what the screen found. It is the
  denominator for everything; nothing enters `posts` without a frame row (except nothing: all stages
  work from the frame).
- `posts` and `publications` are keyed by Substack's own ids (no surrogate keys needed: every post in
  this study is reached by id).
- `detections` holds the stored Pangram result exactly as the reader-facing endpoint returned it, one
  row per post, refreshed in place when re-requested (the previous raw response stays in the raw store).
- Raw responses are referenced by `*_ref` columns pointing into the RawStore.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY,
  stage TEXT NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  config_hash TEXT NOT NULL,
  git_sha TEXT,
  args_json TEXT,
  counts_json TEXT,
  status TEXT
);

CREATE TABLE IF NOT EXISTS waves (
  id INTEGER PRIMARY KEY,
  created_at TEXT NOT NULL,
  run_id INTEGER REFERENCES runs(id),
  id_min INTEGER NOT NULL,
  id_max INTEGER NOT NULL,
  seed INTEGER NOT NULL,
  n INTEGER NOT NULL,
  frontier_json TEXT,           -- how id_max was found (query -> max id seen)
  note TEXT
);

CREATE TABLE IF NOT EXISTS frame (
  post_id INTEGER PRIMARY KEY,  -- the drawn Substack post id
  wave_id INTEGER NOT NULL REFERENCES waves(id),
  draw_order INTEGER NOT NULL,  -- position in the wave's random draw
  status TEXT NOT NULL,         -- pending | published | missing | blocked | error
  http_status INTEGER,
  screened_at TEXT,
  run_id INTEGER REFERENCES runs(id),
  raw_ref TEXT
);
CREATE INDEX IF NOT EXISTS frame_status ON frame(status);

CREATE TABLE IF NOT EXISTS publications (
  substack_id INTEGER PRIMARY KEY,
  host TEXT,
  subdomain TEXT,
  custom_domain TEXT,
  name TEXT,
  hero_text TEXT,
  author_name TEXT,
  author_handle TEXT,
  author_id INTEGER,
  language TEXT,
  type TEXT,
  created_at_substack TEXT,
  first_post_date TEXT,
  free_subscriber_magnitude INTEGER,   -- freeSubscriberCountOrderOfMagnitude (10^n)
  ranking_detail TEXT,                 -- e.g. "Launched a year ago", "Top 50 in Technology"
  ranking_detail_free TEXT,
  tier INTEGER,
  author_bestseller_tier INTEGER,
  has_podcast INTEGER,
  payments_state TEXT,
  is_personal_mode INTEGER,
  explicit INTEGER,
  first_seen_run INTEGER REFERENCES runs(id),
  raw_ref TEXT,
  -- stage 3: author public profile
  profile_fetched_at TEXT,
  profile_status INTEGER,
  profile_follower_count INTEGER,
  profile_bestseller_tier INTEGER,
  leaderboard_category_id TEXT,
  leaderboard_category_name TEXT,
  leaderboard_json TEXT,
  profile_raw_ref TEXT,
  -- stage 3: archive crawl for posting frequency
  archive_fetched_at TEXT,
  archive_pages INTEGER,
  archive_posts INTEGER,         -- posts stored from the window
  archive_reached_start INTEGER, -- 1 = paged back past the window start (or to the first post); 0 = hit max_pages or an error
  archive_error TEXT
);

CREATE TABLE IF NOT EXISTS archive_posts (
  post_id INTEGER PRIMARY KEY,  -- Substack post id; may coincide with a sampled post
  publication_id INTEGER NOT NULL REFERENCES publications(substack_id),
  post_date TEXT,
  type TEXT,
  audience TEXT,
  wordcount INTEGER,
  reaction_count INTEGER,
  comment_count INTEGER,
  restack_count INTEGER,
  is_ai_generated_text INTEGER,
  is_ai_detection_disabled INTEGER,
  fetched_at TEXT,
  raw_ref TEXT
);
CREATE INDEX IF NOT EXISTS archive_posts_pub ON archive_posts(publication_id, post_date);

CREATE TABLE IF NOT EXISTS posts (
  substack_post_id INTEGER PRIMARY KEY REFERENCES frame(post_id),
  publication_id INTEGER REFERENCES publications(substack_id),
  slug TEXT,
  canonical_url TEXT,
  title TEXT,
  subtitle TEXT,
  description TEXT,
  post_date TEXT,
  updated_at TEXT,
  type TEXT,                    -- newsletter | podcast | thread | video | ...
  audience TEXT,                -- everyone | only_paid | only_subscribers | founding
  wordcount INTEGER,
  language TEXT,
  section_name TEXT,
  reaction_count INTEGER,
  comment_count INTEGER,
  child_comment_count INTEGER,
  restack_count INTEGER,
  cover_image TEXT,
  has_voiceover INTEGER,
  podcast_duration REAL,
  has_video INTEGER,
  bylines_json TEXT,            -- [{id, name, handle}]
  tags_json TEXT,               -- [tag]
  is_ai_generated_text INTEGER, -- Substack's stored badge flag: 1 only at fraction_ai == 1; NULL = key absent
  is_ai_detection_disabled INTEGER,
  metadata_fetched_at TEXT,
  raw_ref TEXT
);
CREATE INDEX IF NOT EXISTS posts_date ON posts(post_date);
CREATE INDEX IF NOT EXISTS posts_pub ON posts(publication_id);

CREATE TABLE IF NOT EXISTS detections (
  substack_post_id INTEGER PRIMARY KEY REFERENCES posts(substack_post_id),
  fetched_at TEXT NOT NULL,
  run_id INTEGER REFERENCES runs(id),
  http_status INTEGER,
  type TEXT,                    -- success | error | disabled | pending | (null on transport failure)
  header TEXT,                  -- Substack's label, e.g. "Partially AI-assisted text", "Subscription required"
  details TEXT,
  fraction_ai REAL,
  fraction_ai_assisted REAL,
  fraction_human REAL,
  can_disable INTEGER,
  disclosure_text TEXT,         -- the writer's "How I make this" statement, if any
  raw_ref TEXT
);

CREATE TABLE IF NOT EXISTS post_bodies (
  -- Stage 5: the full post record (body_html included) for every scanned post, fetched after the census so the
  -- engagement counts have had time to settle. The body itself stays in the raw store and is never exported.
  substack_post_id INTEGER PRIMARY KEY REFERENCES posts(substack_post_id),
  fetched_at TEXT NOT NULL,
  run_id INTEGER REFERENCES runs(id),
  http_status INTEGER,
  body_chars INTEGER,           -- length of body_html
  body_words INTEGER,           -- words in the extracted plain text
  wordcount INTEGER,            -- Substack's own count, for comparison
  truncated INTEGER,            -- 1 when the response carries a paywall preview rather than the full body
  reaction_count INTEGER,       -- counts at this (later) fetch
  comment_count INTEGER,
  restack_count INTEGER,
  is_ai_generated_text INTEGER,
  is_ai_detection_disabled INTEGER,
  error TEXT,
  raw_ref TEXT
);

CREATE TABLE IF NOT EXISTS post_features (
  -- Stage 6: programmatic text features of every scanned post with a full body (see features.py). One row per
  -- post per feature-set version; rates are per 1,000 words unless named otherwise.
  substack_post_id INTEGER NOT NULL REFERENCES posts(substack_post_id),
  version TEXT NOT NULL,
  computed_at TEXT NOT NULL,
  language TEXT,
  words INTEGER, sentences INTEGER, paragraphs INTEGER,
  mean_sentence_words REAL, sd_sentence_words REAL, cv_sentence_words REAL,
  mean_paragraph_words REAL, share_one_sentence_paragraphs REAL,
  em_dash_per_k REAL, en_dash_per_k REAL, colon_per_k REAL, semicolon_per_k REAL, question_per_k REAL, exclamation_per_k REAL,
  parenthesis_per_k REAL, quote_per_k REAL, numeral_per_k REAL,
  bullets_per_k REAL, headings_per_k REAL, bold_per_k REAL, italic_per_k REAL, links_per_k REAL, blockquotes_per_k REAL, images INTEGER,
  emoji_per_k REAL, tells_per_k REAL, tells_json TEXT, mattr REAL,
  contractions_per_k REAL, first_person_per_k REAL, second_person_per_k REAL, conj_start_per_k REAL,
  title_words INTEGER, title_colon INTEGER, title_number INTEGER, title_question INTEGER, title_caps_words INTEGER,
  PRIMARY KEY (substack_post_id, version)
);

CREATE TABLE IF NOT EXISTS judge_sample (
  -- Stage 7: the seeded subsample of scanned posts (per population) sent to the stylistic judges.
  post_id INTEGER PRIMARY KEY REFERENCES posts(substack_post_id),
  population TEXT NOT NULL,         -- human | ai | mixed
  seed INTEGER,
  picked_at TEXT NOT NULL,
  run_id INTEGER REFERENCES runs(id)
);

CREATE TABLE IF NOT EXISTS judgements (
  -- One row per post per judge: the rubric answers (docs/judge-rubric.md) as returned.
  post_id INTEGER NOT NULL REFERENCES posts(substack_post_id),
  judge TEXT NOT NULL,              -- claude | jev
  model TEXT,
  effort TEXT,
  rhetorical_questions TEXT, contrastive_reframing TEXT, rule_of_three TEXT, opening TEXT, closing TEXT,
  structure TEXT, personal_experience TEXT, signposting TEXT,
  confidence_json TEXT,
  prompt_hash TEXT,
  input_words INTEGER,
  request_id TEXT, input_tokens INTEGER, output_tokens INTEGER, stop_reason TEXT,
  error TEXT,
  created_at TEXT NOT NULL,
  run_id INTEGER REFERENCES runs(id),
  PRIMARY KEY (post_id, judge)
);

CREATE TABLE IF NOT EXISTS extra_detections (
  -- Results for extra_scans posts, same columns as detections; kept apart because those posts are not census
  -- population and detections references posts.
  substack_post_id INTEGER PRIMARY KEY REFERENCES extra_scans(post_id),
  fetched_at TEXT NOT NULL,
  run_id INTEGER REFERENCES runs(id),
  http_status INTEGER,
  type TEXT,
  header TEXT,
  details TEXT,
  fraction_ai REAL,
  fraction_ai_assisted REAL,
  fraction_human REAL,
  can_disable INTEGER,
  disclosure_text TEXT,
  raw_ref TEXT
);

CREATE TABLE IF NOT EXISTS extra_scans (
  -- Extra detection requests beyond the sampled post: up to settings.extra.per_publication post-cutoff newsletter
  -- posts per sampled publication, drawn with a seed from its archive, so publications can be bucketed by how
  -- consistently they are labelled. Results land in detections; these posts are not census population.
  post_id INTEGER PRIMARY KEY,
  publication_id INTEGER NOT NULL,
  post_date TEXT,
  seed INTEGER,
  picked_at TEXT NOT NULL,
  run_id INTEGER REFERENCES runs(id)
);

CREATE TABLE IF NOT EXISTS categories (
  id TEXT PRIMARY KEY,          -- integer ids plus the string 'podcast'
  name TEXT,
  slug TEXT,
  fetched_at TEXT
);

CREATE TABLE IF NOT EXISTS category_rankings (
  category_id TEXT NOT NULL REFERENCES categories(id),
  publication_id INTEGER NOT NULL,
  rank INTEGER NOT NULL,        -- 1-based position in the leaderboard
  page INTEGER NOT NULL,
  fetched_at TEXT NOT NULL,
  run_id INTEGER REFERENCES runs(id),
  pub_json TEXT,                -- the listing's publication object, trimmed (name, subdomain, magnitude, tier)
  PRIMARY KEY (category_id, publication_id)
);

CREATE TABLE IF NOT EXISTS classifications (
  publication_id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL,                 -- 'sample' (a sampled publication) | 'check' (a leaderboard publication used to validate)
  truth_category_name TEXT,           -- the leaderboard category, when Substack ranks the publication
  category_name TEXT,                 -- the classifier's primary category (one of the 33 leaderboard names)
  secondary_category_name TEXT,
  confidence REAL,
  rationale TEXT,
  model TEXT,
  effort TEXT,
  prompt_hash TEXT,
  input_hash TEXT,
  input_posts INTEGER,
  request_id TEXT,
  input_tokens INTEGER,
  output_tokens INTEGER,
  stop_reason TEXT,
  error TEXT,
  dossier_raw_ref TEXT,               -- the dossier text sent to the model
  created_at TEXT NOT NULL,
  run_id INTEGER REFERENCES runs(id)
);

CREATE TABLE IF NOT EXISTS fetch_log (
  id INTEGER PRIMARY KEY,
  run_id INTEGER REFERENCES runs(id),
  url TEXT NOT NULL,
  status INTEGER,
  elapsed_ms INTEGER,
  attempts INTEGER,
  error TEXT,
  fetched_at TEXT NOT NULL
);
"""


# Columns added after the first release; applied with ALTER TABLE so existing databases keep working.
MIGRATIONS = [
    ("publications", "profile_subscriber_count", "INTEGER"),    # subscriberCountNumber: total subscribers, rounded to two figures
    ("publications", "profile_subscriber_string", "TEXT"),      # subscriberCountString, e.g. "4.3K+ subscribers"
    ("publications", "profile_free_subscriber_floor", "INTEGER"),  # rough_num_free_subscribers_int: 10, 100, 1000, ... (a floor)
    ("publications", "profile_bio", "TEXT"),
    ("publications", "archive_updated_at", "TEXT"),            # last `archive --update` pass (newest pages refetched)
]


def migrate(conn: sqlite3.Connection) -> None:
    for table, col, typ in MIGRATIONS:
        have = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
        if col not in have:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
    conn.commit()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=60)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    migrate(conn)
    return conn


def start_run(conn: sqlite3.Connection, stage: str, config_hash: str, git_sha: str | None, args: dict) -> int:
    cur = conn.execute(
        "INSERT INTO runs(stage, started_at, config_hash, git_sha, args_json, status) VALUES (?,?,?,?,?,?)",
        (stage, now(), config_hash, git_sha, json.dumps(args, default=str), "running"),
    )
    conn.commit()
    return int(cur.lastrowid)


def finish_run(conn: sqlite3.Connection, run_id: int, counts: dict, status: str = "ok") -> None:
    conn.execute("UPDATE runs SET finished_at=?, counts_json=?, status=? WHERE id=?", (now(), json.dumps(counts), status, run_id))
    conn.commit()


def _upsert(conn: sqlite3.Connection, table: str, key: str, fields: dict[str, Any]) -> None:
    """Insert or update by primary key. Non-null values overwrite; null values leave existing data alone."""
    cols = list(fields)
    sets = ", ".join(f"{c}=COALESCE(excluded.{c}, {table}.{c})" for c in cols if c != key)
    conn.execute(
        f"INSERT INTO {table}({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))}) ON CONFLICT({key}) DO UPDATE SET {sets}",
        [fields[c] for c in cols],
    )


def upsert_publication(conn: sqlite3.Connection, fields: dict[str, Any]) -> None:
    _upsert(conn, "publications", "substack_id", fields)


def upsert_post(conn: sqlite3.Connection, fields: dict[str, Any]) -> None:
    _upsert(conn, "posts", "substack_post_id", fields)


def set_detection(conn: sqlite3.Connection, fields: dict[str, Any], table: str = "detections") -> None:
    """Detections are replaced wholesale: a re-request is a new observation of the stored result."""
    assert table in ("detections", "extra_detections")
    cols = list(fields)
    conn.execute(f"INSERT OR REPLACE INTO {table}({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [fields[c] for c in cols])

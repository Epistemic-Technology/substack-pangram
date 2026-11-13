# AI on Substack: a random-sample survey of Pangram results

Status: design agreed 2026-11-03; pipeline implemented and piloted the same day (wave 1: 300 ids). Wave 2 (20,000 ids, drawn 2026-11-03, all stages done 2026-11-04 16:23 EST, 25.7 h): 9,747 published, 3,644 in population; detection 2,587 scanned / 339 disabled / 331 gated / 220 too short / 200 video; 3,614 profiles; archives for 3,627 publications (22,316 pages, 337,668 archive posts); export: 25.9% fully AI, 41.4% any AI among 2,611 scanned. Wave 3 (20,000 ids, drawn 2026-11-04, duplicates rerolled, all stages done 2026-11-05 11:50 EST): 9,638 published; detection 2,561 scanned / 331 disabled; 3,378 profiles. Combined: 7,305 in population, 5,172 scanned, 26.5% fully AI, 49.7% any AI. The wave 3 archive crawl stopped after one page per publication because Substack dropped offset paging that morning (see section 6); fixed to cursor paging and refetched 2026-11-05 afternoon. Site not yet deployed.

## 1. Goal and principles

Estimate what Substack's own AI detector reports across the platform: the share of posts Substack labels
fully AI, AI-assisted, partially AI-assisted and human; the share of posts whose writers have disabled
detection; the share that is gated; and how these vary with publication size, category, language, post
type and time. Secondary question: did publications change their posting frequency around the 21 July
2026 rollout, and does the change differ for publications where AI was detected.

Prior work (searched 2026-11-03): Pangram's own July 2026 report (about a million posts from opt-in
Chrome-extension users across five platforms; Substack 21.9% any AI, ~10% fully AI) and Taylor Lorenz's
April 2026 bestsellers study (575 posts, top 25 per category, two-thirds no AI, Technology 28%). Both are
non-random, both pre-date the rollout, and neither reports the disabled share. Nothing else exists.

Principles, carried over from mc-lit-review:

- **A real sampling frame.** Post ids are sequential integers; a uniform draw over an id range is a
  uniform sample of posts (not of writers, not of feeds). Every drawn id is accounted for.
- **Measure what Substack serves.** The unit of analysis is the stored Pangram result as served to a
  logged-in reader, which is what the platform labels. We do not run our own detector and do not fetch
  bodies. The study therefore inherits Pangram's error profile, and says so.
- **Provenance for everything.** Every request is logged, every raw response stored, every stage records
  its run and the config hash.
- **Polite access.** One identified User-Agent with a contact address; at most one request a second
  across hosts; backoff honouring Retry-After; no paywall circumvention; the rate-limited detection
  endpoint paced at a quarter of its observed limit.
- **Config in the repo, credentials outside it.** The only credential is a logged-in session cookie,
  read from the same env file as mc-lit-review and the publish script.
- **Publish metadata and results, never bodies.** The site and the released data carry titles, links,
  metadata, flags and fractions.

## 2. What Substack exposes (verified 2026-10-31 to 2026-11-03)

| Endpoint | Auth | Returns | Notes |
|---|---|---|---|
| `substack.com/api/v1/posts/by-id/{id}` | optional | `{post, publication, publicationSettings}` | 404 draft/deleted/unpublished, 451 geoblocked. With cookie, `post.is_ai_generated_text` (true only at fraction_ai == 1) and `post.is_ai_detection_disabled`; both keys absent when unscanned or when the post is gated for this viewer. ~47% of random ids in the 189M–223M range resolve; ~19% are posts dated after the cutoff. No rate-limit trouble at 1/s beyond ~1% transient 429s. |
| `{host}/api/v1/pangram/detection/p-{id}` | cookie | `type, header, details, fraction_ai, fraction_ai_assisted, fraction_human, can_disable, disclosure{text}` | Served from Substack's store: ~200 ms, identical on repeat, pre-cutoff posts refused ("not eligible... before Jul 21, 2026, 11:30 AM EDT"). Labels (stepping on fraction_human at 0.01/0.1/0.5/0.9/0.99): Fully AI-assisted text / AI-assisted text / Partially AI-assisted text / Mostly Human-Written / Human-Written / Fully Human-Written. Error headers: "Subscription required", "Video isn't supported yet", "Not enough text" (4 of 40 in the pilot), "AI detection unavailable" (disabled). Rate-limited per account: 429 after ~20 calls in a minute, clearing within minutes. |
| `substack.com/api/v1/post/search?query=` | none | recency-ranked posts | Used only to find the id frontier. |
| `substack.com/api/v1/user/{handle}/public_profile` | none | `followerCount, bestseller_tier, leaderboardRanking{category_id, category_name}` | Category only for leaderboard-ranked publications. |
| `substack.com/api/v1/categories`, `/category/public/{id}/all?page=` | none | 33 categories; 21 pages x 25 publications each, 400 past the end | Category lookup for the ranked tier. |
| `{host}/api/v1/archive?sort=new&offset=&limit=` | optional | a publication's posts, newest first | With cookie, every post carries the stored flags. Used for posting frequency. |

The post page itself embeds the same post object in `<script id="preloads-json">` (the old
`window._preloads` form is gone); nothing here parses pages.

The publication object carries no category field. Category therefore comes from leaderboards and
profiles (ranked tier only); an LLM classification of unranked publications from name, tagline and
sampled titles is a possible later stage, as in mc-lit-review.

## 3. Pipeline

Stages are `substack-pangram` subcommands; each is idempotent, resumable and recorded.

1. **frontier**: highest post id among recency-ranked search results for a few common words.
2. **draw --n N**: a wave of N distinct random ids in [`frame.id_min`, frontier], seeded; ids already in
   the frame are skipped so waves accumulate without overlap. Lower bound 185,000,000: 0.29% of a
   15,242-post reference set of post-cutoff posts had lower ids (ids are assigned at draft time).
3. **screen**: by-id for every pending id, with cookie. Stores the post (metadata, engagement, stored
   flags), the publication, and the frame outcome (published / missing / blocked / error).
4. **detect**: the stored Pangram result for every published post dated at or after the cutoff, one
   request per 6 s, 5-minute cooldown on a surviving 429, stop after three. Podcasts and videos are
   requested too so their refusal is on record. Gated posts are requested once and recorded as gated.
5. **profiles**: author public profile per publication with an in-population post.
6. **categories**: all 33 leaderboards paged to the end (~700 requests, repeatable).
7. **archive**: the archive of each publication with an in-population post, paged back 105 days before the cutoff, with cookie,
   so posting frequency before and after can be compared on matched windows and every archived post's
   stored flag is known.
8. **export**: `site/src/data/{summary,posts,publications,methods}.json`.

Sizing for a 5,000-id wave: ~5,000 screen requests (1.5 h at 1/s on substack.com), ~950 in-population
posts, ~950 detection requests (1.6 h at 6 s), ~500 publications: ~500 profile requests and, at the
pilot's ten 20-post pages per publication (prolific publications dominate), ~5,000 archive pages (1.5 h).
About six hours of polite traffic in all, spread across stages that can run on separate days. Precision at that size: a 20% share has a 95% interval of about ±2.7 points among ~850 scanned.

## 4. Analysis population and outcomes

Population: frame ids that resolved to a published, public (`audience = everyone`) post dated at or after
`cutoff` (2026-07-21T15:30:00.000Z). Paywalled and subscriber-only posts were an outcome ("gated") until
2026-11-13 and are now out of scope: the result is never served to a non-subscriber, so they were only ever a
gap (8.7% of posts since the cutoff), and the study is of what readers can see. Each post in the population
has exactly one outcome: scanned, disabled, gated (now only stray 403s), unsupported, too_short,
not_eligible (should be empty), pending, error. Bands among scanned posts are Substack's own labels.
Headline estimates carry Wilson 95% intervals. Breakdowns: month, post type, audience, language,
subscriber magnitude, bestseller tier, leaderboard category (ranked tier only).

Posting frequency: posts per week in [cutoff − 105 d, cutoff) and [cutoff, cutoff + 105 d ∧ today), for
publications whose crawl reached the window start; log rate ratio with a 0.05 floor; compared between
publications with and without AI detected in their sampled posts, and by size.

Weighting: a random sample of posts weights publications by output. "What share of posts" is the
primary quantity. Per-writer statements need the publication-level table and should say so.

## 5. Storage

SQLite (`data/census.sqlite`): runs, waves, frame, posts, publications, detections, categories,
category_rankings, archive_posts, fetch_log. Raw responses content-addressed in `data/raw/`.

## 6. Known limitations

- **Archive paging changed 2026-11-05.** The archive endpoint silently stopped honouring `offset` (any offset above 0 returns `[]`, offset 0 still answers), so a crawl ends after one page with no error; Substack's own archive page now sends `paging=cursor&cursor=<base64 {"post_date"}>` and receives `{posts, nextCursor}`, limit at most 50. `substack.archive_page` follows the server's nextCursor (microsecond precision, so no ties are skipped); the repeated-ids guard in `enrich.archive` is what revealed the break. Stored raw pages from before the change are bare lists; `substack.archive_posts` accepts both shapes.

- Measures Pangram-as-deployed-by-Substack, not authorship. Pangram's documented false-positive and
  false-negative rates, and the many contested cases, apply.
- Gated posts (about 8% of the population) have no result for a non-subscriber; they are reported as a
  share, not imputed.
- The disabled share is itself an outcome of interest but makes the scanned share a conditional one.
- Ids below the lower bound and ids above the frontier at draw time are outside the frame.
- Notes are not covered (the detection endpoint handles comments, but the frame is posts).
- Category is known only for the ranked tier.
- The stored result reflects the post at scan time; edits after publication are not rescanned as far
  as we know.

## 7. Project layout

```
config/settings.yaml      replicable configuration (hashed into every run)
src/substack-pangram/             config, http, raw, db, context, substack, scope, sample, detect, enrich, export, cli
tests/                    scope rules, mappers, upsert semantics, wave drawing
site/                     Observable Framework companion site (Dockerfile + Caddy for Railway)
data/, runs/              local only (gitignored)
```

## 8. Decisions taken

- Separate project from mc-lit-review, same framework and credential file (2026-11-03).
- Two-stage screen (by-id, then detection) rather than detection on every id.
- Six-second spacing on the detection endpoint; everything else at one request a second.
- Posting frequency on matched 105-day windows (2026-11-03, added at Mike's request).

## Category classifier (stage 4, added 2026-11-04)

Substack exposes a publication's category only through the leaderboards (about 525 publications per category, roughly 16,000 in all), so only about 5% of sampled publications carry one. `classify` sends each sampled publication's dossier (name, tagline, author bio, language, and the titles/subtitles/descriptions of its 20 newest archive posts; never bodies) to Claude (`settings.classify.model`, effort low, structured output over the 33 leaderboard names) and stores a primary category, an optional secondary, a confidence and a one-sentence rationale in `classifications`. `validate` draws 10 ranked publications per category outside the sample (seeded), builds the same dossier from two live requests (newest archive page, by-id of the newest post) and classifies them blind; the export reports agreement, top-2 agreement, per-category precision/recall and a confusion matrix on the Methods page. Sampled publications that are ranked are included as extra checks. Cost: about 1,050 input and 95 output tokens per publication.

## Anonymisation before going public (requirement, 2026-11-04)

The goal is to describe the platform, not to embarrass writers. Before the site or the data release goes public: no publication names, hosts, author names or handles, post titles or post URLs on the site or in the released files; the Browse posts and By publication pages become aggregate-only or show opaque ids; the released dataset carries hashed publication and post ids with a salt kept private. The classifier dossiers and raw store stay private. Not done yet; the tailnet preview still shows names.

## Comparison analysis (stages 5 to 7, added 2026-11-12)

Three post populations from Substack's labels (fully human, fully AI, mixed = the four labels between) and two
publication bucketings (`bucket_flag` from the stored boolean flag on at least 5 post-cutoff archive posts;
`bucket_scan` from fraction labels on at least 3 scanned posts, filled in by the `extra` stage: 3 extra detection
requests per publication on free newsletter posts) are compared on length, engagement (posts at least 14 days old,
per post and per 1,000 subscribers), programmatic text features, title features, model-judged rhetorical features,
and publication posting rate, subscribers, age and paid share. Statistics (docs/statistics-primer.md): medians with
bootstrap intervals, Kruskal-Wallis gate, pairwise Mann-Whitney with Cliff's delta, chi-square with Cramér's V,
inverse-probability weights at the publication level; four pre-registered primary tests (word count, reactions,
posting rate after, subscribers) at 5%, everything else Benjamini-Hochberg at 0.05 with discovery / borderline /
none labels. Subscriber growth is deferred until profiles can be re-fetched (about February 2027).

- `bodies` (stage 5): the full post record by slug for every scanned post; body_html stays in the raw store and is
  never exported. Truncation is judged by body words < 0.8 x Substack's word count, not by `truncated_body_text`.
- `features` (stage 6, features.py, versioned): 35 measures per full English body of 200+ words; fixed "AI tell"
  vocabulary; rates per 1,000 words. Commits every 200 rows (one transaction over 5,000 rows starved the other
  stages on 2026-11-12).
- `judge` (stage 7, judge.py): docs/judge-rubric.md is the whole instruction set, fixed before scoring. Seeded
  subsample of 300 posts per population. Reference judge Claude (claude-opus-5-5, medium effort, structured output,
  about 2,300 input tokens a post). Second judge Jev (TypeSafe System One, jev-1.13.0, about 0.1 s and 3,000 tokens
  a post at $0.042 per million): the rubric is parsed into typed choice questions; agreement with Claude is reported
  per question and only questions at or above `judge.jev.min_agreement` (0.85) are extended to every eligible post
  (`judge --judge jev --extend`), reported uncorrected as exploratory.
- Results 2026-11-12 (5,172 scanned, 5,009 full bodies, 3,691 eligible English texts): all eight judged features
  separate the populations, strongest contrastive reframing (Cramér's V 0.35), rule of three, personal experience.
  Programmatic: human posts higher on first-person pronouns (delta +0.51), exclamation marks, parentheses,
  contractions, sentence and paragraph length, reactions (+0.39); AI posts higher on title length (-0.41), MATTR,
  headings, bold, colons. Em-dashes and the tell-word list are negligible. Jev agreement with Claude: structure
  89%, personal experience 91%, the six counting questions 64 to 77%, with disagreements almost all one ordinal
  step (Jev counts fewer instances) and agreement above 90% where Jev's confidence is 0.7 or more.
- Topic (added 2026-11-12 evening): AI share by classifier category (Wilson intervals, chi-square of label by
  category) and every post-level human-vs-AI effect recomputed as a stratified Cliff's delta over within-category
  pairs (compare.py `stratified_delta`, `per_stratum`; primer section 9b). Exploratory, outside the BH family.
  Business/Technology/Finance are majority fully-AI posts; Literature/Art/Humor under 11%. Sentence-level
  features keep their effect within topic; formatting features roughly halve; word count vanishes.
- Histograms (added 2026-11-13, merged into the single Comparisons page the same day; the quantile-curve
  cards are gone): every numeric test drawn as per-group histograms on shared bins from the export (`compare.py _histogram`: counts on a log axis with 24
  log-spaced integer bins to the pooled 99th percentile (word count, reactions per 1,000 subscribers; reactions,
  comments and restacks moved to a linear axis with one bin per count on 2026-11-13); rates on a linear axis with 40 bins to the pooled 95th
  percentile; zeros as a separate bar whenever they are 1%+ of values, clamped to the non-zero scale with the
  share in the row label; the overflow bar drawn translucent).
- Public posts only (2026-11-13): population restricted to `audience = everyone` (scope.py `in_population`).
  664 paywalled/subscriber-only posts since the cutoff are listed as out of scope; the Paywall comparison was
  empty by construction and is gone. Shares among scanned posts unchanged.
- Detection-off group (2026-11-13): posts whose writer disabled detection (672 public) get bodies and features
  (enrich.bodies now includes `detections.type = 'disabled'`), appear as a grey fourth row on every post-level
  histogram with uncorrected pairwise comparisons against each labelled group (`EXTRA_GROUPS`,
  `extra_pairwise`), are scored by Jev on the extended questions, and are placed by a resemblance score: an
  L2 logistic regression on the text features, human vs fully AI, 5-fold out-of-fold for the labelled groups
  (`compare.py looks_like`). All exploratory.
- Topic facets (2026-11-13): every post-level variable carries `by_category` blocks (same bins, own medians,
  pairwise with 100 bootstrap resamples, status exploratory) for the categories with 30+ scanned posts; the
  Comparisons page has a topic selector that redraws every post-level card.
- Glossary (2026-11-13): `site/src/glossary.md` ("Statistical glossary") with anchored entries;
  `components/glossary.js` `term(key, label)` renders dotted links with a hover definition, used in result
  tables and page prose.
- Vocabulary (2026-11-13): `vocab.py` computes at export time, from the stored bodies, MATTR-300 and the
  coverage share (post-level variables, scope `vocab`), rarefaction curves, pairwise Jaccard overlap and the
  human-vs-AI relative word lists (floor 1% of posts; 2% within a topic), overall and per large category;
  Comparisons page "Vocabulary" section with a d3-cloud relative word cloud and table. First numbers: at
  677k words AI posts have 25.0k distinct words to human posts' 33.1k; AI posts overlap less pairwise (9.5%
  vs 11.5%); pooled word lists are topic-flavoured (automation, workflows vs gonna, whilst).
- Split (2026-11-13): the Comparisons page became a sidebar section: overview (`comparisons.md`: intro, reading
  guide, at-a-glance δ chart) plus `compare-posts`, `compare-text`, `compare-judged`, `compare-topic`,
  `compare-publications`. The topic selector is a sticky bar on the two pages with post-level cards and is
  remembered in localStorage across pages. Framework's per-page table of contents is on ("On this page").
- Anonymity (2026-11-13): the "By publication" and "Browse posts" pages and their data files (posts.json,
  publications.json, which carried titles, names and links) are removed and no longer exported. The remaining
  exports (summary, methods, comparisons) carry no post or publication identifiers; the leaderboard category
  names and URLs in summary.json are Substack's public categories, not sampled publications.


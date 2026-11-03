---
title: Methods
---

# Methods

```js
const m = await FileAttachment("./data/methods.json").json();
const s = await FileAttachment("./data/summary.json").json();
```

## What is measured

Substack scans every post published on or after 21 July 2026 (11:30 EDT) with Pangram when it is published, stores the result, and serves it to logged-in readers who choose "Scan for AI text". This study reports those stored results. It therefore measures what Substack's detector says, not ground truth about authorship. That is the policy-relevant quantity, since it is what Substack labels, but it inherits Pangram's error profile, and it says nothing about AI use that Pangram does not flag.

## Sampling

Substack post ids are sequential integers assigned when a draft is created. A wave draws ids uniformly at random between a lower bound and the current frontier (the highest id visible in recency-ranked site search), and every drawn id is requested from Substack's by-id endpoint. Ids that belong to drafts, deleted posts and unpublished scheduled posts return 404 and are recorded as such. Posts dated before the cutoff are recorded but fall outside the analysis population. Because ids are assigned at draft time, a small share of posts published in the window carry ids below the lower bound (0.3% in a 15,000-post reference set); they are outside the frame.

```js
display(html`<ul>${s.waves.map((w) => html`<li>Wave ${w.id} (${w.created_at.slice(0, 10)}): ${w.n.toLocaleString()} ids in [${w.id_min.toLocaleString()}, ${w.id_max.toLocaleString()}], seed ${w.seed}</li>`)}</ul>`);
```

| Frame | Count |
|---|---|
| Ids drawn | ${s.frame.drawn.toLocaleString()} |
| Published post | ${s.frame.published.toLocaleString()} |
| No post (draft, deleted, unpublished) | ${s.frame.missing.toLocaleString()} |
| Blocked (HTTP 451) | ${s.frame.blocked.toLocaleString()} |
| Error | ${s.frame.error.toLocaleString()} |
| Still pending | ${s.frame.pending.toLocaleString()} |
| Published since the cutoff (the population) | ${s.population.toLocaleString()} |

## Outcomes

For each post in the population the detection endpoint returns one of: a result with three fractions (AI, AI-assisted, human) and Substack's label; "AI detection unavailable" when the writer has disabled it for that post; "Subscription required" for paid, subscriber-only and founding posts, which only answer to subscribers; "not supported" for podcasts and videos; "Not enough text" for posts too short for Pangram to score. Bands on this site are Substack's labels, not thresholds chosen here. The reader-facing badge and the stored boolean on the post object fire only at a fraction of exactly 1.0.

## Politeness

One request a second at most across all hosts, a single identified User-Agent with a contact address, exponential backoff honouring `Retry-After`, no paywall circumvention, and the detection endpoint paced at one request per ${m.settings.detect.interval_seconds} seconds. Requests logged: ${m.request_total.toLocaleString()}; by status: ${Object.entries(m.requests).map(([k, v]) => `${k}: ${v}`).join(", ")}.

## Publication context

Each sampled publication's public profile supplies the author's follower count, bestseller tier and, for publications on a category leaderboard, the category. The 33 category leaderboards (525 publications each) are crawled as a second category source. Category is therefore known only for the ranked tier.

## Replication

The code is a small Python package (`substack-pangram`) with one subcommand per stage, each idempotent and recorded with the configuration hash. Configuration hash for this export: <code>${m.config_hash}</code>. Runs:

```js
display(Inputs.table(m.runs.map((r) => ({...r, counts: JSON.stringify(r.counts)})), {columns: ["id", "stage", "started_at", "finished_at", "status", "counts"], rows: 30}));
```

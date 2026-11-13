---
title: Methods
---

# Methods

```js
import {statRow, pct} from "./components/charts.js";
import * as Plot from "npm:@observablehq/plot";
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
| Published since the cutoff | ${s.since_cutoff.toLocaleString()} |
| Of which paywalled or subscriber-only (out of scope) | ${s.paywalled.toLocaleString()} |
| Public and since the cutoff (the population) | ${s.population.toLocaleString()} |

## Outcomes

The population is public posts: Substack's `audience` field is `everyone`. Paid, subscriber-only and founding posts answer "Subscription required" to a non-subscriber, so they could only ever be a gap; they are recorded, counted above, and left out of every figure on this site (a change made on 2026-11-13; before that they were an outcome of their own, which changed no share among scanned posts). For each post in the population the detection endpoint returns one of: a result with three fractions (AI, AI-assisted, human) and Substack's label; "AI detection unavailable" when the writer has disabled it for that post; "not supported" for podcasts and videos; "Not enough text" for posts too short for Pangram to score. Bands on this site are Substack's labels, not thresholds chosen here. The reader-facing badge and the stored boolean on the post object fire only at a fraction of exactly 1.0.

## Politeness

One request a second at most across all hosts, a single identified User-Agent with a contact address, exponential backoff honouring `Retry-After`, no paywall circumvention, and the detection endpoint paced at one request per ${m.settings.detect.interval_seconds} seconds. Requests logged: ${m.request_total.toLocaleString()}; by status: ${Object.entries(m.requests).map(([k, v]) => `${k}: ${v}`).join(", ")}.

## Publication context

Each sampled publication's public profile supplies the author's follower count, bestseller tier, subscriber count (as Substack displays it, rounded to two figures) and, for publications on a category leaderboard, the category. The 33 category leaderboards (525 publications each) are crawled as a second category source. Substack's own category is therefore known only for the ranked tier.

## Category classifier

Because Substack publishes a category only for ranked publications, every sampled publication is also classified by ${c.model ?? "Claude"} into one of the same 33 categories from its name, tagline, author bio, language and the titles, subtitles and descriptions of its ${m.settings.classify.max_posts} newest posts. No post bodies are sent. The classifier is checked blind against publications whose category Substack does publish: ${c.checks_outside_sample.toLocaleString()} ranked publications drawn outside the sample (${m.settings.classify.validate_per_category} per category, seeded) plus ${c.checks_in_sample.toLocaleString()} sampled publications that happen to be ranked. The leaderboard category is never shown to the model.

```js
const c = s.classifier;
display(statRow([
  ["Publications classified", c.classified.toLocaleString(), `${pct(c.coverage.p)} of sampled posts have a category`],
  ["Blind checks", c.checks.toLocaleString(), "ranked publications, category withheld"],
  ["Agreement", pct(c.agreement.p), `${pct(c.agreement.lo)}–${pct(c.agreement.hi)}; ${pct(c.top2_agreement.p)} counting the second choice`],
  ["At confidence ≥ 0.8", pct(c.agreement_high_confidence.p), `n=${c.agreement_high_confidence.n}`]
]));
```

```js
{
  const cats = c.per_category.map((d) => d.category);
  display(Plot.plot({
    width: Math.min(width, 760), height: 760, marginLeft: 150, marginBottom: 150,
    x: {domain: cats, label: "Classifier's category", tickRotate: -60},
    y: {domain: cats, label: "Substack leaderboard category"},
    color: {scheme: "blues", type: "sqrt", label: "Publications", legend: true},
    marks: [
      Plot.cell(c.confusion, {x: "predicted", y: "truth", fill: "count", title: (d) => `${d.truth} → ${d.predicted}: ${d.count}`}),
      Plot.text(c.confusion.filter((d) => d.count > 0), {x: "predicted", y: "truth", text: "count", fill: (d) => d.count >= 6 ? "white" : "var(--theme-foreground)", fontSize: 10})
    ]
  }));
}
```

<div class="caption">Rows are what Substack says, columns what the classifier said; the diagonal is agreement. Off-diagonal mass shows which categories blur into each other (for example Finance and Crypto, or Culture and Literature).</div>

```js
display(Inputs.table(c.per_category, {
  columns: ["category", "checks", "correct", "recall", "top2_recall", "predicted", "precision", "sampled_publications"],
  header: {category: "Category", checks: "Checks", correct: "Agree", recall: "Recall", top2_recall: "Top-2 recall", predicted: "Predicted", precision: "Precision", sampled_publications: "Sampled pubs"},
  format: {recall: (d) => d == null ? "–" : pct(d), top2_recall: (d) => d == null ? "–" : pct(d), precision: (d) => d == null ? "–" : pct(d)},
  rows: 34
}));
```

<div class="caption">Recall: of the publications Substack files under a category, the share the classifier also put there. Precision: of the publications the classifier put in a category, the share Substack agrees with. "Sampled pubs" is how many sampled publications the classifier assigned to the category.</div>

## Replication

The code is a small Python package (`substack-pangram`) with one subcommand per stage, each idempotent and recorded with the configuration hash. Configuration hash for this export: <code>${m.config_hash}</code>. Runs:

```js
display(Inputs.table(m.runs.map((r) => ({...r, counts: JSON.stringify(r.counts)})), {columns: ["id", "stage", "started_at", "finished_at", "status", "counts"], rows: 30}));
```

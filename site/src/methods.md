---
title: Methods
---

# Methods

```js
import {statRow, pct} from "./components/charts.js";
import * as Plot from "npm:@observablehq/plot";
const m = await FileAttachment("./data/methods.json").json();
const s = await FileAttachment("./data/summary.json").json();
const cmp = await FileAttachment("./data/comparisons.json").json();
const c = s.classifier;
const jn = cmp.judged.counts;
const en = cmp.judged.extended.counts;
const sum = (o) => Object.values(o).reduce((a, b) => a + (b ?? 0), 0);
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

One request a second at most across all hosts, a single identified User-Agent with a contact address, exponential backoff honoring `Retry-After`, no paywall circumvention, and the detection endpoint paced at one request per ${m.settings.detect.interval_seconds} seconds. Requests logged: ${m.request_total.toLocaleString()}; by status: ${Object.entries(m.requests).map(([k, v]) => `${k}: ${v}`).join(", ")}.

## Publication context

Each sampled publication's public profile supplies the author's follower count, bestseller tier, subscriber count (as Substack displays it, rounded to two figures) and, for publications on a category leaderboard, the category. The 33 category leaderboards (525 publications each) are crawled as a second category source. Substack's own category is therefore known only for the ranked tier.

```js
display(Inputs.table(s.categories, {
  columns: ["name", "ranked", "publications", "posts", "scanned", "any_ai", "fully_ai"],
  header: {name: "Leaderboard", ranked: "Ranked pubs", publications: "Sampled pubs", posts: "Sampled posts", scanned: "Scanned", any_ai: "Any AI", fully_ai: "Fully AI"},
  format: {name: (d, i) => html`<a href="${s.categories[i].url}" target="_blank">${d}</a>`},
  sort: "posts", reverse: true, rows: 34
}));
```

<div class="caption">All ${s.categories.length} of Substack's category leaderboards, linked. "Ranked pubs" is the leaderboard length crawled; the other columns count the sample. Only ${s.categories.reduce((a, c) => a + c.publications, 0)} sampled publications appear on any leaderboard, which is why the site's topic breakdowns use the classifier below instead. Country leaderboards ("country: IT") are not treated as categories.</div>

Each sampled publication's archive is also paged back to 105 days before the cutoff, so that posting rates before and after Pangram arrived are measured on windows of equal length. With a logged-in session every archived post carries Substack's stored fully-AI flag.

## Publication groups and extra scans

Publications are grouped twice (the <a href="./compare-publications">Publications</a> page sets the two side by side). By the stored fully-AI flag, the planned grouping: ${cmp.definitions.bucket_flag_rule} By full scan labels, an exploratory check added later: ${cmp.definitions.bucket_scan_rule} One sampled post says little about a publication, so for the second grouping up to three further free newsletter posts per publication, drawn at random (seeded) from its archive since the cutoff, were sent to the detection endpoint at the same pace as the main sample. These extra scans are used only to place publications in groups; they are not part of the random sample and enter no platform-wide share.

## Post text and features

For every scanned post, and for public posts whose writer switched detection off, the full post record is fetched once. Bodies stay in a private store and are never exported; only derived measures leave it. Text comparisons cover ${cmp.definitions.text_scope.replace(/\.$/, "")}. A script computes 35 measures per post (lengths, punctuation, pronouns, formatting, a fixed list of <a href="#tell-words">"AI tell" words</a>, vocabulary diversity), with rates per 1,000 words. Engagement comparisons cover ${cmp.definitions.engagement_scope.replace(/\.$/, "").replace(/^P/, "p")}.

The detection-off posts have no label, so they are never tested as a population. They are shown beside the three labeled groups (${cmp.definitions.population_rule}) for comparison, with uncorrected pairwise figures.

<h3 id="tell-words">"AI tell" words</h3>

The tell-word rate counts the ${cmp.definitions.tell_words.length} words and phrases below. They are terms widely reported as over-used in language-model prose, and the list was fixed before any post was measured. Matching ignores case and requires whole words: "delve" does not match "delved", and "seamless" does not match "seamlessly", which has its own entry. Each term is counted separately, so a phrase also counts toward any listed term inside it ("a testament to" adds one to "testament" as well). The rate is the total count per 1,000 words; the per-term counts are kept in the data.

<p class="tell-list">${cmp.definitions.tell_words.map((t, i) => html`${i ? ", " : ""}<span style="white-space:nowrap">“${t}”</span>`)}</p>

## Judged features: two judges

Eight rhetorical features need a reader, not a script. They are defined in a rubric written before any post was scored (`docs/judge-rubric.md` in the repository); each is one multiple-choice question. Judges see the title and text only, never the label.

**Reference judge.** Claude Opus 5.5 (medium effort, structured output) scored a seeded random subsample of ${jn.human} posts from each labeled population, ${sum(jn).toLocaleString()} in all. Every judged-feature result that enters the significance tests comes from this judge. ${m.model_usage.rows.filter((d) => d.task === "Reference judge").slice(1).map((d) => `${d.calls} of the ${sum(jn).toLocaleString()} ${d.calls === 1 ? "was" : "were"} answered by ${d.model} through the API's automatic fallback.`).join(" ")}

**Jev's role.** Jev is TypeSafe's typed decision model (version jev-1.13.0, pinned). It generates no text: given the post and a set of typed choice questions, it returns a probability for each option. The rubric is parsed into those questions mechanically, so both judges work from the same definitions. Jev did two things in this study and nothing else:

1. *A second opinion on the subsample.* It scored the same ${sum(jn).toLocaleString()} posts, and its answers are compared with Claude's question by question (percentage agreement and Cohen's κ on the <a href="./compare-judged">Judged features</a> page). Agreement runs from ${pct(Math.min(...Object.values(cmp.judged.agreement).map((d) => d.agreement)))} to ${pct(Math.max(...Object.values(cmp.judged.agreement).map((d) => d.agreement)))}.
2. *Scale, where it earned it.* Questions on which Jev agreed with Claude at least ${(100 * cmp.judged.min_agreement).toFixed(0)}% of the time (${cmp.judged.extended.variables.length} of ${Object.keys(cmp.judged.agreement).length}, a bar fixed in the configuration before the comparison was run) were then scored by Jev on every eligible post: ${sum(en).toLocaleString()} posts, including ${(en.disabled ?? 0).toLocaleString()} with detection off. Those results repeat questions already tested on the subsample, so they are reported uncorrected, as a check on the subsample and as the only judged figures for the detection-off group.

Jev had no part in sampling, in the detection results (those are Substack's), in the category classifier, or in any primary test. Where the two judges disagree the site reports Claude's answer.

## Statistics

Four primary tests were named in advance and are read at 5% uncorrected: word count and reactions by post population, posting rate after the cutoff and subscribers by publication group. Every other test (${cmp.family.tests} at the last export) is in one Benjamini-Hochberg family at 0.05 and is labeled a discovery, borderline or no difference detected. Medians carry bootstrap intervals; group differences are Mann-Whitney tests with Cliff's δ, and categorical ones chi-square tests with Cramér's V. Topic-stratified figures, the detection-off comparisons, Jev's extended results, the vocabulary measures and the scan-label publication grouping are exploratory and outside the family. Each term is explained in the <a href="./glossary">Statistical glossary</a>.

## Anonymity

No post, publication or author is named or linked on this site, and the exported data files carry no post or publication identifiers. Leaderboard category names are Substack's public categories. Post bodies, the dossiers sent to the classifier and the raw responses stay private.

## Model use and cost

Every model call stores its model, request id and token counts, so cost can be reconstructed; dollar amounts were not logged. The table is rebuilt from those counts at every export and priced at list rates as of ${mu.prices_as_of} (${[...new Map(mu.rows.filter((d) => d.cost != null).map((d) => [d.model, d])).values()].map((d) => d.price_in === d.price_out ? `${d.model} at about $${d.price_in} per million tokens` : `${d.model} at $${d.price_in} per million input tokens and $${d.price_out} per million output tokens`).join("; ")}). The figures are estimates, not invoices.

```js
const mu = m.model_usage;
const usd = (d) => d == null ? "–" : `$${d.toFixed(2)}`;
display(Inputs.table([...mu.rows, {task: "Total", model: "", calls: mu.calls, input_tokens: null, output_tokens: null, cost: mu.cost}], {
  columns: ["task", "model", "calls", "input_tokens", "output_tokens", "cost"],
  header: {task: "Task", model: "Model", calls: "Calls", input_tokens: "Input tokens", output_tokens: "Output tokens", cost: "Estimated cost"},
  format: {cost: usd, input_tokens: (d) => d == null ? "" : d.toLocaleString(), output_tokens: (d) => d == null ? "" : d.toLocaleString()},
  align: {input_tokens: "right", output_tokens: "right", cost: "right"},
  width: {task: 300},
  select: false
}));
```

```js
{
  const per = (judge) => { const r = mu.rows.filter((d) => d.task.startsWith(judge) && d.cost != null); return r.reduce((a, d) => a + d.cost, 0) / r.reduce((a, d) => a + d.calls, 0); };
  const ref = per("Reference judge"), jev = per("Second judge");
  display(html`<p>Per post, the reference judge cost about ${(100 * ref).toFixed(1)} cents and Jev about ${(100 * jev).toFixed(3)} cents, roughly ${Math.round(ref / jev)} times less. Substack's own endpoints are free; the cost there is time, at the request pace given under Politeness.</p>`);
}
```

## Category classifier

Because Substack publishes a category only for ranked publications, every sampled publication is also classified by ${c.model ?? "Claude"} into one of the same 33 categories from its name, tagline, author bio, language and the titles, subtitles and descriptions of its ${m.settings.classify.max_posts} newest posts. No post bodies are sent. The classifier is checked blind against publications whose category Substack does publish: ${c.checks_outside_sample.toLocaleString()} ranked publications drawn outside the sample (${m.settings.classify.validate_per_category} per category, seeded) plus ${c.checks_in_sample.toLocaleString()} sampled publications that happen to be ranked. The leaderboard category is never shown to the model.

```js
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

---
title: Comparisons
---

# How labelled-AI, mixed and human posts differ

```js
import {statRow, pct} from "./components/charts.js";
import {variableCard, categoricalCard, deltaSummary, agreementTable, categoryShareChart, strataSummary, forestPlot, badge, fmt, fmtP} from "./components/compare.js";
import {term} from "./components/glossary.js";
const c = await FileAttachment("./data/comparisons.json").json();
const POPS = ["human", "mixed", "ai"];
const PL = c.definitions.populations;
const byScope = (scope) => c.post_level.variables.filter((v) => v.scope === scope);
const primaries = c.post_level.variables.filter((v) => v.primary);
```

Three populations of scanned posts, from Substack's own labels: **fully human** (Fully Human-Written), **fully AI** (Fully AI-assisted text), and **mixed** (the four labels between). This page asks how they differ on what can be measured without reading the posts: length, engagement, punctuation, formatting, vocabulary, and, for a judged subsample, rhetorical habits. Then the same question for publications, grouped by how consistently their posts are flagged.

Two cautions apply throughout. The label is Pangram's judgement, not ground truth, and the populations differ in topic and audience as well as authorship, so a difference is a correlation with the label, not an effect of AI. And for the text features there is a circularity: the detector may be reacting to the very feature being measured. The <a href="./methods">Methods</a> page and the statistics primer in the repository describe every method used here.

```js
display(statRow([
  ["Fully human posts", c.post_level.counts.human.toLocaleString(), `${c.post_level.text_counts.human.toLocaleString()} with full English text`],
  ["Mixed posts", c.post_level.counts.mixed.toLocaleString(), `${c.post_level.text_counts.mixed.toLocaleString()} with full English text`],
  ["Fully AI posts", c.post_level.counts.ai.toLocaleString(), `${c.post_level.text_counts.ai.toLocaleString()} with full English text`],
  ["Secondary tests", c.family.tests.toLocaleString(), `${c.family.discoveries} discoveries, ${c.family.borderline} borderline`]
]));
```

**Reading the results.** Every comparison reports the ${term("median")} per group with a ${term("bootstrap")} interval, then each pair of groups with ${term("cliffs_delta", "Cliff's δ")}, the ${term("prob_superiority", "probability")} that a random post from the first group exceeds one from the second, and a ${term("p_value", "p-value")} from the ${term("mann_whitney", "Mann-Whitney U test")}. Four tests were fixed in advance as ${term("primary")} (${c.primary.join(", ")}) and are reported at the 5% level; every other test is adjusted with ${term("bh", "Benjamini-Hochberg")} across all ${c.family.tests} secondary tests. Every term links to the <a href="./glossary">Statistical methods</a> page; hover for a short definition. ${badge("discovery")} means the adjusted p-value is below 0.05 and the effect-size interval excludes zero. ${badge("borderline")} means the raw p-value is below 0.05 but the adjusted one is not: a pattern that is there in the sample and that a hundred tests would also throw up by chance now and then. ${badge("none")} is an absence of evidence at this sample size, not evidence of absence.

## At a glance: fully human versus fully AI

```js
display(deltaSummary(c.post_level.variables, "human", "ai", PL, {width}));
```

<div class="caption">Cliff's δ for every post-level variable, fully human against fully AI. Positive means human posts score higher. Dark points are discoveries or significant primary tests, orange are borderline, grey are not distinguishable from zero. Bars are 95% bootstrap intervals.</div>

## Primary tests

```js
for (const v of primaries) display(variableCard(v, POPS, PL, {width: Math.min(width, 520)}));
```

<div class="caption">Word count is Substack's own count for every scanned post. Reactions are counted at least ${c.definitions.engagement_scope.match(/\d+/)?.[0]} days after publication (${c.post_level.engagement_counts.human.toLocaleString()} human, ${c.post_level.engagement_counts.mixed.toLocaleString()} mixed and ${c.post_level.engagement_counts.ai.toLocaleString()} AI posts had aged enough when their counts were refreshed). Mixed posts are longer than either extreme, which is partly mechanical: a long post has more room to carry both kinds of text.</div>

## Engagement

```js
for (const v of byScope("engagement").concat(byScope("engagement_subs")).filter((v) => !v.primary)) display(variableCard(v, POPS, PL, {width: Math.min(width, 520)}));
```

<div class="caption">Reactions per thousand subscribers uses the publication's subscriber count as shown on the author's profile, where it is visible. Many counts are zero, which the symlog axis keeps on the chart.</div>

## Text features

Measured by script on ${c.definitions.text_scope.toLowerCase()} Rates are per thousand words. The feature list was fixed before any comparison was run.

```js
for (const v of byScope("text")) display(variableCard(v, POPS, PL, {width: Math.min(width, 520)}));
```

<div class="caption">MATTR is the moving-average type-token ratio over 100-word windows: the share of distinct words, standardised so that it does not fall with length. The listed "AI tell" words are a fixed vocabulary of terms widely reported as over-used by language models; the per-term counts are in the released data.</div>

## Titles

```js
for (const v of byScope("titles")) display(variableCard(v, POPS, PL, {width: Math.min(width, 520)}));
for (const v of c.post_level.categorical.filter((v) => v.scope === "titles")) display(categoricalCard(v, POPS, PL, {width: Math.min(width, 520)}));
```

## Topic

```js
const t = c.topic;
const bigCats = t.categories.filter((d) => d.n >= t.min_posts);
display(statRow([
  ["Posts with a category", t.posts_with_category.toLocaleString(), `${pct(t.coverage)} of scanned posts`],
  ["Categories with 30+ posts", bigCats.length.toLocaleString(), `of ${t.categories.length}`],
  ["Label mix differs by category", t.test.p == null ? "–" : `p ${fmtP(t.test.p)}`, t.test.cramers_v == null ? "" : `Cramér's V ${fmt(t.test.cramers_v)}`]
]));
```

The populations differ in what they write about as well as how. Each publication carries a category from the classifier described on the <a href="./methods">Methods</a> page (one of Substack's 33 leaderboard categories; 64% exact and 81% top-two agreement with Substack's own placement on a blind check), so a stratum below is "publications the classifier put in Business", not a ground-truth topic.

### Share of posts labelled AI, by category

```js
display(categoryShareChart(t.categories, {width: Math.min(width, 640), minPosts: t.min_posts}));
```

<div class="caption">Share of scanned posts labelled Fully AI-assisted text, with 95% Wilson intervals, for categories with at least ${t.min_posts} posts. Posts were sampled uniformly, so these are shares of posts, not of publications.</div>

```js
display(categoryShareChart(t.categories, {width: Math.min(width, 640), minPosts: t.min_posts, key: "share_any_ai", ciKey: "ci_any_ai", label: "Share of posts with any AI label →"}));
```

<div class="caption">The same, for any label other than Fully Human-Written.</div>

### Holding topic fixed

```js
display(strataSummary(c.post_level.variables, PL, {width}));
```

<div class="caption">For every post-level variable, the overall human-versus-AI δ (grey) beside the within-topic δ (black): Cliff's δ computed only over pairs of posts whose publications share a category, each category weighted by its number of pairs. Bars are 95% bootstrap intervals for the within-topic figure. Where the two dots sit close together, topic mix does not explain the effect. Exploratory, outside the correction family.</div>

```js
for (const v of primaries) display(forestPlot(v, {width: Math.min(width, 560)}));
for (const v of c.post_level.variables.filter((x) => ["first_person_per_k", "title_words", "mattr", "exclamation_per_k"].includes(x.key))) display(forestPlot(v, {width: Math.min(width, 560)}));
```

<div class="caption">Per-category δ for the primary variables and the four largest text effects, for categories with at least ${t.strata_min} human and ${t.strata_min} AI posts. The dashed line is the pooled within-topic δ; counts are human/AI posts. A dark point has an interval that excludes zero.</div>

## Judged features

```js
const jn = c.judged.counts;
display(statRow([
  ["Judged posts", (jn.human + jn.mixed + jn.ai).toLocaleString(), `${jn.human} human, ${jn.mixed} mixed, ${jn.ai} AI`],
  ["Judge", "Claude Opus 5.5", "blind to the label; rubric in the repository"]
]));
```

Eight features that need a reader rather than a script, scored by a model on a seeded random subsample of posts from each population against a fixed rubric. The judge sees only the title and text. Each question is one multiple-choice answer; the shares below are compared with a chi-square test.

```js
if (jn.human + jn.mixed + jn.ai === 0) display(html`<p class="caption">The judged subsample has not been scored yet.</p>`);
else for (const v of c.judged.variables) display(categoricalCard(v, POPS, PL, {width: Math.min(width, 520)}));
```

### A second judge, and the full set

```js
display(agreementTable(c.judged.agreement, c.judged.min_agreement));
```

Scoring 900 posts with a frontier model is affordable; scoring every eligible post is not the best use of it. So the same rubric was given to a second, far cheaper judge, Jev, TypeSafe's typed decision model, which answers each question with a probability distribution over the options instead of generating text. It scored the same 900 posts first. The table shows how often it chose the same option as Claude on each question, with Cohen's κ (agreement beyond what the two judges' answer frequencies would produce by chance). Questions at or above ${(100 * c.judged.min_agreement).toFixed(0)}% agreement were then scored by Jev on every eligible post.

```js
const en = c.judged.extended.counts;
if (!c.judged.extended.variables.length) display(html`<p class="caption">No question has been extended yet.</p>`);
else {
  display(statRow([["Posts scored by Jev", (en.human + en.mixed + en.ai).toLocaleString(), `${en.human.toLocaleString()} human, ${en.mixed.toLocaleString()} mixed, ${en.ai.toLocaleString()} AI`]]));
  for (const v of c.judged.extended.variables) display(categoricalCard(v, POPS, PL, {width: Math.min(width, 520)}));
}
```

<div class="caption">These repeat questions already tested above on the reference subsample, on a larger set and with a noisier judge, so they are reported uncorrected and outside the correction family. Read them as a check on the subsample, not as new findings.</div>

## Publications

```js
const pf = c.publication_level.by_flag;
const BL = c.definitions.buckets_flag;
const BK = pf.groups;
display(statRow([
  ["Publications bucketed", pf.eligible.toLocaleString(), `of ${pf.all_publications.toLocaleString()} with archives`],
  ["Never flagged", pf.counts.never.toLocaleString(), `${pct(pf.weighted_shares.never)} weighted`],
  ["Sometimes flagged", pf.counts.sometimes.toLocaleString(), `${pct(pf.weighted_shares.sometimes)} weighted`],
  ["Always flagged", pf.counts.always.toLocaleString(), `${pct(pf.weighted_shares.always)} weighted`]
]));
```

Publications are grouped by Substack's stored fully-AI flag on their recent posts: ${c.definitions.bucket_flag_rule.toLowerCase()} The flag fires only at 100% AI, so "never flagged" publications may still use AI below that line. Because publications entered the sample through a random post, prolific ones are over-represented; weighted figures use 1/(posts after the cutoff) weights, and tests are on the unweighted rows.

```js
for (const v of pf.variables) display(variableCard(v, BK, BL, {width: Math.min(width, 520), weighted: true}));
```

<div class="caption">Posting rates are posts per week in the matched windows either side of the cutoff; the before-window figures cover publications that posted at least once before it. Age is days from the publication's creation to the cutoff.</div>

### By scanned labels

```js
const ps = c.publication_level.by_scan;
const SL = c.definitions.buckets_scan;
display(statRow([
  ["Publications with 3+ scans", ps.eligible.toLocaleString(), "sampled post plus extra scans"],
  ["Never any AI", ps.counts.never_ai.toLocaleString(), "every scanned post fully human"],
  ["Partly AI", ps.counts.partial.toLocaleString(), "labels vary"],
  ["Always fully AI", ps.counts.always_ai.toLocaleString(), "every scanned post fully AI"]
]));
```

A finer grouping from fraction-level labels: ${c.definitions.bucket_scan_rule.toLowerCase()} These buckets fill in as the extra scans complete; the tests here are exploratory and outside the correction family.

```js
if (ps.eligible < 30) display(html`<p class="caption">Too few publications have three scanned posts yet.</p>`);
else for (const v of ps.variables) display(variableCard(v, ps.groups, SL, {width: Math.min(width, 520), weighted: true}));
```

<div class="caption">Generated ${c.generated_at.slice(0, 16).replace("T", " ")}. Bootstrap intervals use ${c.definitions.bootstrap_median.toLocaleString()} resamples for medians and ${c.definitions.bootstrap_delta} for δ.</div>

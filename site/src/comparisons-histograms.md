---
title: Comparisons as histograms
---

# The same comparisons, drawn as histograms

```js
import {statRow, pct} from "./components/charts.js";
import {histogramCard, categoricalCard, facetBlock, looksLikeCard, badge, fmt} from "./components/compare.js";
import {term} from "./components/glossary.js";
const c = await FileAttachment("./data/comparisons.json").json();
const POPS = ["human", "mixed", "ai"];
const GROUPS = POPS.concat(c.post_level.extra_groups ?? []);
const PL = c.definitions.populations;
const byScope = (scope) => c.post_level.variables.filter((v) => v.scope === scope);
const primaries = c.post_level.variables.filter((v) => v.primary);
const varLabels = Object.fromEntries(c.post_level.variables.map((v) => [v.key, v.label]));
const W = Math.min(width, 720);
```

This page repeats every numeric test from the <a href="./comparisons">Comparisons</a> page with a different picture. There, each group is a quantile curve; here, each group is a histogram on its own row, so the shape of the distribution is visible directly: where the bulk sits, how wide it is, how heavy the tail, how many posts score exactly zero. The tables, tests and statuses for the three labelled groups are identical to the main page. Two things are only here: a fourth, grey row for posts whose writer turned detection off, and a topic selector that redraws every card for one publication category.

**Reading the histograms.** The rows share one horizontal axis and share the bins, so bars line up across groups. Bar height is the share of that group's posts in the bin, not a count, so a group of 1,370 posts and one of 2,600 read on the same scale. A vertical rule marks each group's ${term("median")}. Counts (words, reactions) are on a logarithmic axis with log-spaced bins; rates per thousand words are on a linear axis with 40 bins. Wherever many posts score exactly zero, those posts get the bar labelled 0 at the left edge, so the first real bin holds small positive values only. The axis stops at the 95th percentile of the pooled data for rates and the 99th for counts; the translucent right-most bar collects everything beyond that, so one post with 40,000 reactions or 60 em-dashes per thousand words does not flatten the rest. Hover a bar to see its range and count. ${badge("discovery")}, ${badge("borderline")} and ${badge("none")} mean what they mean on the main page; ${badge("exploratory")} marks comparisons outside the pre-registered family, reported with no correction. Terms are explained on the <a href="./glossary">Statistical methods</a> page; hover one for a short definition.

**Detection off.** ${c.post_level.counts.disabled.toLocaleString()} public posts in the sample had Pangram detection switched off by the writer, so they carry no label. They are drawn as a grey fourth row and compared against each labelled group with ${term("cliffs_delta", "Cliff's δ")} and an uncorrected ${term("mann_whitney", "Mann-Whitney")} p. These writers chose to hide the result, so the group is self-selected, and resemblance on surface features is not detection.

```js
display(statRow([
  ["Fully human posts", c.post_level.counts.human.toLocaleString(), `${c.post_level.text_counts.human.toLocaleString()} with full English text`],
  ["Mixed posts", c.post_level.counts.mixed.toLocaleString(), `${c.post_level.text_counts.mixed.toLocaleString()} with full English text`],
  ["Fully AI posts", c.post_level.counts.ai.toLocaleString(), `${c.post_level.text_counts.ai.toLocaleString()} with full English text`],
  ["Detection off", c.post_level.counts.disabled.toLocaleString(), `${c.post_level.text_counts.disabled.toLocaleString()} with full English text`]
]));
```

```js
const topic = view(Inputs.select(["All topics", ...c.post_level.categories], {label: "Topic", value: "All topics"}));
```

```js
const facet = topic === "All topics" ? null : topic;
const show = (v) => facet ? facetBlock(v, facet) : v;
const card = (v) => { const b = show(v); if (b) display(histogramCard(b, GROUPS, PL, {width: W})); };
display(facet
  ? html`<p class="caption">Showing posts from publications the classifier put in <b>${facet}</b> (one of ${c.post_level.categories.length} categories with at least ${c.post_level.category_min_posts} scanned posts). Bins are the same as for all topics, so a facet reads against the whole. Within-topic tests are exploratory, bootstrapped with fewer resamples, and outside the correction family.</p>`
  : html`<p class="caption">Showing every public post. Pick a topic to redraw each card for one publication category on the same axes.</p>`);
```

## Primary tests

```js
for (const v of primaries) card(v);
```

<div class="caption">Word count is Substack's own count for every scanned post. Reactions are counted at least ${c.definitions.engagement_scope.match(/\d+/)?.[0]} days after publication. The reactions histogram makes the zero bar's story plain: the share of posts with no reactions at all is the first thing that differs between the groups.</div>

## Engagement

```js
for (const v of byScope("engagement").concat(byScope("engagement_subs")).filter((v) => !v.primary)) card(v);
```

<div class="caption">Reactions per thousand subscribers uses the publication's subscriber count where the author's profile shows it.</div>

## Text features

Measured by script on ${c.definitions.text_scope.toLowerCase()} Rates are per thousand words.

```js
for (const v of byScope("text")) card(v);
```

<div class="caption">For the rarer punctuation and formatting features most posts score zero, and the histograms show that the groups differ as much in whether the feature appears at all as in how often. MATTR is the moving-average type-token ratio over 100-word windows.</div>

## Does a post look like AI? One score from all the text features

```js
display(looksLikeCard(c.looks_like, GROUPS, PL, varLabels, {width: W}));
```

<div class="caption">A ${term("logistic_regression", "logistic regression")} on the ${c.looks_like.features.length} text features above (rates log-transformed, then standardised), trained to tell fully human from fully AI posts. Scores for those two groups are out-of-fold, so each post is scored by a model that never saw it; mixed and detection-off posts are scored by the model fitted on all labelled posts. The question it answers is where the detection-off group sits: a histogram shaped like the red row says those posts resemble AI posts on the surface, one like the green row says they resemble human posts. It is a resemblance score, not a detector, and the circularity caution applies: Pangram may react to these same features.</div>

## Titles

```js
for (const v of byScope("titles")) card(v);
if (!facet) for (const v of c.post_level.categorical.filter((v) => v.scope === "titles")) display(categoricalCard(v, POPS, PL, {width: W}));
```

## Publications

```js
const pf = c.publication_level.by_flag;
const BL = c.definitions.buckets_flag;
display(statRow([
  ["Publications bucketed", pf.eligible.toLocaleString(), `of ${pf.all_publications.toLocaleString()} with archives`],
  ["Never flagged", pf.counts.never.toLocaleString(), `${pct(pf.weighted_shares.never)} weighted`],
  ["Sometimes flagged", pf.counts.sometimes.toLocaleString(), `${pct(pf.weighted_shares.sometimes)} weighted`],
  ["Always flagged", pf.counts.always.toLocaleString(), `${pct(pf.weighted_shares.always)} weighted`]
]));
```

Publications grouped by Substack's stored fully-AI flag on their recent posts, as on the main page. The topic selector does not apply here. Bars are weighted shares, with each publication weighted by 1/(posts after the cutoff) to undo the over-representation of prolific publications; the medians marked are the weighted medians. Tests remain on the unweighted rows.

```js
for (const v of pf.variables) display(histogramCard(v, pf.groups, BL, {width: W, weighted: true}));
```

### By scanned labels

```js
const ps = c.publication_level.by_scan;
const SL = c.definitions.buckets_scan;
if (ps.eligible < 30) display(html`<p class="caption">Too few publications have three scanned posts yet.</p>`);
else for (const v of ps.variables) display(histogramCard(v, ps.groups, SL, {width: W, weighted: true}));
```

<div class="caption">Generated ${c.generated_at.slice(0, 16).replace("T", " ")}. The judged features and topic sections are categorical and already drawn as bars on the <a href="./comparisons">main page</a>.</div>

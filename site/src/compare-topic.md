---
title: Topic
toc: true
---

# Topic: what the groups write about, and effects with topic held fixed

```js
import {statRow, pct} from "./components/charts.js";
import {histogramCard, categoricalCard, deltaSummary, agreementTable, categoryShareChart, strataSummary, facetBlock, looksLikeCard, rarefactionChart, overlapTable, wordCloud, badge, fmt, fmtP} from "./components/compare.js";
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

How to read the cards, the status badges and the four groups is explained on the <a href="./comparisons">Comparisons overview</a>; every statistical term links to the <a href="./glossary">Statistical glossary</a>.


## What the groups write about

```js
const t = c.topic;
const bigCats = t.categories.filter((d) => d.n >= t.min_posts);
display(statRow([
  ["Posts with a category", t.posts_with_category.toLocaleString(), `${pct(t.coverage)} of scanned posts`],
  ["Categories with 30+ posts", bigCats.length.toLocaleString(), `of ${t.categories.length}`],
  ["Label mix differs by category", t.test.p == null ? "–" : `p ${fmtP(t.test.p)}`, t.test.cramers_v == null ? "" : html`${term("cramers_v", "Cramér's V")} ${fmt(t.test.cramers_v)}`]
]));
```

The populations differ in what they write about as well as how. Each publication carries a category from the classifier described on the <a href="./methods">Methods</a> page (one of Substack's 33 leaderboard categories; 64% exact and 81% top-two agreement with Substack's own placement on a blind check), so a stratum below is "publications the classifier put in Business", not a ground-truth topic. The topic selector on the Posts and Text features pages redraws every post-level card for one category.

### Share of posts labelled AI, by category

```js
display(categoryShareChart(t.categories, {width: Math.min(width, 640), minPosts: t.min_posts}));
```

<div class="caption">Share of scanned posts labelled Fully AI-assisted text, with 95% ${term("wilson", "Wilson intervals")}, for categories with at least ${t.min_posts} posts. Posts were sampled uniformly, so these are shares of posts, not of publications.</div>

```js
display(categoryShareChart(t.categories, {width: Math.min(width, 640), minPosts: t.min_posts, key: "share_any_ai", ciKey: "ci_any_ai", label: "Share of posts with any AI label →"}));
```

<div class="caption">The same, for any label other than Fully Human-Written.</div>

### Holding topic fixed

```js
display(strataSummary(c.post_level.variables, PL, {width}));
```

<div class="caption">Every post-level variable's human-versus-AI δ recomputed with topic held fixed (${term("stratified_delta", "stratified Cliff's δ")}): pairs of posts whose publications share a category, each category weighted by its number of pairs, with 95% bootstrap intervals. Compare with the overall δ in the "At a glance" chart on the <a href="./comparisons">Comparisons overview</a>: where this value is much smaller, the overall difference was largely topic mix. Exploratory, outside the correction family.</div>

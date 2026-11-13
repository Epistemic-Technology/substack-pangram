---
title: Posts: length, engagement, titles
toc: true
---

# Posts: length, engagement and titles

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

```js
import {dock} from "./components/sidebar.js";
const saved = localStorage.getItem("sp-topic");
const topicInput = Inputs.select(["All topics", ...c.post_level.categories], {label: "Topic", value: c.post_level.categories.includes(saved) ? saved : "All topics"});
topicInput.addEventListener("input", () => localStorage.setItem("sp-topic", topicInput.value));
const leftover = dock(html`<div class="dock-topic">${topicInput}<div class="muted sticky-note">redraws every card on this page; remembered across pages</div></div>`, {key: "topic"});
if (leftover) display(leftover);
const topic = Generators.input(topicInput);
```

```js
const facet = topic === "All topics" ? null : topic;
const show = (v) => facet ? facetBlock(v, facet) : v;
const card = (v) => { const b = show(v); return b ? histogramCard(b, GROUPS, PL, {width: W}) : null; };   // returns the element: display() is block-scoped, so each block displays its own
display(facet
  ? html`<p class="caption">Showing posts from publications the classifier put in <b>${facet}</b> (one of ${c.post_level.categories.length} categories with at least ${c.post_level.category_min_posts} scanned posts). Bins are the same as for all topics, so a facet reads against the whole. Within-topic tests are exploratory, bootstrapped with fewer resamples, and outside the correction family.</p>`
  : html`<p class="caption">Showing every public post. Pick a topic to redraw each post-level card for one publication category on the same axes.</p>`);
```

## Primary tests

```js
for (const v of primaries) { const el = card(v); if (el) display(el); }
```

<div class="caption">Word count is Substack's own count for every scanned post. Reactions are counted at least ${c.definitions.engagement_scope.match(/\d+/)?.[0]} days after publication (${c.post_level.engagement_counts.human.toLocaleString()} human, ${c.post_level.engagement_counts.mixed.toLocaleString()} mixed and ${c.post_level.engagement_counts.ai.toLocaleString()} AI posts had aged enough when their counts were refreshed). Mixed posts are longer than either extreme, which is partly mechanical: a long post has more room to carry both kinds of text. The reactions chart makes the zero bar's story plain: the share of posts with no reactions at all is the first thing that differs between the groups.</div>

## Engagement

```js
for (const v of byScope("engagement").concat(byScope("engagement_subs")).filter((v) => !v.primary)) { const el = card(v); if (el) display(el); }
```

<div class="caption">Reactions per thousand subscribers uses the publication's subscriber count as shown on the author's profile, where it is visible.</div>

## Titles

```js
for (const v of byScope("titles")) { const el = card(v); if (el) display(el); }
if (!facet) for (const v of c.post_level.categorical.filter((v) => v.scope === "titles")) display(categoricalCard(v, POPS, PL, {width: W}));
```

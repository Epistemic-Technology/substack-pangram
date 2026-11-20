---
title: Overview
toc: true
---

# AI on Substack: a survey

What Substack's own AI detector reports across the platform. Since 21 July 2026 Substack has run every post through [Pangram](https://www.pangram.com/) and stored the result, which any logged-in reader can see with "Scan for AI text". This site reports those stored results for a random sample of all public posts, then asks how posts and publications labeled AI differ from those labeled human.

```js
import {statRow, pct, bandBars, fractionHistogram, outcomeBars} from "./components/charts.js";
import {deltaSummary, badge, fmt, fmtP} from "./components/compare.js";
import {term} from "./components/glossary.js";
import * as Plot from "npm:@observablehq/plot";
const s = await FileAttachment("./data/summary.json").json();
const c = await FileAttachment("./data/comparisons.json").json();
const W = Math.min(width, 720);
```

```js
display(statRow([
  ["Posts in the sample", s.population.toLocaleString(), `public posts since ${s.cutoff.slice(0, 10)}; ${s.frame.drawn.toLocaleString()} ids drawn`],
  ["Scanned", s.scanned.toLocaleString(), `${pct(s.outcome_shares.scanned.p)} of the sample has a result`],
  ["Fully AI", pct(s.fully_ai.p, 1), "of scanned posts, Substack's own label"],
  ["Any AI", pct(s.any_ai.p, 1), "fully, AI-assisted or partially AI-assisted"]
]));
```

## Which posts get scanned

```js
display(outcomeBars(s, {width: W}));
```

<div class="caption">Every post in the sample falls into one outcome. Writers can turn detection off per post; podcasts and videos are not scanned. Paywalled and subscriber-only posts (${s.paywalled.toLocaleString()} of the ${s.since_cutoff.toLocaleString()} posts dated since the cutoff, ${pct(s.paywalled / s.since_cutoff, 1)}) return no result to a non-subscriber and are outside the sample. Sampling and the endpoint's behavior are on the <a href="./methods">Methods</a> page.</div>

## What the scanned posts look like

```js
display(bandBars([{group: "All scanned posts", scanned: s.scanned, bands: s.bands}], {width: W}));
```

```js
display(fractionHistogram(s.fraction_ai_histogram, {width: W}));
```

<div class="caption">The bands are Substack's own labels, which step on the human fraction at 1%, 10%, 50%, 90% and 99%. "Any AI" means any label but "Fully Human-Written". 95% ${term("wilson", "Wilson intervals")}: fully AI ${pct(s.fully_ai.lo, 1)}–${pct(s.fully_ai.hi, 1)}, any AI ${pct(s.any_ai.lo, 1)}–${pct(s.any_ai.hi, 1)}, n=${s.scanned.toLocaleString()}. The histogram is the fraction scored as AI, which is why one bar can hold two bands: a post with 5% AI-assisted text and no AI text sits in the leftmost bin as "Human-written", and a post 95% AI sits in the rightmost as "AI-assisted". The badge Substack shows readers fires only at 100% AI: ${s.stored_flag_vs_band.filter((d) => d.stored_flag === 1).reduce((a, d) => a + d.count, 0)} posts here carry it, against ${s.any_ai.k.toLocaleString()} with any AI detected.</div>

## By month, subscriber count and topic

```js
display(bandBars(s.by_month.slice().sort((a, b) => a.group.localeCompare(b.group)), {width: W, minScanned: 5}));
```

```js
display(bandBars(s.by_subs_tier.map((g) => ({...g, group: g.group === "unknown" ? "size unknown" : `${g.group} free subscribers`})), {width: W, minScanned: 5}));
```

<div class="caption">Subscriber count is the publication's figure as Substack shows it on the author's profile (rounded to two figures); where that is hidden, Substack's rounded free count or size label is used instead.</div>

```js
display(bandBars(s.by_category_llm.filter((g) => g.group !== "unknown"), {width: W, minScanned: 10}));
```

<div class="caption">Topic is the publication's category, one of Substack's 33 leaderboard categories, assigned by a classifier (${s.classifier.model ?? "Claude"}) from the publication's name, tagline, author bio and recent post titles. On a blind check against ${s.classifier.checks.toLocaleString()} publications Substack ranks it agrees with Substack ${pct(s.classifier.agreement.p)} of the time, ${pct(s.classifier.top2_agreement.p)} counting its second choice (details on <a href="./methods#category-classifier">Methods</a>). Categories with fewer than ten scanned posts are left off. The label mix differs sharply by topic (${term("chi_square", "chi-square")} p ${fmtP(c.topic.test.p)}, ${term("cramers_v", "Cramér's V")} ${fmt(c.topic.test.cramers_v)}), which matters for every comparison below: AI-labeled posts lean toward business and technology, so some of what separates them from human posts is subject matter.</div>

## Posting frequency before and after

```js
const f = s.frequency;
display(statRow([
  ["Publications with a complete archive window", f.all.publications.toLocaleString(), `${f.window_days} days either side of the cutoff`],
  ["Mean posts per week, before", f.all.weighted_mean_rate_before == null ? "–" : f.all.weighted_mean_rate_before.toFixed(2), "weighted; newsletters, podcasts, videos, threads"],
  ["Mean posts per week, after", f.all.weighted_mean_rate_after == null ? "–" : f.all.weighted_mean_rate_after.toFixed(2), `weighted; ${(100 * f.all.weighted_share_started).toFixed(0)}% had no posts in the before-window`],
  ["Publications already active before", `${f.existing.all.weighted_mean_rate_before.toFixed(2)} to ${f.existing.all.weighted_mean_rate_after.toFixed(2)}`, `weighted mean posts per week, before to after (${f.existing.all.publications.toLocaleString()} publications); ${(100 * f.existing.all.weighted_share_up).toFixed(0)}% sped up`]
]));
```

```js
display(Plot.plot({
  width: W, height: 240, marginLeft: 50,
  x: {label: "log(posts per week after / before)", domain: [-4, 4]},
  y: {label: "Publications", grid: true},
  marks: [Plot.rectY(f.log_ratio_histogram, {x1: "lo", x2: (d) => d.lo + 0.5, y: "count", fill: "var(--series-1)", title: (d) => `${d.lo} to ${d.lo + 0.5}: ${d.count}`}), Plot.ruleX([0], {stroke: "var(--muted)"}), Plot.ruleY([0])]
}));
```

<div class="caption">Each sampled publication's archive is paged back ${f.window_days} days before the cutoff, and the after window is the same length or shorter if today comes first; only publications whose crawl reached the window start are counted. A ${term("log_ratio", "log ratio")} above zero means the publication posted more often after Substack began scanning. Publications are reached through a random post, so a prolific one is more likely to appear; the means are ${term("weighting", "weighted")} by one over each publication's posts after the cutoff to undo that. Publications that went quiet before the cutoff cannot appear at all, so this is not evidence about whether Substack as a whole sped up. Unweighted medians: ${f.all.median_rate_before.toFixed(2)} posts per week before, ${f.all.median_rate_after.toFixed(2)} after.</div>

## How AI-labeled and human posts differ

The rest of the site compares three groups of scanned posts, defined by Substack's label: **fully human** (Fully Human-Written), **fully AI** (Fully AI-assisted text) and **mixed** (the four labels between). A fourth, gray group is shown alongside: posts whose writer turned detection off. They have no label, and their writers chose to hide it, so they are compared with the labeled groups but never tested as a population of their own.

```js
display(statRow([
  ["Fully human posts", c.post_level.counts.human.toLocaleString(), `${c.post_level.text_counts.human.toLocaleString()} with full English text`],
  ["Mixed posts", c.post_level.counts.mixed.toLocaleString(), `${c.post_level.text_counts.mixed.toLocaleString()} with full English text`],
  ["Fully AI posts", c.post_level.counts.ai.toLocaleString(), `${c.post_level.text_counts.ai.toLocaleString()} with full English text`],
  ["Detection off", c.post_level.counts.disabled.toLocaleString(), `${c.post_level.text_counts.disabled.toLocaleString()} with full English text`]
]));
```

```js
display(deltaSummary(c.post_level.variables, "human", "ai", c.definitions.populations, {width, stratified: true}));
```

<div class="caption">Every post-level measure in one chart, fully human against fully AI. Each dot is ${term("cliffs_delta", "Cliff's δ")}: positive means human posts tend to score higher, and ±0.33 is a medium-sized difference. Bars are 95% ${term("bootstrap")} intervals. Dark dots are ${term("discovery", "discoveries")} or significant ${term("primary")} tests, orange are ${term("borderline")}, gray are not distinguishable from zero. The red ring is the same δ with topic held fixed (${term("stratified_delta", "comparing only posts from the same category")}); where the ring sits much closer to zero than the dot, the difference was largely topic mix.</div>

Each comparison page takes one family of measures and shows the full distribution for every group:

- <a href="./compare-posts">**Posts**</a>: length, reactions, comments and restacks, and titles. Word count and reactions are two of the four pre-registered tests.
- <a href="./compare-text">**Text features**</a>: punctuation, formatting and vocabulary measured by script, words that mark each side, and a single "does this look like AI?" score.
- <a href="./compare-judged">**Judged features**</a>: rhetorical habits scored by a model judge that never sees the label.
- <a href="./compare-publications">**Publications**</a>: subscribers, age, engagement and posting rates for publications that are never, sometimes or always labeled AI. Posting rate and subscribers are the other two pre-registered tests.

### Reading the comparison pages

- **Histograms.** Each measure is a ${term("histogram")} with one row per group on shared bins. Bar height is the share of that group's posts, so groups of different size read on the same scale; a vertical line marks each group's ${term("median")}. Posts scoring exactly zero get their own bar at the left edge; the translucent bar at the right collects the extreme tail. Word count and per-subscriber rates use a ${term("log_axis", "logarithmic axis")}. Hover any bar for its range and count.
- **The table under each chart** gives each group's median with a ${term("bootstrap")} interval, then each pair of groups: ${term("cliffs_delta", "Cliff's δ")}, the ${term("prob_superiority", "chance")} that a random post from the first group scores higher, and a ${term("p_value", "p-value")} from the ${term("mann_whitney", "Mann-Whitney test")}.
- **Status badges.** Four tests were fixed in advance as ${term("primary")} (${c.primary.join(", ")}) and are read at the 5% level. The ${c.family.tests} other planned tests are adjusted together with ${term("bh", "Benjamini-Hochberg")}. ${badge("discovery")} survives that adjustment; ${badge("borderline")} is below 5% only before it, a lead rather than a finding; ${badge("none")} is an absence of evidence at this sample size, not evidence of no difference. ${badge("exploratory")} marks comparisons added outside the planned set (the detection-off group, single-topic views, the extended judge questions, the resemblance score), reported with no correction.
- **Topic.** The Posts and Text features pages have a topic selector in the sidebar that redraws every chart for one category.
- **A caution.** Pangram's label and the text measures come from the same text, so a text difference describes what the label picks up, not necessarily how AI writing differs (${term("circularity")}). Engagement, posting rates and subscriber counts are outside that loop.

<div class="caption">Comparisons generated ${c.generated_at.slice(0, 16).replace("T", " ")}. Every statistical term links to the <a href="./glossary">Statistical glossary</a>.</div>

<p class="cite">Cite as: Mike Thicke, "AI on Substack: a survey," 2026.</p>
<p class="cite license">The text, figures and data on this site are licensed under <a href="https://creativecommons.org/licenses/by/4.0/" rel="license">CC BY 4.0</a>. The code is <a href="https://github.com/Epistemic-Technology/substack-pangram">open source</a> under the MIT license.</p>

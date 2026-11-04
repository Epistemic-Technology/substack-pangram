---
title: Overview
---

# AI on Substack: a census

What Substack's own AI detector reports across the platform. Since 21 July 2026 Substack has run every post through [Pangram](https://www.pangram.com/) and stored the result, which any logged-in reader can see with "Scan for AI text". This site reports those stored results for a random sample of all posts, not of bestsellers or of anyone's feed. Posts are linked, never reproduced.

```js
import {statRow, pct, ci, bandBars, fractionHistogram, outcomeBars, BAND_LABELS} from "./components/charts.js";
import * as Plot from "npm:@observablehq/plot";
const s = await FileAttachment("./data/summary.json").json();
```

```js
display(statRow([
  ["Posts in the sample", s.population.toLocaleString(), `published since ${s.cutoff.slice(0, 10)}; ${s.frame.drawn.toLocaleString()} ids drawn`],
  ["Scanned", s.scanned.toLocaleString(), `${pct(s.outcome_shares.scanned.p)} of the sample has a result`],
  ["Fully AI", ci(s.fully_ai, 1), "of scanned posts, Substack's own label"],
  ["Any AI", ci(s.any_ai, 1), "fully, AI-assisted or partially AI-assisted"]
]));
```

## What happens when a reader asks

```js
display(outcomeBars(s, {width: Math.min(width, 720)}));
```

<div class="caption">Every post in the sample falls into one outcome. Writers can turn detection off per post; paid posts only return a result to paying subscribers; podcasts and videos are not scanned. The sampling design and the exact endpoint behaviour are on the <a href="./methods">Methods</a> page.</div>

## What the scanned posts look like

```js
display(bandBars([{group: "All scanned posts", scanned: s.scanned, bands: s.bands}], {width: Math.min(width, 720)}));
```

```js
display(fractionHistogram(s.fraction_ai_histogram, {width: Math.min(width, 720)}));
```

<div class="caption">Bands are Substack's own labels on the result ("Fully AI-assisted text", "AI-assisted text", "Partially AI-assisted text", "Human-Written", "Fully Human-Written"). The histogram is the underlying fraction. The badge Substack shows readers fires only at 100%: the stored flag is true for ${s.stored_flag_vs_band.filter((d) => d.stored_flag === 1).reduce((a, d) => a + d.count, 0)} posts here, against ${s.bands.fully_ai + s.bands.ai_assisted + s.bands.partially_ai} with any AI detected.</div>

## By month, by audience, by size

```js
display(bandBars(s.by_month.slice().sort((a, b) => a.group.localeCompare(b.group)), {width: Math.min(width, 720), minScanned: 5}));
```

```js
display(bandBars(s.by_subs_tier.map((g) => ({...g, group: g.group === "unknown" ? "size unknown" : `${g.group} free subscribers`})), {width: Math.min(width, 720), minScanned: 5}));
```

```js
display(bandBars(s.by_category, {width: Math.min(width, 720), minScanned: 3}));
```

<div class="caption">Category is known only for publications that appear on a Substack category leaderboard (about 525 per category), so this chart describes the ranked tier, not the platform. Subscriber size is Substack's own rounded free-subscriber count (served only below 1,000) or its size label ("Thousands of subscribers" and so on).</div>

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

<div class="caption">Publications are reached through a random post from the after-window, so a publication with ten posts since the cutoff is ten times as likely to appear as one with a single post. The figures above weight each publication by one over its count of posts after the cutoff, which undoes that and describes publications that posted at least once after the cutoff. Publications that went quiet before the cutoff cannot appear at all, so this is not evidence about whether Substack as a whole sped up. Unweighted medians: ${f.all.median_rate_before.toFixed(2)} posts per week before, ${f.all.median_rate_after.toFixed(2)} after, over ${f.all.publications.toLocaleString()} publications.</div>

```js
display(Plot.plot({
  width: Math.min(width, 720), height: 240, marginLeft: 50,
  x: {label: "log(posts per week after / before)", domain: [-4, 4]},
  y: {label: "Publications", grid: true},
  marks: [Plot.rectY(f.log_ratio_histogram, {x1: "lo", x2: (d) => d.lo + 0.5, y: "count", fill: "var(--series-1)", title: (d) => `${d.lo} to ${d.lo + 0.5}: ${d.count}`}), Plot.ruleX([0], {stroke: "var(--muted)"}), Plot.ruleY([0])]
}));
```

```js
display(statRow([
  ["Median words per post, before", f.all.median_wordcount_before == null ? "–" : Math.round(f.all.median_wordcount_before).toLocaleString(), "median of publication medians"],
  ["Median words per post, after", f.all.median_wordcount_after == null ? "–" : Math.round(f.all.median_wordcount_after).toLocaleString(), ""],
  ["Median likes per post, before", f.all.median_reactions_before == null ? "–" : f.all.median_reactions_before.toLocaleString(), "as of the crawl; recent posts are still accumulating"],
  ["Median likes per post, after", f.all.median_reactions_after == null ? "–" : f.all.median_reactions_after.toLocaleString(), ""]
]));
```

<div class="caption">Each sampled publication's archive is paged back ${f.window_days} days before the cutoff; the after window is the same length or shorter if today comes first. A ratio above zero means the publication posted more often after Substack began scanning. Only publications whose archive crawl reached the window start are counted.</div>

<p class="cite">Cite as: Mike Thicke, "AI on Substack: a census," 2026.</p>
<p class="cite license">The text, figures and data on this site are licensed under <a href="https://creativecommons.org/licenses/by/4.0/" rel="license">CC BY 4.0</a>. The code is <a href="https://github.com/Epistemic-Technology/substack-pangram">open source</a> under the MIT license.</p>

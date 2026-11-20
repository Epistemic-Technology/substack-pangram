---
title: Publications
toc: true
---

# Publications: never, sometimes or always labeled AI

```js
import {statRow, pct} from "./components/charts.js";
import {histogramCard} from "./components/compare.js";
import {term} from "./components/glossary.js";
const c = await FileAttachment("./data/comparisons.json").json();
const W = Math.min(width, 720);
const pf = c.publication_level.by_flag;
const ps = c.publication_level.by_scan;
```

The groups, charts, tables and status badges are explained under <a href="./#reading-the-comparison-pages">Reading the comparison pages</a> on the overview. Dotted-underlined terms link to the <a href="./glossary">Statistical glossary</a>.

One post says little about a publication, so here publications are grouped by how all their recent posts (since 21 July 2026, when Substack's detection went live) are labeled. There are two ways to do that, and they trade breadth for detail:

<table class="results">
<thead><tr><th></th><th>By the AI badge</th><th>By full scan labels</th></tr></thead>
<tbody>
<tr><td>What is read</td><td>The yes/no "fully AI" flag Substack stores on every post</td><td>Pangram's full label, as on the overview</td></tr>
<tr><td>Posts per publication</td><td>Every recent archive post; at least 5</td><td>The sampled post plus up to 3 extra scans; at least 3</td></tr>
<tr><td>Blind spot</td><td>Any AI use below 100%: a publication whose posts are all 90% AI counts as "never flagged"</td><td>None by design, but each publication rests on fewer posts</td></tr>
<tr><td>Groups</td><td>Never flagged · sometimes · always</td><td>Never any AI · partly AI · always fully AI</td></tr>
<tr><td>Publications</td><td>${pf.eligible.toLocaleString()}</td><td>${ps.eligible.toLocaleString()}</td></tr>
<tr><td>Status</td><td>Planned: two ${term("primary", "primary tests")}, the rest corrected</td><td>${term("exploratory", "Exploratory")}: added later, uncorrected</td></tr>
</tbody>
</table>

The badge grouping is the planned analysis. The scan grouping checks whether its pattern survives when AI use below 100% counts too; where the two agree, the result does not depend on where the line is drawn.

```js
const grouping = view(Inputs.radio(["By the AI badge", "By full scan labels"], {label: "Group publications", value: "By the AI badge"}));
```

```js
const byFlag = grouping === "By the AI badge";
const g = byFlag ? pf : ps;
const L = byFlag ? c.definitions.buckets_flag : c.definitions.buckets_scan;
const [k0, k1, k2] = g.groups;
display(statRow([
  ["Publications grouped", g.eligible.toLocaleString(), `of ${g.all_publications.toLocaleString()} sampled publications`],
  [L[k0], g.counts[k0].toLocaleString(), `${pct(g.weighted_shares[k0])} of publications, weighted`],
  [L[k1], g.counts[k1].toLocaleString(), `${pct(g.weighted_shares[k1])} weighted`],
  [L[k2], g.counts[k2].toLocaleString(), `${pct(g.weighted_shares[k2])} weighted`]
]));
```

<div class="caption">Publications enter the sample through a random post, so prolific ones are over-represented; the bars, medians and shares here are ${term("weighting", "weighted")} by 1/(posts since detection went live), and the tests use unweighted rows. Posting rates are posts per week in matched 105-day windows either side of 21 July 2026; the before-window figures cover publications that posted at least once before it. Age is days from the publication's creation to that date.</div>

```js
for (const v of g.variables) display(histogramCard(v, g.groups, L, {width: W, weighted: true}));
```

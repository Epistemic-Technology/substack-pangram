---
title: Publications
toc: true
---

# Publications: flagged never, sometimes, always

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


## By the stored flag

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

Publications are grouped by Substack's stored fully-AI flag on their recent posts: ${c.definitions.bucket_flag_rule.toLowerCase()} The flag fires only at 100% AI, so "never flagged" publications may still use AI below that line. "Before Pangram" and "after Pangram" mean before and after 21 July 2026, the day Substack's detection went live and the earliest date it will scan. Because publications entered the sample through a random post, prolific ones are over-represented; the bars and medians here are ${term("weighting", "weighted")} by 1/(posts after Pangram), and tests are on the unweighted rows.

```js
for (const v of pf.variables) display(histogramCard(v, BK, BL, {width: W, weighted: true}));
```

<div class="caption">Posting rates are posts per week in matched 105-day windows either side of Pangram's arrival; the before-window figures cover publications that posted at least once before it. Age is days from the publication's creation to that day.</div>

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
else for (const v of ps.variables) display(histogramCard(v, ps.groups, SL, {width: W, weighted: true}));
```


---
title: Judged features
toc: true
---

# Judged features: rhetorical habits a reader would notice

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


## The reference judge

```js
const jn = c.judged.counts;
display(statRow([
  ["Judged posts", (jn.human + jn.mixed + jn.ai).toLocaleString(), `${jn.human} human, ${jn.mixed} mixed, ${jn.ai} AI`],
  ["Judge", "Claude Opus 5.5", "blind to the label; rubric in the repository"]
]));
```

Eight features that need a reader rather than a script, scored by a model on a seeded random subsample of posts from each population against a fixed rubric. The judge sees only the title and text. Each question is one multiple-choice answer; the shares below are compared with a ${term("chi_square", "chi-square test")}.

```js
if (jn.human + jn.mixed + jn.ai === 0) display(html`<p class="caption">The judged subsample has not been scored yet.</p>`);
else for (const v of c.judged.variables) display(categoricalCard(v, POPS, PL, {width: W}));
```

### A second judge, and the full set

```js
display(agreementTable(c.judged.agreement, c.judged.min_agreement));
```

Scoring 900 posts with a frontier model is affordable; scoring every eligible post is not the best use of it. So the same rubric was given to a second, far cheaper judge, Jev, TypeSafe's typed decision model, which answers each question with a probability distribution over the options instead of generating text. It scored the same 900 posts first. The table shows how often it chose the same option as Claude on each question, with ${term("kappa", "Cohen's κ")} (agreement beyond what the two judges' answer frequencies would produce by chance). Questions at or above ${(100 * c.judged.min_agreement).toFixed(0)}% agreement were then scored by Jev on every eligible post, including the detection-off posts.

```js
const en = c.judged.extended.counts;
if (!c.judged.extended.variables.length) display(html`<p class="caption">No question has been extended yet.</p>`);
else {
  display(statRow([["Posts scored by Jev", (en.human + en.mixed + en.ai + (en.disabled ?? 0)).toLocaleString(), `${en.human.toLocaleString()} human, ${en.mixed.toLocaleString()} mixed, ${en.ai.toLocaleString()} AI, ${(en.disabled ?? 0).toLocaleString()} detection off`]]));
  for (const v of c.judged.extended.variables) display(categoricalCard(v, GROUPS, PL, {width: W}));
}
```

<div class="caption">These repeat questions already tested above on the reference subsample, on a larger set and with a noisier judge, so they are reported uncorrected and outside the correction family. Read them as a check on the subsample, not as new findings. The test is over the three labelled groups; the detection-off row is shown for comparison.</div>

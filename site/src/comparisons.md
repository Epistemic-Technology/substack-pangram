---
title: Comparisons
toc: true
---

# How labelled-AI, mixed and human posts differ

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


Three populations of scanned posts, from Substack's own labels: **fully human** (Fully Human-Written), **fully AI** (Fully AI-assisted text), and **mixed** (the four labels between). This page asks how they differ on what can be measured without reading the posts: length, engagement, punctuation, formatting, vocabulary, and, for a judged subsample, rhetorical habits. Then the same question for publications, grouped by how consistently their posts are flagged. A fourth, grey group is carried alongside: posts whose writer turned detection off, which have no label.

Two cautions apply throughout. The label is Pangram's judgement, not ground truth, and the populations differ in topic and audience as well as authorship, so a difference is a correlation with the label, not an effect of AI. And for the text features there is a ${term("circularity")}: the detector may be reacting to the very feature being measured. The <a href="./methods">Methods</a> page describes the data; every statistical term here links to the <a href="./glossary">Statistical glossary</a>, and hovering one shows a short definition.

```js
display(statRow([
  ["Fully human posts", c.post_level.counts.human.toLocaleString(), `${c.post_level.text_counts.human.toLocaleString()} with full English text`],
  ["Mixed posts", c.post_level.counts.mixed.toLocaleString(), `${c.post_level.text_counts.mixed.toLocaleString()} with full English text`],
  ["Fully AI posts", c.post_level.counts.ai.toLocaleString(), `${c.post_level.text_counts.ai.toLocaleString()} with full English text`],
  ["Detection off", c.post_level.counts.disabled.toLocaleString(), `${c.post_level.text_counts.disabled.toLocaleString()} with full English text`],
  ["Secondary tests", c.family.tests.toLocaleString(), `${c.family.discoveries} discoveries, ${c.family.borderline} borderline`]
]));
```

**Reading the results.** Each variable is drawn as a ${term("histogram")}: one row per group on a shared axis and shared bins, bar height the share of that group's posts in the bin, so groups of different size read on the same scale, and a rule at each group's ${term("median")}. Word count and the per-subscriber rate sit on a ${term("log_axis", "logarithmic axis")}; everything else is linear, with one bar per count for reactions, comments and restacks. Where many posts score exactly zero they get the bar labelled 0 at the left edge, cut to fit with its share written in the row label; the translucent bar at the right collects the tail beyond the 95th percentile (99th on the log axes). Hover a bar for its range and count. The table beneath gives the median per group with a ${term("bootstrap")} interval, then each pair of groups with ${term("cliffs_delta", "Cliff's δ")}, the ${term("prob_superiority", "probability")} that a random post from the first group exceeds one from the second, and a ${term("p_value", "p-value")} from the ${term("mann_whitney", "Mann-Whitney U test")}. Four tests were fixed in advance as ${term("primary")} (${c.primary.join(", ")}) and are reported at the 5% level; every other test is adjusted with ${term("bh", "Benjamini-Hochberg")} across all ${c.family.tests} secondary tests. ${badge("discovery")} means the adjusted p-value is below 0.05 and the effect-size interval excludes zero. ${badge("borderline")} means the raw p-value is below 0.05 but the adjusted one is not: a pattern that is there in the sample and that a hundred tests would also throw up by chance now and then. ${badge("none")} is an absence of evidence at this sample size, not evidence of absence. ${badge("exploratory")} marks comparisons outside the pre-registered family, reported with no correction: the detection-off group, the topic facets, the extended judge questions and the resemblance score.

**Detection off.** ${c.post_level.counts.disabled.toLocaleString()} public posts in the sample had Pangram detection switched off by the writer, so they carry no label. They are the grey row on every post-level chart, compared against each labelled group with Cliff's δ and an uncorrected p. These writers chose to hide the result, so the group is self-selected, and resemblance on surface features is not detection.

## At a glance: fully human versus fully AI

```js
display(deltaSummary(c.post_level.variables, "human", "ai", PL, {width}));
```

<div class="caption">Cliff's δ for every post-level variable, fully human against fully AI. Positive means human posts score higher. Dark points are discoveries or significant primary tests, orange are borderline, grey are not distinguishable from zero. Bars are 95% bootstrap intervals.</div>

## The comparison pages

- <a href="./compare-posts">Posts: length, engagement, titles</a>: the four primary tests, reactions, comments and restacks, title length and form.
- <a href="./compare-text">Text features</a>: punctuation, formatting and vocabulary measured by script, the vocabulary analyses and word cloud, and the resemblance score.
- <a href="./compare-judged">Judged features</a>: rhetorical habits scored by a model judge on a subsample, and a second judge on every post.
- <a href="./compare-topic">Topic</a>: the AI share by publication category and every effect with topic held fixed.
- <a href="./compare-publications">Publications</a>: posting rates, subscribers, age and engagement by how consistently a publication is flagged.

<div class="caption">Generated ${c.generated_at.slice(0, 16).replace("T", " ")}. Bootstrap intervals use ${c.definitions.bootstrap_median.toLocaleString()} resamples for medians and ${c.definitions.bootstrap_delta} for δ.</div>

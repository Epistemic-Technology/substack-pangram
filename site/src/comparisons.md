---
title: Comparisons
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

```js
const topic = view(Inputs.select(["All topics", ...c.post_level.categories], {label: "Topic", value: "All topics"}));
```

```js
const facet = topic === "All topics" ? null : topic;
const show = (v) => facet ? facetBlock(v, facet) : v;
const card = (v) => { const b = show(v); if (b) display(histogramCard(b, GROUPS, PL, {width: W})); };
display(facet
  ? html`<p class="caption">Showing posts from publications the classifier put in <b>${facet}</b> (one of ${c.post_level.categories.length} categories with at least ${c.post_level.category_min_posts} scanned posts). Bins are the same as for all topics, so a facet reads against the whole. Within-topic tests are exploratory, bootstrapped with fewer resamples, and outside the correction family.</p>`
  : html`<p class="caption">Showing every public post. Pick a topic to redraw each post-level card for one publication category on the same axes.</p>`);
```

## Primary tests

```js
for (const v of primaries) card(v);
```

<div class="caption">Word count is Substack's own count for every scanned post. Reactions are counted at least ${c.definitions.engagement_scope.match(/\d+/)?.[0]} days after publication (${c.post_level.engagement_counts.human.toLocaleString()} human, ${c.post_level.engagement_counts.mixed.toLocaleString()} mixed and ${c.post_level.engagement_counts.ai.toLocaleString()} AI posts had aged enough when their counts were refreshed). Mixed posts are longer than either extreme, which is partly mechanical: a long post has more room to carry both kinds of text. The reactions chart makes the zero bar's story plain: the share of posts with no reactions at all is the first thing that differs between the groups.</div>

## Engagement

```js
for (const v of byScope("engagement").concat(byScope("engagement_subs")).filter((v) => !v.primary)) card(v);
```

<div class="caption">Reactions per thousand subscribers uses the publication's subscriber count as shown on the author's profile, where it is visible.</div>

## Text features

Measured by script on ${c.definitions.text_scope.toLowerCase()} Rates are per thousand words. The feature list was fixed before any comparison was run.

```js
for (const v of byScope("text")) card(v);
```

<div class="caption">For the rarer punctuation and formatting features most posts score zero, and the groups differ as much in whether the feature appears at all as in how often. MATTR is the moving-average type-token ratio over 100-word windows: the share of distinct words, standardised so that it does not fall with length. The listed "AI tell" words are a fixed vocabulary of terms widely reported as over-used by language models; the per-term counts are in the released data.</div>

## Vocabulary

```js
const vb = facet ? c.vocab.by_category?.[facet] : c.vocab;
display(statRow([
  ["Posts with tokens", c.vocab.posts.toLocaleString(), `${(c.vocab.tokens / 1e6).toFixed(1)} million words`],
  ["Distinct words", c.vocab.vocabulary_size.toLocaleString(), "across every group"],
  ["Scope", facet ?? "All topics", facet ? "word lists need 2% of the topic's posts" : "word lists need 1% of posts"]
]));
```

Vocabulary at two scales. Within a post, MATTR above measures variety over 100-word stretches; here it is repeated with a 300-word window, and beside it the share of each post's words that fall among its own group's 2,000 commonest words, which says how much a post draws on the group's shared stock. Across a group, the questions are how large the vocabulary is at equal corpus size, how much posts overlap with one another, and which words mark each side. All exploratory.

```js
for (const v of byScope("vocab")) card(v);
```

<div class="caption">Both are computed from cleaned tokens: lower-cased runs of letters, apostrophes allowed, from the plain text of the body. MATTR-300 has no value for posts under 300 words. A low coverage share means the post reaches outside its group's common vocabulary more often.</div>

### Vocabulary size at equal corpus size

```js
display(vb ? rarefactionChart(vb.rarefaction, GROUPS, PL, {width: W}) : html`<p class="caption">Not enough posts in this topic.</p>`);
```

<div class="caption">A ${term("rarefaction")} curve: posts are drawn in random order and the number of distinct words seen is plotted against the number of words drawn, averaged over ${20} orders with the band showing their spread. Groups of different size are compared where the curves end, at the smallest group's total. A lower curve is a smaller working vocabulary: the same amount of text, fewer different words.</div>

### How much posts share with one another

```js
display(vb ? overlapTable(vb.jaccard, GROUPS, PL) : html``);
```

<div class="caption">For every pair of posts in a group, the Jaccard overlap of the vocabularies of their first 300 words (shared words divided by all words either uses), averaged over all pairs. Higher means posts in the group draw on more of the same words. The interval bootstraps each post's mean overlap, a rough guide since pairs are not independent.</div>

### Words that mark a side

```js
const cloudMode = facet ? "Within this topic" : view(Inputs.radio(["Adjusted for topic", "Raw"], {label: "Word list", value: "Adjusted for topic"}));
```

```js
const cl = facet ? vb?.clouds : (cloudMode === "Raw" ? c.vocab.clouds : (c.vocab.clouds_adjusted ?? c.vocab.clouds));
display(cl ? wordCloud(cl, {width: W}) : html`<p class="caption">Not enough posts in this topic.</p>`);
```

```js
if (cl) display(Inputs.table(cl.a_words.map((d) => ({...d, side: "human"})).concat(cl.b_words.map((d) => ({...d, side: "AI"}))), {
  columns: ["word", "side", "log2_ratio", "rate_a", "rate_b", "share_a", "share_b"],
  header: {word: "Word", side: "Favours", log2_ratio: "log2 ratio (human / AI)", rate_a: "Per million, human", rate_b: "Per million, AI", share_a: "Share of human posts", share_b: "Share of AI posts"},
  format: {log2_ratio: (x) => x.toFixed(2), rate_a: (x) => x.toFixed(0), rate_b: (x) => x.toFixed(0), share_a: (x) => `${(100 * x).toFixed(0)}%`, share_b: (x) => `${(100 * x).toFixed(0)}%`},
  sort: "log2_ratio", reverse: true, rows: 12
}));
```

<div class="caption">Green words are much commoner in fully human posts, red words in fully AI posts; size is the magnitude of the ${term("relative_frequency", "log2 ratio")} of rates per million words. Only words found in at least ${cl?.min_docs ?? "–"} of the two groups' posts qualify, which keeps out words that are merely rare; ${(cl?.candidates ?? 0).toLocaleString()} words passed. Hover a word for its rates and how many posts use it. ${cl?.adjusted ? html`<b>Adjusted for topic:</b> each word's ratio is computed within each of the ${cl.categories} large categories and pooled, weighting categories by how much text both groups have there, so a word that is "AI-like" only because AI posts are more often about business scores near zero. Switch to Raw to see the pooled list, where business and technology vocabulary dominates the AI side.` : facet ? "Within one topic the raw ratio already holds topic fixed." : "The raw pooled list: topic drives much of it, since AI posts are more often about business and technology."} Personal names (Sarah, Jason, Mr) are a genuine human marker, not an artefact: each appears in dozens of posts from as many different publications, almost none of them AI-labelled.</div>

## Does a post look like AI? One score from all the text features

```js
display(looksLikeCard(c.looks_like, GROUPS, PL, varLabels, {width: W}));
```

<div class="caption">A ${term("logistic_regression", "logistic regression")} on the ${c.looks_like.features.length} text features above (rates log-transformed, then ${term("standardised")}), trained to tell fully human from fully AI posts. Scores for those two groups are out-of-fold (${term("cross_validation", "cross-validation")}), so each post is scored by a model that never saw it; mixed and detection-off posts are scored by the model fitted on all labelled posts. The question it answers is where the detection-off group sits: a histogram shaped like the red row says those posts resemble AI posts on the surface, one like the green row says they resemble human posts. It is a resemblance score, not a detector, and the circularity caution applies: Pangram may react to these same features.</div>

## Titles

```js
for (const v of byScope("titles")) card(v);
if (!facet) for (const v of c.post_level.categorical.filter((v) => v.scope === "titles")) display(categoricalCard(v, POPS, PL, {width: W}));
```

## Topic

```js
const t = c.topic;
const bigCats = t.categories.filter((d) => d.n >= t.min_posts);
display(statRow([
  ["Posts with a category", t.posts_with_category.toLocaleString(), `${pct(t.coverage)} of scanned posts`],
  ["Categories with 30+ posts", bigCats.length.toLocaleString(), `of ${t.categories.length}`],
  ["Label mix differs by category", t.test.p == null ? "–" : `p ${fmtP(t.test.p)}`, t.test.cramers_v == null ? "" : html`${term("cramers_v", "Cramér's V")} ${fmt(t.test.cramers_v)}`]
]));
```

The populations differ in what they write about as well as how. Each publication carries a category from the classifier described on the <a href="./methods">Methods</a> page (one of Substack's 33 leaderboard categories; 64% exact and 81% top-two agreement with Substack's own placement on a blind check), so a stratum below is "publications the classifier put in Business", not a ground-truth topic. The topic selector above the primary tests redraws every post-level card for one category.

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

<div class="caption">Every post-level variable's human-versus-AI δ recomputed with topic held fixed (${term("stratified_delta", "stratified Cliff's δ")}): pairs of posts whose publications share a category, each category weighted by its number of pairs, with 95% bootstrap intervals. Compare with the overall δ in the chart at the top of the page: where this value is much smaller, the overall difference was largely topic mix. Exploratory, outside the correction family.</div>

## Judged features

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

Publications are grouped by Substack's stored fully-AI flag on their recent posts: ${c.definitions.bucket_flag_rule.toLowerCase()} The flag fires only at 100% AI, so "never flagged" publications may still use AI below that line. "Before Pangram" and "after Pangram" mean before and after 21 July 2026, the day Substack's detection went live and the earliest date it will scan. Because publications entered the sample through a random post, prolific ones are over-represented; the bars and medians here are ${term("weighting", "weighted")} by 1/(posts after Pangram), and tests are on the unweighted rows. The topic selector does not apply to this section.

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

<div class="caption">Generated ${c.generated_at.slice(0, 16).replace("T", " ")}. Bootstrap intervals use ${c.definitions.bootstrap_median.toLocaleString()} resamples for medians and ${c.definitions.bootstrap_delta} for δ.</div>

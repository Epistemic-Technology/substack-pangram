---
title: Text features
toc: true
---

# Text features

```js
import {statRow, pct} from "./components/charts.js";
import {histogramCard, facetBlock, looksLikeCard, rarefactionChart, overlapTable, wordCloud} from "./components/compare.js";
import {term} from "./components/glossary.js";
const c = await FileAttachment("./data/comparisons.json").json();
const POPS = ["human", "mixed", "ai"];
const GROUPS = POPS.concat(c.post_level.extra_groups ?? []);
const PL = c.definitions.populations;
const byScope = (scope) => c.post_level.variables.filter((v) => v.scope === scope);
const varLabels = Object.fromEntries(c.post_level.variables.map((v) => [v.key, v.label]));
const W = Math.min(width, 720);
```

The groups, charts, tables and status badges are explained under <a href="./#reading-the-comparison-pages">Reading the comparison pages</a> on the overview. Dotted-underlined terms link to the <a href="./glossary">Statistical glossary</a>.

```js
import {dock} from "./components/sidebar.js";
const saved = localStorage.getItem("sp-topic");
const topicInput = Inputs.select(["All topics", ...c.post_level.categories], {label: "Topic", value: c.post_level.categories.includes(saved) ? saved : "All topics"});
topicInput.addEventListener("input", () => localStorage.setItem("sp-topic", topicInput.value));
const leftover = dock(html`<div class="dock-topic">${topicInput}</div>`, {key: "topic"});
if (leftover) display(leftover);
const topic = Generators.input(topicInput);
```

```js
const facet = topic === "All topics" ? null : topic;
const show = (v) => facet ? facetBlock(v, facet) : v;
const NOTES = {tells_per_k: html`The words and phrases counted are listed under <a href="./methods#tell-words">"AI tell" words</a> on the Methods page.`};
const card = (v) => { const b = show(v); return b ? histogramCard(b, GROUPS, PL, {width: W, note: NOTES[v.key]}) : null; };   // returns the element: display() is block-scoped, so each block displays its own
display(facet
  ? html`<p class="caption">Showing posts from publications the classifier put in <b>${facet}</b> (one of ${c.post_level.categories.length} categories with at least ${c.post_level.category_min_posts} scanned posts). Bins are the same as for all topics, so a facet reads against the whole. Within-topic tests are exploratory, bootstrapped with fewer resamples, and outside the correction family.</p>`
  : html`<p class="caption">Showing every public post. Pick a topic to redraw each post-level card for one publication category on the same axes.</p>`);
```

## Script-measured features

Measured by script on ${c.definitions.text_scope.toLowerCase()} Rates are per thousand words. The feature list was fixed before any comparison was run.

```js
for (const v of byScope("text").filter((v) => v.key !== "mattr")) { const el = card(v); if (el) display(el); }
```

<div class="caption">For the rarer punctuation and formatting features most posts score zero, and the groups differ as much in whether the feature appears at all as in how often. The <a href="./methods#tell-words">listed "AI tell" words</a> are a fixed vocabulary of terms widely reported as over-used by language models; the per-term counts are in the released data. Vocabulary diversity is in the next section.</div>

## Vocabulary

```js
const vb = facet ? c.vocab.by_category?.[facet] : c.vocab;
display(statRow([
  ["Posts with tokens", c.vocab.posts.toLocaleString(), `${(c.vocab.tokens / 1e6).toFixed(1)} million words`],
  ["Distinct words", c.vocab.vocabulary_size.toLocaleString(), "across every group"],
  ["Scope", facet ?? "All topics", facet ? "word lists need 2% of the topic's posts" : "word lists need 1% of posts"]
]));
```

Vocabulary at two scales. Within a post, MATTR (the moving-average type-token ratio) is the share of distinct words in a sliding window, averaged over every window position, so it does not fall with length the way a plain distinct-word count does. The first card uses a 100-word window and is one of the pre-registered text features; the second repeats it with a 300-word window, which asks about variety over a longer stretch and is exploratory. The third is the share of each post's words that fall among its own group's 2,000 commonest, which says how much a post draws on the group's shared stock. Across a group, the questions are how large the vocabulary is at equal corpus size, how much posts overlap with one another, and which words mark each side.

```js
for (const v of byScope("text").filter((v) => v.key === "mattr").concat(byScope("vocab"))) { const el = card(v); if (el) display(el); }
```

<div class="caption">The 100-word MATTR is computed by the feature script on whitespace tokens; the 300-word MATTR and the coverage share use cleaned tokens, lower-cased runs of letters with apostrophes allowed, from the plain text of the body, so the two MATTR values are not on exactly the same footing. MATTR-300 has no value for posts under 300 words. A low coverage share means the post reaches outside its group's common vocabulary more often.</div>

### Vocabulary size at equal corpus size

```js
display(vb ? rarefactionChart(vb.rarefaction, GROUPS, PL, {width: W}) : html`<p class="caption">Not enough posts in this topic.</p>`);
```

<div class="caption">A ${term("rarefaction")} curve: posts are drawn in random order and the number of distinct words seen is plotted against the number of words drawn, averaged over ${20} orders with the band showing their spread. Groups of different size are compared where the curves end, at the smallest group's total. A lower curve is a smaller working vocabulary: the same amount of text, fewer different words.</div>

### How much posts share with one another

```js
display(vb ? overlapTable(vb.jaccard, GROUPS, PL) : html`<p class="caption">Not enough posts in this topic.</p>`);
```

<div class="caption">For every pair of posts in a group, the Jaccard overlap of the vocabularies of their first 300 words (shared words divided by all words either uses), averaged over all pairs. Higher means posts in the group draw on more of the same words. The interval bootstraps each post's mean overlap, a rough guide since pairs are not independent.</div>

### Words that mark a side

```js
const cloudMode = facet ? "Within this topic" : view(Inputs.radio(["Adjusted for topic", "Raw"], {label: "Word list", value: "Adjusted for topic"}));
```

```js
const cl = facet ? vb?.clouds : (cloudMode === "Raw" ? c.vocab.clouds : (c.vocab.clouds_adjusted ?? c.vocab.clouds));
display(cl ? wordCloud(cl, {width: Math.min(width, 960)}) : html`<p class="caption">Not enough posts in this topic.</p>`);
```

```js
if (cl) display(Inputs.table(cl.a_words.map((d) => ({...d, side: "human"})).concat(cl.b_words.map((d) => ({...d, side: "AI"}))), {
  columns: ["word", "side", "log2_ratio", "rate_a", "rate_b", "share_a", "share_b"],
  header: {word: "Word", side: "Favours", log2_ratio: "log2 ratio (human / AI)", rate_a: "Per million, human", rate_b: "Per million, AI", share_a: "Share of human posts", share_b: "Share of AI posts"},
  format: {log2_ratio: (x) => x.toFixed(2), rate_a: (x) => x.toFixed(0), rate_b: (x) => x.toFixed(0), share_a: (x) => `${(100 * x).toFixed(0)}%`, share_b: (x) => `${(100 * x).toFixed(0)}%`},
  sort: "log2_ratio", reverse: true, rows: 12
}));
```

<div class="caption">Above, words much commoner in fully human posts; below, words much commoner in fully AI posts. Words are ordered by the ${term("relative_frequency", "log2 ratio")} of rates per million words and sized by that rank within each panel; the table gives the numbers. Only words found in at least ${cl?.min_docs ?? "–"} of the two groups' posts qualify, which keeps out words that are merely rare; ${(cl?.candidates ?? 0).toLocaleString()} words passed. Hover a word for its rates and how many posts use it. ${cl?.adjusted ? html`<b>Adjusted for topic:</b> each word's ratio is computed within each of the ${cl.categories} large categories and pooled, weighting categories by how much text both groups have there, so a word that is "AI-like" only because AI posts are more often about business scores near zero. Switch to Raw to see the pooled list, where business and technology vocabulary dominates the AI side.` : facet ? "Within one topic the raw ratio already holds topic fixed." : "The raw pooled list: topic drives much of it, since AI posts are more often about business and technology."} Personal names (Sarah, Jason, Mr) are a genuine human marker, not an artifact: each appears in dozens of posts from as many different publications, almost none of them AI-labeled.</div>

## Does a post look like AI? One score from all the text features

```js
display(looksLikeCard(c.looks_like, GROUPS, PL, varLabels, {width: W}));
```

<div class="caption">A ${term("logistic_regression", "logistic regression")} on the ${c.looks_like.features.length} text features above (rates log-transformed, then ${term("standardised", "standardized")}), trained to tell fully human from fully AI posts. Scores for those two groups are out-of-fold (${term("cross_validation", "cross-validation")}), so each post is scored by a model that never saw it; mixed and detection-off posts are scored by the model fitted on all labeled posts. The question it answers is where the detection-off group sits: a histogram shaped like the red row says those posts resemble AI posts on the surface, one like the green row says they resemble human posts. It is a resemblance score, not a detector, and the circularity caution applies: Pangram may react to these same features.</div>

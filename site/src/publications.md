---
title: By publication
---

# By publication

The publications the sample landed on, with how many of their posts were drawn, what the detector said, and how often they posted in the window before and after the cutoff (archive crawl; the after window is the same length, capped at today). A random sample of posts over-represents prolific publications in proportion to their output, which is the right weighting for "what share of posts" and the wrong one for "what share of writers"; the Methods page discusses both.

```js
const pubs = await FileAttachment("./data/publications.json").json();
const posts = await FileAttachment("./data/posts.json").json();
```

```js
const q = view(Inputs.text({label: "Search", placeholder: "publication or author"}));
```

```js
const rows = pubs.filter((u) => !q || `${u.name} ${u.author}`.toLowerCase().includes(q.toLowerCase())).map((u) => ({...u, rate_before: u.freq?.rate_before ?? null, rate_after: u.freq?.rate_after ?? null, flagged_after: u.freq?.flagged_after ?? null,
  words_before: u.freq?.median_wordcount_before ?? null, words_after: u.freq?.median_wordcount_after ?? null, likes_before: u.freq?.median_reactions_before ?? null, likes_after: u.freq?.median_reactions_after ?? null}));
display(html`<p class="caption">${rows.length.toLocaleString()} publications; ${pubs.filter((u) => u.posts > 1).length} with more than one sampled post.</p>`);
display(Inputs.table(rows, {
  columns: ["name", "subs_count", "category_llm", "posts", "scanned", "any_ai", "fully_ai", "rate_before", "rate_after", "words_before", "words_after", "likes_before", "likes_after", "flagged_after"],
  header: {name: "Publication", subs_count: "Subscribers", category_llm: "Category (classifier)", posts: "Sampled", scanned: "Scanned", any_ai: "Any AI", fully_ai: "Fully AI", rate_before: "Posts/wk before", rate_after: "Posts/wk after", words_before: "Words before", words_after: "Words after", likes_before: "Likes before", likes_after: "Likes after", flagged_after: "Flagged after"},
  format: {name: (d, i) => html`<a href=${"https://" + rows[i].host} target="_blank" rel="noopener">${d}</a>`, rate_before: (d) => d == null ? "" : d.toFixed(2), rate_after: (d) => d == null ? "" : d.toFixed(2)},
  width: {name: 300}, rows: 25, sort: "posts", reverse: true
}));
```

---
title: Browse posts
---

# Browse posts

Every post in the sample published since the cutoff, with its outcome and, where scanned, Substack's label and the fraction Pangram called AI. Filter, sort, and download.

```js
import {BAND_LABELS, OUTCOME_LABELS} from "./components/charts.js";
const posts = await FileAttachment("./data/posts.json").json();
```

```js
const outcome = view(Inputs.select(["all", ...Object.keys(OUTCOME_LABELS)], {label: "Outcome", value: "all", format: (d) => d === "all" ? "All" : OUTCOME_LABELS[d]}));
const band = view(Inputs.select(["all", ...Object.keys(BAND_LABELS)], {label: "Band", value: "all", format: (d) => d === "all" ? "All" : BAND_LABELS[d]}));
const q = view(Inputs.text({label: "Search", placeholder: "title, publication, author"}));
```

```js
const rows = posts.filter((p) => (outcome === "all" || p.outcome === outcome) && (band === "all" || p.band === band)
  && (!q || `${p.title} ${p.pub} ${p.author}`.toLowerCase().includes(q.toLowerCase())));
display(html`<p class="caption">${rows.length.toLocaleString()} posts. ${Inputs.button("Download CSV", {reduce: () => {
  const cols = ["id", "date", "title", "url", "pub", "author", "type", "audience", "wordcount", "reactions", "comments", "restacks", "subs_tier", "category", "category_llm", "outcome", "label", "fraction_ai", "fraction_assisted", "fraction_human", "stored_flag"];
  const esc = (v) => v == null ? "" : `"${String(v).replaceAll('"', '""')}"`;
  const csv = [cols.join(","), ...rows.map((r) => cols.map((c) => esc(r[c])).join(","))].join("\n");
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([csv], {type: "text/csv"})); a.download = "ai-census-posts.csv"; a.click();
}})}</p>`);
display(Inputs.table(rows, {
  columns: ["date", "title", "pub", "type", "audience", "wordcount", "reactions", "outcome", "label", "fraction_ai"],
  header: {date: "Date", title: "Title", pub: "Publication", type: "Type", audience: "Audience", wordcount: "Words", reactions: "Likes", outcome: "Outcome", label: "Substack label", fraction_ai: "AI fraction"},
  format: {date: (d) => d?.slice(0, 10), title: (d, i) => html`<a href=${rows[i].url} target="_blank" rel="noopener">${d}</a>`, outcome: (d) => OUTCOME_LABELS[d] ?? d, fraction_ai: (d) => d == null ? "" : d.toFixed(2)},
  width: {title: 280, pub: 160}, rows: 25, sort: "date", reverse: true
}));
```

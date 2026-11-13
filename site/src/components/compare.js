// Charts and tables for the Comparisons page. Data shape: see src/substack_pangram/compare.py.
import * as Plot from "npm:@observablehq/plot";
import {html} from "npm:htl";

export const GROUP_COLORS = {
  human: "var(--band-fully-human)", mixed: "var(--band-partially-ai)", ai: "var(--band-fully-ai)",
  never: "var(--band-fully-human)", sometimes: "var(--band-partially-ai)", always: "var(--band-fully-ai)",
  never_ai: "var(--band-fully-human)", partial: "var(--band-partially-ai)", always_ai: "var(--band-fully-ai)"
};

const STATUS_LABELS = {discovery: "Discovery", borderline: "Borderline", significant: "Significant (primary)", none: "No difference detected", untested: "Not tested", exploratory: "Exploratory (uncorrected)"};

export const fmt = (x, d = 2) => x == null || Number.isNaN(x) ? "–" : Math.abs(x) >= 100 ? Math.round(x).toLocaleString() : Number(x).toFixed(d);
export const fmtP = (p) => p == null ? "–" : p < 0.001 ? "<0.001" : p.toFixed(3);
export const badge = (status) => html`<span class="status status-${status}">${STATUS_LABELS[status] ?? status}</span>`;

// Quantile curves: for each group, the value at every quantile from 0 to 1. Reads like an ECDF turned on its
// side; a curve further right is larger at that quantile. Symlog handles the many zeros in count data.
export function quantilePlot(block, groups, labels, {width = 420, height = 220} = {}) {
  const rows = [];
  for (const g of groups) {
    const q = block.quantiles?.[g];
    if (!q) continue;
    q.forEach((v, i) => rows.push({group: labels[g], value: v, quantile: i / (q.length - 1)}));
  }
  if (!rows.length) return html`<p class="caption">No data yet.</p>`;
  const domain = groups.map((g) => labels[g]);
  const range = groups.map((g) => GROUP_COLORS[g]);
  return Plot.plot({
    width, height, marginLeft: 44, marginRight: 12,
    x: block.log
      ? {label: block.label, type: "symlog", grid: true, ticks: [0, 1, 10, 100, 1000, 10000, 100000].filter((t) => t <= 2 * Math.max(...rows.map((r) => r.value))), tickFormat: "~s"}
      : {label: block.label, grid: true},
    y: {label: "Share of posts at or below ↑", domain: [0, 1], tickFormat: ".0%"},
    color: {domain, range, legend: true},
    marks: [
      Plot.lineY(rows, {x: "value", y: "quantile", stroke: "group", strokeWidth: 2, curve: "step-after"}),
      Plot.tip(rows, Plot.pointer({x: "value", y: "quantile", stroke: "group", title: (d) => `${d.group}\n${(100 * d.quantile).toFixed(0)}th percentile: ${fmt(d.value)}`}))
    ]
  });
}

// Medians (with bootstrap intervals) per group, then the pairwise tests.
export function resultTable(block, groups, labels, {weighted = false} = {}) {
  const s = block.summary ?? {};
  const med = (g) => {
    const x = s[g];
    if (!x || !x.n) return "–";
    const m = weighted && x.weighted_median != null ? x.weighted_median : x.median;
    const c = weighted && x.weighted_ci ? x.weighted_ci : x.ci;
    return html`${fmt(m)}${c ? html` <span class="muted">(${fmt(c[0])}–${fmt(c[1])})</span>` : ""}`;
  };
  return html`<table class="results">
    <thead><tr><th>Group</th><th>n</th><th>${weighted ? "Weighted median" : "Median"} (95% CI)</th><th>Quartiles</th></tr></thead>
    <tbody>${groups.map((g) => html`<tr><td><span class="swatch" style="background:${GROUP_COLORS[g]}"></span>${labels[g]}</td><td>${(s[g]?.n ?? 0).toLocaleString()}</td><td>${med(g)}</td><td class="muted">${s[g]?.n ? `${fmt(s[g].q1)} – ${fmt(s[g].q3)}` : "–"}</td></tr>`)}</tbody>
    <thead><tr><th>Pair</th><th>Cliff's δ (95% CI)</th><th>P(a &gt; b)</th><th>p ${block.primary ? "" : "/ adjusted"}</th></tr></thead>
    <tbody>${(block.pairwise ?? []).map((pw) => html`<tr><td>${labels[pw.a]} vs ${labels[pw.b]}</td>
      <td>${pw.delta == null ? "–" : html`${fmt(pw.delta)} <span class="muted">(${fmt(pw.delta_ci?.[0])} to ${fmt(pw.delta_ci?.[1])})</span>`}</td>
      <td>${pw.prob_a_gt_b == null ? "–" : `${(100 * pw.prob_a_gt_b).toFixed(0)}%`}</td>
      <td>${fmtP(pw.p)}${block.primary ? "" : ` / ${fmtP(pw.p_adj)}`} ${badge(pw.status)}</td></tr>`)}</tbody>
  </table>`;
}

// One variable: plot on the left, table on the right.
export function variableCard(block, groups, labels, opts = {}) {
  const gate = block.kw_p == null ? "" : html`<span class="muted">Kruskal-Wallis p ${fmtP(block.kw_p)}</span>`;
  return html`<div class="var-card">
    <h4>${block.label} ${block.primary ? html`<span class="primary-tag">primary</span>` : ""} ${gate}</h4>
    <div class="var-body">
      <div>${quantilePlot(block, groups, labels, opts)}</div>
      <div>${resultTable(block, groups, labels, opts)}</div>
    </div>
  </div>`;
}

// Stacked bars of category shares per group, with the test underneath.
export function categoricalCard(block, groups, labels, {width = 520} = {}) {
  const rows = [];
  for (const g of groups) for (const c of block.cats) rows.push({group: labels[g], category: c, share: block.shares?.[g]?.[c] ?? 0, count: block.table?.[g]?.[c] ?? 0});
  const n = groups.map((g) => Object.values(block.table?.[g] ?? {}).reduce((a, b) => a + b, 0));
  const plot = Plot.plot({
    width, height: 40 + 28 * groups.length, marginLeft: 110, marginRight: 60,
    x: {label: "Share of posts →", domain: [0, 1], tickFormat: ".0%"},
    y: {label: null, domain: groups.map((g) => labels[g])},
    color: {legend: true, domain: block.cats, scheme: "Observable10"},
    marks: [
      Plot.barX(rows, {x: "share", y: "group", fill: "category", order: block.cats, title: (d) => `${d.group} · ${d.category}: ${(100 * d.share).toFixed(1)}% (${d.count})`}),
      Plot.text(groups.map((g, i) => ({group: labels[g], n: n[i]})), {x: 1, y: "group", text: (d) => `n=${d.n.toLocaleString()}`, textAnchor: "start", dx: 6, fill: "var(--theme-foreground-muted)"})
    ]
  });
  return html`<div class="var-card">
    <h4>${block.label}</h4>
    ${plot}
    <div class="caption">${block.test === "fisher" ? "Fisher's exact" : "Chi-square"} p ${fmtP(block.p)}${block.p_adj != null ? ` / adjusted ${fmtP(block.p_adj)}` : ""}${block.cramers_v != null ? `, Cramér's V ${fmt(block.cramers_v)}` : ""} ${badge(block.status)}</div>
  </div>`;
}

// Compact overview: one row per variable, the human-vs-AI delta as a dot with its interval.
export function deltaSummary(blocks, a, b, labels, {width = 640} = {}) {
  const rows = blocks.flatMap((blk) => (blk.pairwise ?? []).filter((pw) => pw.a === a && pw.b === b && pw.delta != null)
    .map((pw) => ({label: blk.label, delta: pw.delta, lo: pw.delta_ci?.[0], hi: pw.delta_ci?.[1], status: pw.status, primary: blk.primary})));
  if (!rows.length) return html`<p class="caption">Nothing to summarise yet.</p>`;
  rows.sort((x, y) => y.delta - x.delta);
  const colorOf = (s) => s === "discovery" || s === "significant" ? "var(--theme-foreground)" : s === "borderline" ? "var(--band-partially-ai)" : "var(--theme-foreground-faint)";
  return Plot.plot({
    width, height: 24 + 20 * rows.length, marginLeft: 290, marginRight: 20,
    x: {label: `Cliff's δ, ${labels[a]} vs ${labels[b]} →`, domain: [-1, 1], grid: true},
    y: {label: null, domain: rows.map((r) => r.label)},
    marks: [
      Plot.ruleX([0]),
      Plot.ruleY(rows, {x1: "lo", x2: "hi", y: "label", stroke: (d) => colorOf(d.status), strokeWidth: 1.5}),
      Plot.dot(rows, {x: "delta", y: "label", fill: (d) => colorOf(d.status), r: 4, title: (d) => `${d.label}\nδ = ${fmt(d.delta)} (${fmt(d.lo)} to ${fmt(d.hi)})\n${STATUS_LABELS[d.status]}`})
    ]
  });
}

// Per-question agreement between the cheap judge and the reference, on the posts both scored.
export function agreementTable(agreement, minAgreement) {
  const qs = Object.entries(agreement).filter(([, a]) => a.n);
  if (!qs.length) return html`<p class="caption">The second judge has not scored the subsample yet.</p>`;
  return html`<table class="results">
    <thead><tr><th>Question</th><th>Posts</th><th>Agreement</th><th>Cohen's κ</th><th>Extended?</th></tr></thead>
    <tbody>${qs.map(([q, a]) => html`<tr><td>${q.replace(/_/g, " ")}</td><td>${a.n.toLocaleString()}</td><td>${(100 * a.agreement).toFixed(1)}%</td><td>${fmt(a.kappa)}</td>
      <td>${a.agreement >= minAgreement ? "yes" : html`<span class="muted">no, below ${(100 * minAgreement).toFixed(0)}%</span>`}</td></tr>`)}</tbody>
  </table>`;
}

// Share of posts labelled AI per publication category, with Wilson intervals, largest share first.
export function categoryShareChart(cats, {width = 640, minPosts = 30, key = "share_fully_ai", ciKey = "ci_fully_ai", label = "Share of posts fully AI →"} = {}) {
  const rows = cats.filter((c) => c.n >= minPosts).map((c) => ({...c, share: c[key], lo: c[ciKey][0], hi: c[ciKey][1]})).sort((a, b) => b.share - a.share);
  if (!rows.length) return html`<p class="caption">No category has ${minPosts} posts yet.</p>`;
  return Plot.plot({
    width, height: 30 + 20 * rows.length, marginLeft: 170, marginRight: 60,
    x: {label, domain: [0, Math.min(1, Math.max(...rows.map((r) => r.hi)) + 0.05)], tickFormat: ".0%", grid: true},
    y: {label: null, domain: rows.map((r) => r.category)},
    marks: [
      Plot.ruleY(rows, {x1: "lo", x2: "hi", y: "category", stroke: "var(--theme-foreground-faint)", strokeWidth: 1.5}),
      Plot.dot(rows, {x: "share", y: "category", fill: "var(--band-fully-ai)", r: 4, title: (d) => `${d.category}\n${(100 * d.share).toFixed(1)}% (${(100 * d.lo).toFixed(0)}–${(100 * d.hi).toFixed(0)}%)\n${d.n.toLocaleString()} posts from ${d.publications.toLocaleString()} publications`}),
      Plot.text(rows, {x: "hi", y: "category", text: (d) => `n=${d.n.toLocaleString()}`, textAnchor: "start", dx: 6, fill: "var(--theme-foreground-muted)", fontSize: 10})
    ]
  });
}

// Overall human-vs-AI delta beside the within-category (topic-adjusted) delta, one row per variable.
export function strataSummary(blocks, labels, {width = 640} = {}) {
  const rows = [];
  for (const blk of blocks) {
    const pw = (blk.pairwise ?? []).find((p) => p.a === "human" && p.b === "ai" && p.delta != null);
    const st = blk.stratified;
    if (!pw || !st || st.delta == null) continue;
    rows.push({label: blk.label, overall: pw.delta, adjusted: st.delta, lo: st.delta_ci[0], hi: st.delta_ci[1], strata: st.n_strata, primary: blk.primary});
  }
  if (!rows.length) return html`<p class="caption">Nothing to show yet.</p>`;
  rows.sort((x, y) => y.overall - x.overall);
  const long = rows.flatMap((r) => [{label: r.label, kind: "Overall", delta: r.overall}, {label: r.label, kind: "Within topic", delta: r.adjusted}]);
  return Plot.plot({
    width, height: 24 + 20 * rows.length, marginLeft: 290, marginRight: 20,
    x: {label: `Cliff's δ, ${labels.human} vs ${labels.ai} →`, domain: [-1, 1], grid: true},
    y: {label: null, domain: rows.map((r) => r.label)},
    color: {domain: ["Overall", "Within topic"], range: ["var(--theme-foreground-faint)", "var(--theme-foreground)"], legend: true},
    marks: [
      Plot.ruleX([0]),
      Plot.ruleY(rows, {x1: "lo", x2: "hi", y: "label", stroke: "var(--theme-foreground)", strokeWidth: 1.5}),
      Plot.link(rows, {x1: "overall", x2: "adjusted", y: "label", stroke: "var(--theme-foreground-faintest)"}),
      Plot.dot(long, {x: "delta", y: "label", fill: "kind", r: 4, title: (d) => `${d.label}\n${d.kind}: δ = ${fmt(d.delta)}`})
    ]
  });
}

// Human-vs-AI delta within each category that has enough posts in both groups.
export function forestPlot(blk, {width = 520} = {}) {
  const rows = (blk.per_category ?? []).filter((r) => r.delta != null).map((r) => ({...r, lo: r.delta_ci[0], hi: r.delta_ci[1]}));
  if (!rows.length) return html`<p class="caption">No category has enough posts in both groups.</p>`;
  const pooled = blk.stratified?.delta;
  return html`<div class="var-card"><h4>${blk.label}${blk.primary ? html` <span class="primary-tag">primary</span>` : ""} <span class="muted">within-topic δ ${fmt(pooled)} (${fmt(blk.stratified?.delta_ci?.[0])} to ${fmt(blk.stratified?.delta_ci?.[1])}), ${blk.stratified?.n_strata} categories</span></h4>
  ${Plot.plot({
    width, height: 30 + 18 * rows.length, marginLeft: 170, marginRight: 70,
    x: {label: "Cliff's δ, human vs AI →", domain: [-1, 1], grid: true},
    y: {label: null, domain: rows.map((r) => r.stratum)},
    marks: [
      Plot.ruleX([0]),
      pooled == null ? null : Plot.ruleX([pooled], {stroke: "var(--band-fully-ai)", strokeDasharray: "4 3"}),
      Plot.ruleY(rows, {x1: "lo", x2: "hi", y: "stratum", stroke: "var(--theme-foreground-faint)", strokeWidth: 1.5}),
      Plot.dot(rows, {x: "delta", y: "stratum", fill: (d) => d.lo > 0 || d.hi < 0 ? "var(--theme-foreground)" : "var(--theme-foreground-faint)", r: 3.5, title: (d) => `${d.stratum}\nδ = ${fmt(d.delta)} (${fmt(d.lo)} to ${fmt(d.hi)})\n${d.n_a} human, ${d.n_b} AI posts`}),
      Plot.text(rows, {x: 1, y: "stratum", text: (d) => `${d.n_a}/${d.n_b}`, textAnchor: "start", dx: 6, fill: "var(--theme-foreground-muted)", fontSize: 10})
    ]
  })}</div>`;
}

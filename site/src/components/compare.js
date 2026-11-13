// Charts and tables for the Comparisons page (histogram cards, category charts, judge tables). Data shape: see
// src/substack_pangram/compare.py.
import * as Plot from "npm:@observablehq/plot";
import {html, svg} from "npm:htl";
import {term} from "./glossary.js";
import {ticks as d3ticks} from "npm:d3-array";
import cloud from "npm:d3-cloud@1.2.7";

export const GROUP_COLORS = {
  human: "var(--band-fully-human)", mixed: "var(--band-partially-ai)", ai: "var(--band-fully-ai)",
  never: "var(--band-fully-human)", sometimes: "var(--band-partially-ai)", always: "var(--band-fully-ai)",
  never_ai: "var(--band-fully-human)", partial: "var(--band-partially-ai)", always_ai: "var(--band-fully-ai)",
  disabled: "var(--theme-foreground-muted)"
};

const STATUS_LABELS = {discovery: "Discovery", borderline: "Borderline", significant: "Significant (primary)", none: "No difference detected", untested: "Not tested", exploratory: "Exploratory (uncorrected)"};

export const fmt = (x, d = 2) => x == null || Number.isNaN(x) ? "–" : Math.abs(x) >= 100 ? Math.round(x).toLocaleString() : Number(x).toFixed(d);
export const fmtP = (p) => p == null ? "–" : p < 0.001 ? "<0.001" : p.toFixed(3);
export const badge = (status) => html`<span class="status status-${status}">${STATUS_LABELS[status] ?? status}</span>`;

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
  const pairs = (block.pairwise ?? []).concat(block.extra_pairwise ?? []);
  const hasAdj = pairs.some((pw) => pw.p_adj != null);
  const row = (pw) => html`<tr><td>${labels[pw.a]} vs ${labels[pw.b]}</td>
      <td>${pw.delta == null ? "–" : html`${fmt(pw.delta)} <span class="muted">(${fmt(pw.delta_ci?.[0])} to ${fmt(pw.delta_ci?.[1])})</span>`}</td>
      <td>${pw.prob_a_gt_b == null ? "–" : `${(100 * pw.prob_a_gt_b).toFixed(0)}%`}</td>
      <td>${fmtP(pw.p)}${hasAdj ? ` / ${fmtP(pw.p_adj)}` : ""} ${badge(pw.status)}</td></tr>`;
  return html`<table class="results">
    <thead><tr><th>Group</th><th>n</th><th>${weighted ? "Weighted median" : "Median"} (95% CI)</th><th>Quartiles</th></tr></thead>
    <tbody>${groups.map((g) => html`<tr><td><span class="swatch" style="background:${GROUP_COLORS[g]}"></span>${labels[g]}</td><td>${(s[g]?.n ?? 0).toLocaleString()}</td><td>${med(g)}</td><td class="muted">${s[g]?.n ? `${fmt(s[g].q1)} – ${fmt(s[g].q3)}` : "–"}</td></tr>`)}</tbody>
    <thead><tr><th>Pair</th><th>${term("cliffs_delta", "Cliff's δ")} (95% CI)</th><th>${term("prob_superiority", "P(a > b)")}</th><th>${term("p_value", "p")}${hasAdj ? html` / ${term("bh", "adjusted")}` : ""}</th></tr></thead>
    <tbody>${pairs.map(row)}</tbody>
  </table>`;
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

// Within-topic human-vs-AI delta, one row per variable, in the same form as the category share charts.
export function strataSummary(blocks, labels, {width = 640} = {}) {
  const rows = [];
  for (const blk of blocks) {
    const st = blk.stratified;
    if (!st || st.delta == null) continue;
    rows.push({label: blk.label, delta: st.delta, lo: st.delta_ci[0], hi: st.delta_ci[1], strata: st.n_strata, primary: blk.primary});
  }
  if (!rows.length) return html`<p class="caption">Nothing to show yet.</p>`;
  rows.sort((x, y) => y.delta - x.delta);
  return Plot.plot({
    width, height: 30 + 20 * rows.length, marginLeft: 290, marginRight: 60,
    x: {label: `Within-topic Cliff's δ, ${labels.human} vs ${labels.ai} →`, domain: [-1, 1], grid: true},
    y: {label: null, domain: rows.map((r) => r.label)},
    marks: [
      Plot.ruleX([0]),
      Plot.ruleY(rows, {x1: "lo", x2: "hi", y: "label", stroke: "var(--theme-foreground-faint)", strokeWidth: 1.5}),
      Plot.dot(rows, {x: "delta", y: "label", fill: "var(--band-fully-ai)", r: 4, title: (d) => `${d.label}\nwithin-topic δ = ${fmt(d.delta)} (${fmt(d.lo)} to ${fmt(d.hi)})\n${d.strata} categories`}),
      Plot.text(rows, {x: "hi", y: "label", text: (d) => `${d.strata} topics`, textAnchor: "start", dx: 6, fill: "var(--theme-foreground-muted)", fontSize: 10})
    ]
  });
}

// Histogram, one facet per group, on shared bins from the export. Each bar is the share of that group's posts
// in the bin, so facets with different n read on the same scale. Log variables get log-spaced bins with the
// zeros drawn as one extra bar at the left edge; the last bin absorbs everything above the pooled 99th
// percentile. A rule marks the group median.
export function histogramPlot(block, groups, labels, {width = 640, weighted = false, facetHeight = 84} = {}) {
  const h = block.histogram;
  if (!h) return html`<p class="caption">No data yet.</p>`;
  const edges = h.edges, nb = edges.length - 1, ratio = edges[1] / edges[0];
  const useW = weighted && h.weighted;
  const zeroBar = h.zero_bar ?? h.log;
  const anyZeros = zeroBar && groups.some((g) => (useW ? h.weighted[g]?.zeros : h.zeros[g]) > 0);
  const binW = edges[1] - edges[0];
  // Integer counts with one-unit bins are centred on their integer, with the zero bar at 0 on the same axis.
  const unit = !h.log && h.integer && edges.every((e, i) => i === 0 || e - edges[i - 1] === 1);
  const off = unit ? 0.5 : 0;
  const zeroBin = anyZeros ? (h.log ? {x1: edges[0] / ratio, x2: edges[0]} : {x1: edges[0] - binW - off, x2: edges[0] - off}) : null;
  const zeroMid = zeroBin ? (h.log ? Math.sqrt(zeroBin.x1 * zeroBin.x2) : (zeroBin.x1 + zeroBin.x2) / 2) : null;
  const rows = [], meds = [];
  for (const g of groups) {
    const counts = h.counts[g] ?? [];
    const n = counts.reduce((a, b) => a + b, 0) + (h.zeros[g] ?? 0);
    if (!n) continue;
    const shares = useW && h.weighted[g] ? h.weighted[g].shares : counts.map((c) => c / n);
    counts.forEach((c, i) => rows.push({group: labels[g], g, x1: edges[i] - off, x2: edges[i + 1] - off, value: edges[i], share: shares[i], count: c, last: i === nb - 1, overflow: h.overflow[g] ?? 0}));
    if (zeroBin) rows.push({group: labels[g], g, ...zeroBin, share: useW && h.weighted[g] ? h.weighted[g].zeros : (h.zeros[g] ?? 0) / n, count: h.zeros[g] ?? 0, zero: true});
    const s = block.summary?.[g];
    const m = useW && s?.weighted_median != null ? s.weighted_median : s?.median;
    if (m != null) meds.push({group: labels[g], g, median: m, x: zeroBar && m <= 0 ? (zeroMid ?? edges[0]) : Math.min(m, h.clip)});
  }
  if (!rows.length) return html`<p class="caption">No data yet.</p>`;
  const domain = groups.map((g) => labels[g]);
  const range = groups.map((g) => GROUP_COLORS[g]);
  const lo = zeroBin ? zeroBin.x1 : edges[0] - off, hi = edges[nb] - off;
  // The y axis follows the binned values; a zero bar taller than that is clamped (drawn translucent) and its
  // true share goes into the facet label, so a feature most posts lack still shows the shape among the rest.
  const yMax = Math.max(1e-6, ...rows.filter((d) => !d.zero).map((d) => d.share)) * 1.1;
  for (const d of rows) if (d.zero && d.share > yMax) { d.trueShare = d.share; d.share = yMax; d.clamped = true; }
  const zeroShare = {};
  for (const d of rows) if (d.zero) zeroShare[d.group] = d.trueShare ?? d.share;
  const facetLabel = (g) => zeroShare[g] != null ? `${g} · ${(100 * zeroShare[g]).toFixed(0)}% none` : g;
  let x;
  if (h.log) {
    const ticks = [];
    for (let e = Math.ceil(Math.log10(edges[0])); 10 ** e <= hi; e++) for (const m of (Math.log10(hi / edges[0]) < 2.5 ? [1, 2, 5] : [1])) if (10 ** e * m >= edges[0] && 10 ** e * m <= hi) ticks.push(10 ** e * m);
    x = {type: "log", domain: [lo, hi], label: block.label, ticks, tickFormat: d3format, grid: true};
  } else {
    const step = unit ? Math.max(1, Math.ceil(nb / 10)) : null;
    x = {domain: [lo, hi], label: block.label, grid: true, ticks: unit ? Array.from({length: Math.floor(edges[nb - 1] / step) + 1}, (_, i) => i * step) : d3ticks(edges[0], hi, 8).filter((t) => t >= edges[0]), tickFormat: unit ? "d" : undefined};
  }
  const fv = (v) => h.integer ? Math.round(v).toLocaleString() : fmt(v);
  // Median labels sit to the right of the rule unless the rule is in the right third, where the facet label lives.
  const frac = (v) => h.log ? Math.log(v / lo) / Math.log(hi / lo) : (v - lo) / (hi - lo);
  const right = (v) => frac(v) > 0.66;
  const medLabel = (d) => `median ${h.integer && Number.isInteger(d.median) ? d.median.toLocaleString() : h.integer ? d.median.toFixed(1) : fmt(d.median)}`;
  const shareOf = (d) => d.trueShare ?? d.share;
  const fmtRange = (d) => d.zero ? "exactly 0" : d.last && d.overflow ? `${fv(d.value ?? d.x1)} and above` : h.integer ? (d.x2 - d.x1 <= 1 ? fv(d.value ?? d.x1) : `${fv(d.x1)} – ${fv(d.x2 - 1)}`) : `${fv(d.x1)} – ${fv(d.x2)}`;
  // Plot leaves the first tick of a log axis unlabelled, so the zero bin's label is drawn as a text mark under the last facet.
  const zeroLabel = zeroBin ? [Plot.text([{x: zeroMid, group: domain[domain.length - 1]}], {x: "x", fy: "group", frameAnchor: "bottom", dy: 16, text: () => "0", fontSize: 10, fill: "currentColor"})] : [];
  return Plot.plot({
    width, height: 30 + facetHeight * domain.length + 30, marginLeft: 44, marginRight: 70, marginBottom: 34,
    x, y: {label: useW ? "Weighted share ↑" : "Share of group ↑", tickFormat: ".0%", grid: true, domain: [0, yMax]},
    fy: {domain, label: null, axis: null, padding: 0.12},
    color: {domain, range},
    marks: [
      Plot.rectY(rows, {x1: "x1", x2: "x2", y: "share", fy: "group", fill: "group", inset: 1, rx: 2, fillOpacity: (d) => (d.last && d.overflow) || d.clamped ? 0.45 : 1,
        title: (d) => `${d.group}\n${fmtRange(d)}: ${(100 * shareOf(d)).toFixed(1)}% (${d.count.toLocaleString()} posts${d.last && d.overflow ? `, ${d.overflow} above ${fmt(d.x2)}` : ""}${d.clamped ? "; bar cut to fit" : ""})`}),
      Plot.ruleX(meds, {x: "x", fy: "group", stroke: "var(--theme-foreground)", strokeWidth: 1.5}),
      Plot.text(meds.filter((d) => !right(d.x)), {x: "x", fy: "group", frameAnchor: "top", dy: 2, dx: 4, textAnchor: "start", text: medLabel, fill: "var(--theme-foreground)", fontSize: 11}),
      Plot.text(meds.filter((d) => right(d.x)), {x: "x", fy: "group", frameAnchor: "top", dy: 2, dx: -4, textAnchor: "end", text: medLabel, fill: "var(--theme-foreground)", fontSize: 11}),
      Plot.text(domain.map((d) => ({group: d})), {fy: "group", frameAnchor: "top-right", dy: 2, text: (d) => facetLabel(d.group), fill: "var(--theme-foreground-muted)", fontSize: 11}),
      Plot.ruleY([0]),
      ...zeroLabel
    ]
  });
}

const d3format = (d) => d >= 1000 ? `${Math.round(d / 1000)}k` : d >= 1 ? String(Math.round(d)) : String(+d.toPrecision(1));

// The same variable restricted to one publication category: the facet's counts on the whole's bins, its own
// medians and (exploratory) pairwise results, everything else inherited from the overall block.
export function facetBlock(block, category) {
  const cb = block.by_category?.[category];
  if (!cb) return null;
  return {...block, summary: cb.summary, histogram: cb.histogram ? {...block.histogram, ...cb.histogram} : null,
    pairwise: cb.pairwise, extra_pairwise: cb.extra_pairwise, kw_p: cb.kw_p, facet: category, primary: false};
}

// The resemblance score: a logistic model on the text features, trained on fully human against fully AI. The
// histogram of its out-of-fold score per group, the table, and the coefficients that drive it.
export function looksLikeCard(ll, groups, labels, varLabels, {width = 640} = {}) {
  if (!ll?.histogram) return html`<p class="caption">Not enough posts with text features to fit the model yet.</p>`;
  const coefs = ll.coefficients.slice(0, 12).map((d) => ({label: varLabels[d.key] ?? d.key, coef: d.coef}));
  const coefPlot = Plot.plot({
    width, height: 20 + 18 * coefs.length + 30, marginLeft: 300, marginRight: 20,
    x: {label: "Standardised coefficient (positive = more AI-like) →", grid: true},
    y: {label: null, domain: coefs.map((d) => d.label)},
    marks: [Plot.ruleX([0]), Plot.barX(coefs, {x: "coef", y: "label", fill: (d) => d.coef > 0 ? GROUP_COLORS.ai : GROUP_COLORS.human, inset: 1, rx: 2, title: (d) => `${d.label}: ${fmt(d.coef, 3)}`})]
  });
  return html`<div class="var-card">
    <h4>${ll.label} <span class="muted">${term("auc", "AUC")} ${fmt(ll.auc, 3)}, accuracy ${(100 * ll.accuracy).toFixed(1)}%, ${ll.folds}-fold ${term("cross_validation", "cross-validation")}</span></h4>
    <div class="var-stack">
      <div>${histogramPlot(ll, groups, labels, {width})}</div>
      <div>${resultTable(ll, groups, labels)}</div>
      <div>${coefPlot}</div>
    </div>
  </div>`;
}

// One variable as a histogram card: the plot at full width, the same result table underneath.
export function histogramCard(block, groups, labels, opts = {}) {
  const gate = block.kw_p == null ? "" : html`<span class="muted">${term("kruskal_wallis", "Kruskal-Wallis")} p ${fmtP(block.kw_p)}</span>`;
  return html`<div class="var-card">
    <h4>${block.label}${block.facet ? html` <span class="muted">· ${block.facet}</span>` : ""} ${block.primary ? html`<span class="primary-tag">primary</span>` : ""} ${gate}</h4>
    <div class="var-stack">
      <div>${histogramPlot(block, groups, labels, opts)}</div>
      <div>${resultTable(block, groups, labels, opts)}</div>
    </div>
  </div>`;
}

// ---- Vocabulary (data shape: src/substack_pangram/vocab.py)

// Distinct words against words drawn, one line per group with its 95% band over random post orders. The x axis
// is logarithmic because the checkpoints are geometric; every group stops at the smallest group's total.
export function rarefactionChart(raref, groups, labels, {width = 640, height = 300} = {}) {
  const pts = raref?.checkpoints ?? [];
  const rows = [], bands = [];
  for (const g of groups) {
    const c = raref?.curves?.[g];
    if (!c) continue;
    pts.forEach((x, i) => { rows.push({group: labels[g], g, x, y: c.mean[i]}); bands.push({group: labels[g], g, x, lo: c.lo[i], hi: c.hi[i]}); });
  }
  if (!rows.length) return html`<p class="caption">Not enough posts for a curve yet.</p>`;
  const domain = groups.filter((g) => raref.curves[g]).map((g) => labels[g]);
  const range = groups.filter((g) => raref.curves[g]).map((g) => GROUP_COLORS[g]);
  return Plot.plot({
    width, height, marginLeft: 54, marginRight: 110,
    x: {type: "log", label: "Words drawn →", tickFormat: "~s", grid: true},
    y: {label: "Distinct words ↑", tickFormat: "~s", grid: true},
    color: {domain, range, legend: true},
    marks: [
      Plot.areaY(bands, {x: "x", y1: "lo", y2: "hi", fill: "group", fillOpacity: 0.15}),
      Plot.lineY(rows, {x: "x", y: "y", stroke: "group", strokeWidth: 2}),
      Plot.text(rows.filter((d, i, a) => d.x === pts[pts.length - 1]), {x: "x", y: "y", text: (d) => `${d.group} ${Math.round(d.y).toLocaleString()}`, textAnchor: "start", dx: 6, fill: "group", fontSize: 11}),
      Plot.tip(rows, Plot.pointer({x: "x", y: "y", stroke: "group", title: (d) => `${d.group}\n${d.x.toLocaleString()} words drawn: ${Math.round(d.y).toLocaleString()} distinct`}))
    ]
  });
}

// Mean pairwise overlap of post vocabularies per group, with its rough interval.
export function overlapTable(jac, groups, labels) {
  const rows = groups.filter((g) => jac?.[g]?.mean != null);
  if (!rows.length) return html`<p class="caption">Not enough posts yet.</p>`;
  return html`<table class="results">
    <thead><tr><th>Group</th><th>Posts</th><th>Mean overlap (${term("jaccard", "Jaccard")})</th><th>95% interval</th></tr></thead>
    <tbody>${rows.map((g) => html`<tr><td><span class="swatch" style="background:${GROUP_COLORS[g]}"></span>${labels[g]}</td><td>${jac[g].n.toLocaleString()}</td><td>${(100 * jac[g].mean).toFixed(2)}%</td><td class="muted">${(100 * jac[g].ci[0]).toFixed(2)}–${(100 * jac[g].ci[1]).toFixed(2)}%</td></tr>`)}</tbody>
  </table>`;
}

// Relative word clouds, side by side: words much commoner in fully human posts (green, left) and in fully AI
// posts (red, right), each sized by the magnitude of its log2 rate ratio on one shared scale. Laid out with
// d3-cloud; the table under them is the accessible view with the exact rates.
export function wordCloud(clouds, {width = 640, height = 440, perSide = 60} = {}) {
  if (!clouds?.a_words?.length) return html`<p class="caption">No words pass the frequency floor yet.</p>`;
  const human = clouds.a_words.slice(0, perSide).map((d) => ({...d, side: "human"}));
  const ai = clouds.b_words.slice(0, perSide).map((d) => ({...d, side: "ai"}));
  const w = Math.floor((width - 16) / 2);
  // Words are sized by their rank within the panel (the list is already sorted by ratio), so both clouds fill
  // their box however bunched the ratios are; the table carries the comparable numbers.
  const maxSize = Math.max(22, w / 11);
  const sizeOf = (i, n) => 10 + (maxSize - 10) * Math.sqrt((n - i) / n);
  const tip = (d) => `${d.word}\n${d.side === "human" ? "human" : "AI"} posts use it ${Math.pow(2, Math.abs(d.log2_ratio)).toFixed(1)}× as often\n${d.rate_a.toFixed(0)} vs ${d.rate_b.toFixed(0)} per million words (human vs AI)\nin ${(100 * d.share_a).toFixed(0)}% of human posts, ${(100 * d.share_b).toFixed(0)}% of AI posts`;
  const panel = (words, color, label) => {
    // d3-cloud drops words it cannot place; shrink the whole panel until every word fits.
    let placed = [];
    for (let shrink = 1; shrink > 0.5 && placed.length < words.length; shrink *= 0.92) {
      cloud().size([w, height]).words(words.map((d, i) => ({...d, text: d.word, size: sizeOf(i, words.length) * shrink})))
        .padding(1).rotate(0).font("sans-serif").fontSize((d) => d.size).random(() => 0.5).on("end", (out) => { placed = out; }).start();
    }
    return html`<figure class="cloud-panel" style="width:${w}px">
      <figcaption><span class="swatch" style="background:${color}"></span>${label}</figcaption>
      <svg viewBox="0 0 ${w} ${height}" width="${w}" height="${height}" style="max-width:100%;height:auto;font-family:sans-serif">
        <g transform="translate(${w / 2},${height / 2})">
          ${placed.map((d) => svg`<text x="${d.x}" y="${d.y}" font-size="${d.size}" text-anchor="middle" fill="${color}"><title>${tip(d)}</title>${d.text}</text>`)}
        </g>
      </svg>
    </figure>`;
  };
  return html`<div class="cloud-pair">${panel(human, GROUP_COLORS.human, "Commoner in fully human posts")}${panel(ai, GROUP_COLORS.ai, "Commoner in fully AI posts")}</div>`;
}

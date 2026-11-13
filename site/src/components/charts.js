// Shared helpers: stat tiles, band colours and labels, and the Plot charts the pages reuse.
import * as Plot from "npm:@observablehq/plot";
import {html} from "npm:htl";

export const BAND_ORDER = ["fully_ai", "ai_assisted", "partially_ai", "mostly_human", "human", "fully_human"];
export const BAND_LABELS = {fully_ai: "Fully AI", ai_assisted: "AI-assisted", partially_ai: "Partially AI", mostly_human: "Mostly human", human: "Human-written", fully_human: "Fully human"};
export const BAND_COLORS = ["var(--band-fully-ai)", "var(--band-ai-assisted)", "var(--band-partially-ai)", "var(--band-mostly-human)", "var(--band-human)", "var(--band-fully-human)"];
export const OUTCOME_LABELS = {scanned: "Scanned", disabled: "Detection disabled by writer", gated: "Paid or subscriber-only", unsupported: "Podcast or video", too_short: "Too short to score", not_eligible: "Not eligible", paywalled: "Paywalled (out of scope)", pending: "Not yet requested", error: "Error"};

export const pct = (p, d = 0) => p == null ? "–" : `${(100 * p).toFixed(d)}%`;
export const ci = (s, d = 0) => s && s.n ? `${pct(s.p, d)} (${pct(s.lo, d)}–${pct(s.hi, d)}, n=${s.n.toLocaleString()})` : "–";

export function statRow(items) {
  return html`<div class="stat-row">${items.map(([label, value, sub]) => html`<div class="stat"><div class="label">${label}</div><div class="value">${value}</div><div class="sub">${sub ?? ""}</div></div>`)}</div>`;
}

// Stacked horizontal bars of band shares per group, with counts on hover.
export function bandBars(groups, {width, label = "group", minScanned = 1} = {}) {
  const rows = [];
  for (const g of groups.filter((g) => g.scanned >= minScanned)) {
    for (const b of BAND_ORDER) rows.push({group: String(g.group), band: b, count: g.bands[b], share: g.scanned ? g.bands[b] / g.scanned : 0, scanned: g.scanned});
  }
  const order = groups.filter((g) => g.scanned >= minScanned).map((g) => String(g.group));
  if (order.length === 0) return html`<p class="caption">No group has ${minScanned} or more scanned posts yet.</p>`;
  return Plot.plot({
    width, marginLeft: 160, marginRight: 70, height: Math.max(120, 26 * order.length + 60),
    x: {label: "Share of scanned posts", percent: true, domain: [0, 100]},
    y: {domain: order, label: null},
    color: {domain: BAND_ORDER, range: BAND_COLORS, legend: true, tickFormat: (d) => BAND_LABELS[d]},
    marks: [
      Plot.barX(rows, Plot.stackX({y: "group", x: "share", fill: "band", order: BAND_ORDER, title: (d) => `${BAND_LABELS[d.band]}: ${d.count} of ${d.scanned} (${(100 * d.share).toFixed(1)}%)`})),
      Plot.text(groups.filter((g) => g.scanned >= minScanned), {y: (g) => String(g.group), x: 1, text: (g) => `n=${g.scanned}`, dx: 6, textAnchor: "start", fill: "var(--muted)", fontSize: 11})
    ]
  });
}

export function fractionHistogram(bins, {width} = {}) {
  return Plot.plot({
    width, height: 240, marginLeft: 50,
    x: {label: "Fraction of text Pangram calls AI", domain: [0, 1]},
    y: {label: "Posts", grid: true},
    color: {domain: BAND_ORDER, range: BAND_COLORS, legend: true, tickFormat: (d) => BAND_LABELS[d]},
    marks: [Plot.rectY(bins, Plot.stackY({x1: "lo", x2: (d) => d.lo + 0.1, y: "count", fill: "band", order: BAND_ORDER, title: (d) => `${d.bin}, ${BAND_LABELS[d.band]}: ${d.count}`})), Plot.ruleY([0])]
  });
}

export function outcomeBars(summary, {width} = {}) {
  const rows = Object.entries(summary.outcomes).filter(([k, v]) => v > 0).map(([k, v]) => ({outcome: OUTCOME_LABELS[k] ?? k, count: v, share: v / summary.population}));
  return Plot.plot({
    width, marginLeft: 220, height: 30 * rows.length + 50,
    x: {label: "Share of posts published since the cutoff", percent: true},
    y: {label: null},
    marks: [Plot.barX(rows, {y: "outcome", x: "share", fill: "var(--series-1)", sort: {y: "-x"}, title: (d) => `${d.count.toLocaleString()} posts`}), Plot.ruleX([0])]
  });
}

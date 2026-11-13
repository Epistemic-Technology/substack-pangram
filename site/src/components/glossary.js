// Short definitions for the statistical terms used across the site. `term(key, label)` renders the label as a
// link to the Statistical glossary page with the short definition in a hover popup. The long explanations live
// on that page (src/glossary.md); docs/statistics-primer.md in the repository is the full primer.
import {html} from "npm:htl";

export const TERMS = {
  median: {name: "Median", short: "The middle value: half the posts are below it, half above. Unlike the mean it is not dragged around by a few huge posts."},
  quartiles: {name: "Quartiles", short: "The values a quarter and three-quarters of the way up the sorted list. Together with the median they say where the middle half of a group sits."},
  histogram: {name: "Histogram", short: "Posts counted into bins along the axis; bar height here is the share of the group in that bin, so groups of different size read on the same scale. Zeros get their own bar; the translucent last bar holds the tail beyond the 95th (rates) or 99th (counts) percentile."},
  bootstrap: {name: "Bootstrap", short: "Resample the posts with replacement a thousand times, recompute the statistic each time, and take the middle 95% of the results as the interval."},
  confidence_interval: {name: "95% confidence interval", short: "A range that would cover the true value in 95% of repeated samples. Wide means the data cannot pin the value down."},
  wilson: {name: "Wilson interval", short: "The confidence interval used for a share (a proportion); it behaves well near 0% and 100% where the textbook formula does not."},
  mann_whitney: {name: "Mann-Whitney U test", short: "Compares two groups by ranks rather than means: does a random post from one group tend to exceed a random post from the other? Gives the p-value for each pair."},
  kruskal_wallis: {name: "Kruskal-Wallis test", short: "The three-group version of Mann-Whitney, used only as a gate: if it finds no difference among the groups, the pairwise results should not be read."},
  cliffs_delta: {name: "Cliff's δ", short: "Effect size from −1 to 1: the share of (post from A, post from B) pairs where A is higher minus the share where B is higher. 0 means no difference; about 0.15 small, 0.33 medium, 0.47 large."},
  prob_superiority: {name: "P(a > b)", short: "The probability that a random post from the first group scores higher than a random post from the second. 50% is no difference; it is (δ + 1) / 2."},
  p_value: {name: "p-value", short: "The probability of a difference at least this large if the two groups were really the same. Small means hard to explain by chance; it says nothing about how big the difference is."},
  bh: {name: "Benjamini-Hochberg adjustment", short: "With many tests, some small p-values appear by chance. The adjusted p keeps the expected share of false discoveries among the results called discoveries at 5%."},
  discovery: {name: "Discovery", short: "Adjusted p below 0.05 and an effect-size interval that excludes zero: a difference that survives the correction for many tests."},
  borderline: {name: "Borderline", short: "Raw p below 0.05 but adjusted p above it: visible in this sample, and the kind of thing a hundred tests would throw up by chance now and then."},
  none: {name: "No difference detected", short: "Not evidence that the groups are the same; an absence of evidence at this sample size."},
  primary: {name: "Primary test", short: "One of four tests fixed before any data were compared. Reported at the 5% level with no adjustment, because the question was asked once, in advance."},
  exploratory: {name: "Exploratory", short: "A comparison outside the pre-registered family, reported uncorrected: a repeat of a question on a subset, or a group added after the fact. Read as a lead, not a finding."},
  chi_square: {name: "Chi-square test", short: "Tests whether the mix of categories (say, titles with and without a colon) differs between groups more than chance would produce."},
  cramers_v: {name: "Cramér's V", short: "Effect size for a category table, from 0 (identical mixes) to 1 (completely different). Around 0.1 is small, 0.3 medium."},
  fishers_exact: {name: "Fisher's exact test", short: "The chi-square test's replacement for a two-by-two table with small expected counts."},
  kappa: {name: "Cohen's κ", short: "Agreement between two judges beyond what matching by chance would give: 0 is chance, 1 is perfect; above 0.6 is usually called substantial."},
  stratified_delta: {name: "Stratified Cliff's δ", short: "Cliff's δ computed only over pairs of posts whose publications share a topic, then pooled. It removes the part of a difference that comes from the groups writing about different things."},
  weighting: {name: "Inverse-probability weighting", short: "A publication reached through a random post is more likely the more it posts. Weighting each by 1/(posts after Pangram arrived) describes publications rather than output."},
  log_ratio: {name: "Log ratio", short: "The logarithm of after ÷ before: 0 is no change, +0.69 is a doubling, −0.69 a halving. Symmetric, unlike a percentage change."},
  log_axis: {name: "Logarithmic axis", short: "Equal steps are equal multiples (1, 10, 100), which keeps a few huge values from squashing the rest. Zero cannot sit on it, so zeros get a bar of their own."},
  logistic_regression: {name: "Logistic regression", short: "A model that turns a weighted sum of features into a probability of belonging to one group. The weights say which features push a post towards 'AI-like'."},
  auc: {name: "AUC", short: "Area under the ROC curve: the probability that the model scores a random AI post above a random human post. 0.5 is coin-flipping; 1 is perfect separation."},
  cross_validation: {name: "Cross-validation", short: "Fit the model on four-fifths of the posts and score the remaining fifth, five times over, so every post is scored by a model that never saw it."},
  standardised: {name: "Standardised", short: "Each feature shifted and scaled to mean 0 and spread 1, so coefficients can be compared across features measured in different units."},
  rarefaction: {name: "Rarefaction curve", short: "Distinct words plotted against words drawn, with posts added in random order. It compares vocabulary size between groups of different size by reading both at the same number of words."},
  jaccard: {name: "Jaccard overlap", short: "Shared words divided by all words either post uses, for a pair of posts; averaged over every pair in a group it says how much the group's posts draw on the same words."},
  coverage: {name: "Coverage share", short: "The share of a post's words that are among its group's 2,000 commonest words. High means the post stays within the group's shared stock."},
  relative_frequency: {name: "log2 rate ratio", short: "How many times commoner a word is in one group than the other, on a log2 scale: +1 is twice as common in human posts, −3 is eight times as common in AI posts. Counts are smoothed by 0.5 so an absent word does not give infinity."},
  circularity: {name: "Circularity", short: "Pangram's label and our text features both come from the text. A feature that differs by label may be one the detector itself reacts to, so it describes the label, not authorship."}
};

export function term(key, label) {
  const t = TERMS[key];
  if (!t) return label ?? key;
  return html`<a class="term" href="./glossary#${key}">${label ?? t.name}<span class="term-pop" role="tooltip"><b>${t.name}.</b> ${t.short}</span></a>`;
}

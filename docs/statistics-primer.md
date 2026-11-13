# A primer on the statistics used in the comparisons

This is a plain-language guide to every statistical method the comparisons use, written for a reader
who is comfortable with percentages and medians but has not used these tests. Each section says what
the method does, why it was chosen over the obvious alternative, how to read the number it produces,
and where it appears in our results. Examples use our own data.

## 1. The shape of our data, and why it rules out the familiar tests

Almost every quantity we compare is a count with a long right tail: word counts, reactions, subscribers,
posts per week, em-dashes per thousand words. A typical post has 15 reactions; a few have 15,000. The
mean of such a variable is dragged around by the handful of giants, and the t-test, which compares
means and assumes roughly bell-shaped data, gives answers that depend on which giants happened to land
in the sample.

Three consequences shape everything below:

- We describe groups by their **median** and quartiles, not their mean.
- We test differences with **rank-based** methods, which ask "do posts in group A tend to score higher
  than posts in group B?" without caring how much higher.
- We draw distributions on a **log scale**, where a long tail becomes readable.

## 2. Describing a group: median, quartiles, and the empirical distribution

The median is the middle value: half the posts are above it, half below. The quartiles are the values
at one quarter and three quarters. Together they tell you where the bulk of a group sits and how spread
it is, and they do not move when one post gets a million reactions.

The empirical cumulative distribution function (ECDF) is the plot we use most. For each value on the
horizontal axis it shows the share of posts at or below that value. Two groups drawn on the same axes
can be compared at every point: if the AI curve sits to the left of the human curve throughout, AI
posts are shorter at every quantile, not just on average. ECDFs replace side-by-side histograms because
they need no binning choices and overlay cleanly.

## 3. Confidence intervals: Wilson for proportions, bootstrap for everything else

A confidence interval is the range of values for the true population figure that are compatible with
what we observed. A 95% interval is built so that, if we repeated the whole study many times, the
interval would contain the true value in 95% of repetitions. It is not a 95% probability that the true
value lies inside this one interval, though it is usually fine to think of it that way.

**Proportions** (the share of posts that are fully AI) use the Wilson interval, which the site already
reports. It behaves well for small counts and near 0% or 100%, where the textbook formula gives
intervals that run past the edges.

**Medians and other quantities** use the bootstrap. Resample the group with replacement, the same size
as the original, compute the median of the resample, and repeat a few thousand times. The spread of
those medians is the uncertainty in ours; the middle 95% of them is the interval. The bootstrap makes
no assumption about the shape of the data, which is the point.

Example: among scanned English posts, the median word count of fully-AI posts might be 820 with a
bootstrap interval of 780 to 860, and of fully-human posts 1,010 with an interval of 960 to 1,060. The
intervals do not overlap, which is a strong sign the medians differ, though non-overlap is a stricter
criterion than a test at the same level.

## 4. Comparing two groups: the Mann-Whitney U test

The Mann-Whitney U test (also called the Wilcoxon rank-sum test) is the rank-based replacement for the
two-sample t-test. Pool both groups, rank every post from smallest to largest, and ask whether the ranks
in one group are systematically higher than chance would give. The test statistic U counts, over every
pair of one post from A and one from B, how often the A post is larger.

What it tests, precisely: whether a randomly chosen post from A tends to exceed a randomly chosen post
from B. Under the null hypothesis that the two groups are drawn from the same distribution, that
probability is one half.

What the p-value means: the probability of seeing a U at least this extreme if the null were true. A
small p-value says the observed separation would be surprising under no difference. It does not say
the difference is large, and with thousands of posts a p-value can be tiny for a difference nobody
would notice. That is why every test is paired with an effect size.

## 5. Comparing three groups at once: the Kruskal-Wallis test

With three populations (human, AI, mixed) the first question is whether they differ at all. The
Kruskal-Wallis test is the rank-based version of one-way ANOVA: it ranks everything together and asks
whether the average rank differs across groups more than chance allows. A significant result means at
least one group differs from at least one other; it does not say which.

We use it as a gate. If Kruskal-Wallis is not significant for a variable, we do not go on to pairwise
tests for it. If it is, we run the three pairwise Mann-Whitney comparisons and report all three.

## 6. Effect size: Cliff's delta

Cliff's delta is the effect size that belongs with rank tests. Take every pair of one post from A and
one from B. Delta is the share of pairs where A is larger minus the share where B is larger. It runs
from -1 (every A post is below every B post) through 0 (no tendency either way) to +1.

It is the same quantity the Mann-Whitney test is testing, so the test and the effect size always agree
on direction, and delta gives the magnitude the p-value lacks. A rough reading scale:

| |delta| | Reading |
|---|---|
| below 0.15 | negligible: the groups overlap almost completely |
| 0.15 to 0.33 | small |
| 0.33 to 0.47 | medium |
| above 0.47 | large |

Delta also has a direct interpretation: (delta + 1) / 2 is the probability that a random A post exceeds
a random B post. A delta of 0.3 means that probability is 0.65.

Example: if first-person pronouns per thousand words have a delta of +0.45 for human versus AI posts,
a random human post uses more first-person language than a random AI post about 72% of the time, a
medium-to-large effect.

Every comparison reports delta with a bootstrap interval. A delta whose interval includes 0 is not a
finding, whatever the p-value says.

## 7. Categorical variables: chi-square and Cramér's V

Some comparisons are between categories rather than numbers: the judged features (opening type,
structure), post type, paywall status. For these, the question is whether the distribution of
categories differs by population. The chi-square test of independence compares the observed counts in
each cell of the population-by-category table with the counts expected if population and category were
unrelated.

Its effect size is Cramér's V, which runs from 0 (no association) to 1 (category is fully determined by
population). Values around 0.1 are small, 0.3 medium, 0.5 large. When a table has cells with expected
counts below 5, we use Fisher's exact test instead, which makes no approximation.

## 8. Posting rates and log ratios

Posting frequency before and after the cutoff is compared within each publication as a ratio: posts
per week after divided by posts per week before. Ratios are awkward to average because a doubling
(2.0) and a halving (0.5) are the same size of change in opposite directions, but their mean is 1.25,
which looks like an increase. Taking the logarithm fixes this: log(2) and log(0.5) are equal and
opposite, and their mean is 0. We therefore report the median log ratio, and translate it back for
reading: a median log ratio of 0.1 means the typical publication posted about 10% more often.

Publications with zero posts in one window have an undefined ratio. They are reported separately as
"started" or "stopped" rather than forced into the ratio.

## 9. Weighting at the publication level

Publications entered the sample through a random post. A publication that posted 50 times after the
cutoff was fifty times as likely to be reached as one that posted once. Any statistic over publications
is therefore biased toward prolific ones unless corrected.

The correction is inverse-probability weighting: each publication counts with weight 1 divided by its
number of after-cutoff posts. A weighted median is the value where the weights above and below are
equal. The frequency block on the site already reports weighted figures alongside unweighted ones; the
publication-level comparisons do the same. Post-level comparisons need no weights, because the posts
themselves were sampled uniformly.

Weighting reduces the effective sample size, so weighted intervals are wider. The bootstrap handles
this naturally: resample publications, recompute the weighted statistic, repeat.

## 9b. Holding topic fixed: stratified effect sizes

The populations differ in topic as well as authorship. If AI-labelled posts cluster in Business and human ones in
Literature, part of any difference in, say, exclamation marks is a difference between business writing and
literary writing. Stratification is the simplest way to separate the two. Each post carries its publication's
category (33 Substack leaderboard categories, assigned by the classifier). Within each category, compute Cliff's
delta between human and AI posts; then combine the categories, weighting each by its number of human-AI pairs.
The result is a Cliff's delta computed only over pairs of posts on the same topic: the within-topic delta.

Reading it against the overall delta:

- Within-topic close to overall: the effect is not explained by topic mix.
- Within-topic much smaller than overall: a good part of the overall difference was topic.
- Within-topic larger than overall: topic mix was masking the effect (Simpson's paradox in mild form).

Categories with fewer than five posts in either group contribute almost no pairs and are dropped from the pooled
figure; the per-category plots show only categories with at least twenty posts in each group. The bootstrap
interval resamples within each category. These comparisons are exploratory and sit outside the correction
family: they re-ask questions already tested above, with topic held fixed, and the category itself is a
classifier's judgement (64% exact agreement with Substack's own placement on a blind check), so a stratum is
"posts the classifier put in Business", not "business posts".

The AI share by category uses the same categories and a Wilson interval per category; one chi-square test of
population by category asks whether the mix of labels differs across categories at all.

## 9c. A group without a label, and a resemblance score

Posts whose writers turned detection off have no Pangram label, so they cannot join the human, mixed or AI
populations. They are interesting precisely because the label is missing: do they look like the posts that
were labelled AI, or like the human ones? Two things are done with them, both exploratory.

First, they are carried as a fourth group on every post-level variable: the same summaries and histogram row,
and Cliff's delta against each labelled group with an uncorrected Mann-Whitney p. These comparisons are not
in the pre-registered family, because the group was added after the first results were seen.

Second, all the text features are combined into one score. A logistic regression is fitted to separate fully
human from fully AI posts: each feature is log-transformed (rates) or taken as is (ratios), standardised to
mean 0 and spread 1, and the model learns a weight per feature; the weighted sum, squashed to 0 to 1, is the
probability the model assigns to "AI". A small L2 penalty keeps the weights stable. The labelled posts are
scored out-of-fold (five folds, so no post is scored by a model that saw it), and the AUC on those scores says
how separable the two groups are on surface features at all. Mixed and detection-off posts are then scored by
the model fitted on every labelled post, and the histogram of their scores is read against the two labelled
rows. A detection-off row shaped like the AI row says those posts resemble AI posts on the surface. It is a
resemblance score, not a detector: it inherits the circularity of the feature comparisons (section 13), and
the group is self-selected.

## 9d. Facets on shared bins

The Comparisons page can redraw every post-level variable for one publication category. The bins are fixed once, from all
posts, so a facet sits on the same axes as the whole and the eye can compare them. Within a facet the medians
and pairwise tests are recomputed on that category's posts, with fewer bootstrap resamples (100) and the
status "exploratory": each is a repeat of an already-asked question on a subset, and across 28 categories and
30 variables there are far too many to correct. Facets are for looking, not for testing.

## 9e. Vocabulary at two scales

MATTR (section 2 of the Methods page) measures variety within 100-word stretches. Three further measures ask
about vocabulary at larger scales, all exploratory and all on cleaned tokens (lower-cased runs of letters).

Within a post: MATTR over a 300-word window, and the coverage share, the share of a post's words among its own
group's 2,000 commonest. Across a group: a rarefaction curve (posts drawn in random order, distinct words
against words drawn, averaged over 20 orders, read at the smallest group's total so that groups of different
size compare at equal size); the mean pairwise Jaccard overlap of post vocabularies on each post's first 300
words; and, for fully human against fully AI, the words with the largest smoothed log2 ratio of rates per
million, subject to a floor of 1% of the two groups' posts so that rare words do not dominate. The last is
drawn as a word cloud, which is a ranking made visual, not a test; the table beneath it carries the numbers.
Topic drives much of the pooled word list, so it is also computed within each large category.

## 10. Many tests at once: the multiple-comparisons problem and Benjamini-Hochberg

If you run twenty tests on data where nothing is going on, you expect one of them to come out
"significant" at the 5% level by chance alone. We are running on the order of a hundred comparisons
(each of roughly thirty variables, across three pairs of populations), so without a correction we
would expect several false findings.

There are two ways to correct. Family-wise methods (Bonferroni: divide the threshold by the number of
tests) control the chance of even one false positive, at the cost of missing many real effects when
tests are numerous. The false discovery rate (FDR) approach controls instead the expected share of
reported findings that are false. For exploratory work, where we would rather report ten findings of
which one is spurious than report three and miss seven, FDR is the right tool.

Benjamini-Hochberg is the standard FDR procedure. Sort all the p-values from smallest to largest. Walk
up the list, and for the i-th smallest of m p-values, compare it with (i / m) times the FDR level we
want, 0.05 here. Find the largest i where the p-value is below its threshold; that test and every one
below it are declared discoveries. Each test can also be given an adjusted p-value, the smallest FDR
level at which it would have been a discovery, which is what the tables show.

Example: with 90 tests, the smallest p-value is compared with 0.05 x 1 / 90 = 0.00056, the tenth
smallest with 0.0056, the forty-fifth with 0.025. A raw p-value of 0.01 would pass the uncorrected
threshold but would be a discovery only if it is among the first eighteen or so in the list.

## 11. Pre-registration, primary tests, and the "borderline" label

Correcting for multiple comparisons is one defence against finding patterns in noise. The other is
deciding in advance which questions matter most. Before running any comparison we fixed four primary
tests, which are reported at the ordinary 5% threshold without correction because they are the few
hypotheses we committed to:

1. Word count, by post population.
2. Reactions per post, by post population.
3. Posting rate after the cutoff, by publication bucket.
4. Subscriber count, by publication bucket.

Everything else is secondary and goes through Benjamini-Hochberg. A secondary result is reported in one
of three ways:

- **Discovery**: adjusted p-value below 0.05 and an effect-size interval that excludes zero.
- **Borderline**: raw p-value below 0.05 but adjusted p-value above it. The pattern is there in the
  sample and might be real, but it is the kind of result that a hundred tests will throw up by chance.
- **No difference detected**: raw p-value at or above 0.05. This is not evidence of no difference,
  only an absence of evidence at this sample size.

The feature lists and the judge rubric were fixed before scoring began (docs/judge-rubric.md). Anything
added later is labelled exploratory and kept out of the correction family, so it does not change the
thresholds for the pre-specified tests.

## 12. Dependence between posts from the same publication

Statistical tests assume observations are independent. Posts from the same publication are not: an
author who loves em-dashes loves them in every post. Our post-level sample has about 1.3 posts per
publication on average, so the effect on post-level tests is small, and we note it rather than model
it. Publication-level comparisons use one row per publication and have no such problem. The extra
detection scans, three per publication, are used only to build publication buckets, never as
independent observations in a post-level test.

## 13. What a result does and does not mean

A discovery says that, among Substack posts published after July 2026 and scanned by Pangram, posts
carrying one label differ from posts carrying another on this measure, by roughly this much. It does
not say that AI causes the difference: the label is Pangram's judgement, the populations differ in
topic and audience as well as authorship, and for text features the detector may itself be reacting
to the feature we measure. The comparisons page states this once, at the top, and the methods page
records every choice above so the analysis can be rerun or disputed line by line.

## Quick reference

| Question | Method | Reported as |
|---|---|---|
| Where does a group sit? | Median, quartiles, ECDF | Value with bootstrap 95% interval |
| Share of posts with a property | Proportion | Wilson 95% interval |
| Do three groups differ at all? | Kruskal-Wallis | p-value (gate only) |
| Do two groups differ? | Mann-Whitney U | p-value, raw and BH-adjusted |
| By how much? | Cliff's delta | Delta with bootstrap interval; probability reading |
| Categories by group | Chi-square, Fisher's exact | p-value, Cramér's V |
| Before versus after within a publication | Log ratio of rates | Median log ratio, share up and down |
| Publication-level statistics | Inverse-probability weights | Weighted and unweighted side by side |
| Effect with topic held fixed | Stratified Cliff's delta (within-category pairs) | Within-topic delta beside the overall one, per-category forest plot |
| Does an unlabelled group look human or AI? | Logistic resemblance score on text features, out-of-fold | Score histogram per group, AUC, coefficients; exploratory |
| One topic at a time | Facets on shared bins | Per-category histograms and medians; exploratory |
| Many tests | Benjamini-Hochberg FDR at 0.05 | Discovery, borderline, or no difference |

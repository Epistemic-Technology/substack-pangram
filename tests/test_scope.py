from substack_pangram.scope import band, frequency, in_population, outcome, wilson, window_stats

CUTOFF = "2026-07-21T15:30:00.000Z"


def det(**kw):
    d = {"type": None, "header": None, "details": None, "fraction_ai": None, "http_status": 200}
    d.update(kw)
    return d


def test_population_is_cutoff_instant():
    assert in_population({"post_date": "2026-07-21T15:30:00.000Z"}, CUTOFF)
    assert in_population({"post_date": "2026-07-21T16:00:00.000Z"}, CUTOFF)
    assert not in_population({"post_date": "2026-07-21T12:03:12.509Z"}, CUTOFF)
    assert not in_population({"post_date": None}, CUTOFF)


def test_population_is_public_posts_only():
    assert in_population({"post_date": "2026-08-01T00:00:00.000Z", "audience": "everyone"}, CUTOFF)
    for a in ("only_paid", "only_subscribers", "founding", "only_free"):
        assert not in_population({"post_date": "2026-08-01T00:00:00.000Z", "audience": a}, CUTOFF)


def test_outcomes_from_live_response_shapes():
    assert outcome({}, None) == "pending"
    assert outcome({}, det(type="success", header="Partially AI-assisted text", fraction_ai=0.62)) == "scanned"
    assert outcome({}, det(type="disabled", header="AI detection unavailable")) == "disabled"
    assert outcome({}, det(type="error", header="Subscription required", details="AI detection is free, but to scan this paid post, you need access as a paid subscriber.")) == "gated"
    assert outcome({}, det(type="error", header="Video isn't supported yet", details="We do not currently support scanning videos for AI-generated content.")) == "unsupported"
    assert outcome({}, det(type="error", header="Not eligible for AI detection", details="We don't currently support scanning text published before Jul 21, 2026, 11:30 AM EDT.")) == "not_eligible"
    assert outcome({}, det(type="error", header="Not enough text", details="Pangram requires more text for accurate AI detection.")) == "too_short"
    assert outcome({}, det(type=None, http_status=403)) == "gated"
    assert outcome({}, det(type=None, http_status=500)) == "error"


def test_bands_follow_substack_labels_then_fractions():
    assert band(det(type="success", header="Fully AI-assisted text", fraction_ai=1)) == "fully_ai"
    assert band(det(type="success", header="AI-assisted text", fraction_ai=0.95)) == "ai_assisted"
    assert band(det(type="success", header="Fully Human-Written", fraction_ai=0)) == "fully_human"
    assert band(det(type="success", header="Mostly Human-Written", fraction_ai=0.2)) == "mostly_human"
    assert band(det(type="success", header="Some new label", fraction_ai=0.7, fraction_human=0.3)) == "partially_ai"
    assert band(det(type="success", header="Some new label", fraction_ai=0.0, fraction_ai_assisted=0.3, fraction_human=0.7)) == "mostly_human"
    assert band(det(type="disabled")) is None


def test_wilson_interval():
    lo, hi = wilson(15, 58)
    assert 0.16 < lo < 0.26 < hi < 0.39
    assert wilson(0, 0) == (0.0, 0.0)


def test_frequency_windows_are_matched_and_capped_at_now():
    dates = ["2026-05-01T00:00:00Z", "2026-07-01T00:00:00Z", "2026-07-21T15:29:00Z", "2026-07-21T15:31:00Z", "2026-09-01T00:00:00Z", "2026-03-01T00:00:00Z"]
    f = frequency(dates, CUTOFF, 105, "2026-12-01T00:00:00Z")
    assert (f["before"], f["after"]) == (3, 2)          # 2026-03-01 is before the window start (2026-04-07)
    assert f["weeks_before"] == 15.0 and f["weeks_after"] == 15.0
    g = frequency(dates, CUTOFF, 105, "2026-08-21T00:00:00Z")
    assert g["weeks_after"] < g["weeks_before"] and g["after"] == 1
    assert frequency([], CUTOFF, 105, "2026-12-01T00:00:00Z")["log_ratio"] == 0.0


def test_window_stats_medians_per_side():
    posts = [{"date": "2026-06-01T00:00:00.000Z", "wordcount": 500, "reactions": 10, "comments": 1},
             {"date": "2026-07-01T00:00:00.000Z", "wordcount": 700, "reactions": 30, "comments": 3},
             {"date": "2026-08-01T00:00:00.000Z", "wordcount": 1200, "reactions": 5, "comments": None},
             {"date": "2026-01-01T00:00:00.000Z", "wordcount": 9999, "reactions": 999, "comments": 99}]
    s = window_stats(posts, CUTOFF, 105, "2026-12-01T00:00:00.000Z")
    assert (s["before"], s["after"]) == (2, 1)
    assert s["median_wordcount_before"] == 700 and s["median_wordcount_after"] == 1200
    assert s["median_reactions_before"] == 30 and s["median_comments_after"] is None


def test_subs_tier():
    from substack_pangram.scope import subs_tier
    assert subs_tier(1, "Launched a year ago") == "<10"
    assert subs_tier(42, None) == "10-99"
    assert subs_tier(998, "Hundreds of subscribers") == "100-999"
    assert subs_tier(None, "Thousands of subscribers") == "1k-9.9k"
    assert subs_tier(None, "Tens of thousands of subscribers") == "10k-99k"
    assert subs_tier(None, "Millions of subscribers") == "100k+"
    assert subs_tier(None, "Launched a year ago") is None
    assert subs_tier(None, None) is None


def test_subs_tier_from_count():
    from substack_pangram.scope import subs_tier, subs_tier_from_count
    assert subs_tier_from_count(None) is None
    assert subs_tier_from_count(0) is None
    assert subs_tier_from_count(4) == "<10"
    assert subs_tier_from_count(4300) == "1k-9.9k"
    assert subs_tier_from_count(1000000) == "100k+"
    # the profile count wins over the rounded free count and the label
    assert subs_tier(5, "Launched a year ago", 14000) == "10k-99k"
    assert subs_tier(5, "Launched a year ago", None) == "<10"

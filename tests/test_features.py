from substack_pangram.features import compute, mattr, sentences_of
from substack_pangram.text import html_to_text


def test_html_to_text_keeps_paragraphs():
    t = html_to_text("<p>One. <b>Two</b></p><script>x()</script><p>Three&amp;four</p>")
    assert t == "One. Two\n\nThree&four"


def test_sentence_split_respects_abbreviations():
    assert len(sentences_of("Dr. Smith went home. It was late! Was it? Yes.")) == 4


def test_mattr_is_none_for_short_text_and_one_for_all_distinct():
    assert mattr(["a"] * 50) is None
    assert mattr([str(i) for i in range(150)]) == 1.0


def test_compute_rates():
    html = "<p>" + "We delve into it — truly. " * 100 + "</p><ul><li>a</li><li>b</li></ul><h2>H</h2>"
    f = compute(html, "A Title: 3 things?", "en")
    assert f["words"] == 603   # six tokens per repeat (the dash counts as one), plus a, b, H
    assert abs(f["em_dash_per_k"] - 100 / 0.603) < 0.01
    assert f["tells_json"] == '{"delve": 100}'
    assert f["bullets_per_k"] > 0 and f["headings_per_k"] > 0
    assert f["title_colon"] == 1 and f["title_number"] == 1 and f["title_question"] == 1

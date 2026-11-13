"""The Jev questions are derived from docs/judge-rubric.md; the parse must stay in step with QUESTIONS."""
from substack_pangram.judge import QUESTIONS, jev_questions, parse_rubric


def test_rubric_options_match_questions():
    r = parse_rubric()
    assert set(r["questions"]) == set(QUESTIONS)
    for q, opts in QUESTIONS.items():
        assert list(r["questions"][q]["options"]) == opts, q
        assert r["questions"][q]["instructions"] or q == "structure", q  # structure is defined by its options alone
    assert len(r["rules"]) == 3


def test_jev_questions_shape():
    qs = jev_questions()
    for q, opts in QUESTIONS.items():
        assert qs[q]["type"] == "choice"
        assert list(qs[q]["criteria"]) == opts
        assert all(qs[q]["criteria"].values())
    assert "sweeping claim" in qs["opening"]["criteria"]["grand_generalisation"]

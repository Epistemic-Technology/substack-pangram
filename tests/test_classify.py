from substack_pangram.classify import output_schema, prompt_hash, render_dossier, system_blocks


NAMES = ["Crypto", "Finance", "Technology"]


def test_dossier_is_compact_and_ordered():
    pub = {"name": "The Pomp Letter", "hero_text": "  Daily   macro\nnotes ", "bio": "Founder", "language": "en"}
    posts = [{"title": "A", "subtitle": "a1", "description": "a1", "type": "newsletter", "post_date": "2026-11-01T00:00:00Z"},
             {"title": "B", "subtitle": None, "description": "b desc", "type": "podcast", "post_date": "2026-10-01T00:00:00Z"},
             {"title": "C", "subtitle": "c", "description": "c", "type": "newsletter", "post_date": "2026-09-01T00:00:00Z"}]
    text = render_dossier(pub, posts, max_posts=2)
    assert "Tagline: Daily macro notes" in text
    assert "Recent posts (2 of the newest" in text
    assert "- A / a1\n" in text              # description equal to the subtitle is not repeated
    assert "- B / b desc [podcast]" in text
    assert "- C" not in text                   # max_posts respected


def test_schema_and_prompt_hash_are_stable():
    schema = output_schema(NAMES)
    assert schema["properties"]["category"]["enum"] == NAMES
    assert schema["additionalProperties"] is False
    assert "minimum" not in schema["properties"]["confidence"]   # the API rejects numeric bounds
    assert prompt_hash(NAMES) == prompt_hash(list(NAMES))
    assert prompt_hash(NAMES) != prompt_hash(NAMES[:2])
    assert system_blocks(NAMES)[0]["cache_control"] == {"type": "ephemeral"}

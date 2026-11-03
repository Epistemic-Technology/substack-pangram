import sqlite3

from substack_pangram import db, substack


def _conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.executescript(db.SCHEMA)
    return c


def test_post_flags_keep_absent_distinct_from_false():
    present = substack.post_fields({"id": 1, "is_ai_generated_text": False, "is_ai_detection_disabled": False}, "t", None)
    absent = substack.post_fields({"id": 2}, "t", None)
    assert present["is_ai_generated_text"] == 0 and present["is_ai_detection_disabled"] == 0
    assert absent["is_ai_generated_text"] is None and absent["is_ai_detection_disabled"] is None


def test_upsert_keeps_existing_values_when_new_are_null():
    c = _conn()
    c.execute("INSERT INTO waves(created_at, id_min, id_max, seed, n) VALUES ('t', 1, 10, 1, 1)")
    c.execute("INSERT INTO frame(post_id, wave_id, draw_order, status) VALUES (5, 1, 0, 'published')")
    db.upsert_publication(c, substack.pub_fields({"id": 9, "subdomain": "x", "name": "X", "freeSubscriberCountOrderOfMagnitude": "3"}, None, None))
    db.upsert_post(c, substack.post_fields({"id": 5, "publication_id": 9, "title": "A", "wordcount": 100, "is_ai_generated_text": True}, "t", "r1"))
    db.upsert_post(c, substack.post_fields({"id": 5, "publication_id": 9, "title": "B"}, "t2", None))
    row = c.execute("SELECT title, wordcount, is_ai_generated_text, raw_ref FROM posts WHERE substack_post_id=5").fetchone()
    assert (row["title"], row["wordcount"], row["is_ai_generated_text"], row["raw_ref"]) == ("B", 100, 1, "r1")
    pub = c.execute("SELECT host, free_subscriber_magnitude FROM publications WHERE substack_id=9").fetchone()
    assert (pub["host"], pub["free_subscriber_magnitude"]) == ("x.substack.com", 3)


def test_host_prefers_base_url_then_custom_domain():
    assert substack.host_for({"base_url": "https://www.example.com", "subdomain": "ex"}) == "www.example.com"
    assert substack.host_for({"custom_domain": "news.example.org", "subdomain": "ex"}) == "news.example.org"
    assert substack.host_for({"subdomain": "ex"}) == "ex.substack.com"


def test_detection_fields_capture_disclosure_text():
    d = {"type": "success", "header": "AI-assisted text", "fraction_ai": 0.95, "fraction_ai_assisted": 0, "fraction_human": 0.05,
         "can_disable": False, "disclosure": {"pub": {"id": 1}, "text": "I draft with Claude and edit by hand."}}
    f = substack.detection_fields(7, 200, d, 1, "ref")
    assert f["fraction_ai"] == 0.95 and f["disclosure_text"].startswith("I draft") and f["can_disable"] == 0
    assert substack.detection_fields(7, 500, None, 1, None)["type"] is None


def test_cookie_check_needs_flag_key():
    class R:
        def __init__(self, ok, body): self.ok, self._b = ok, body
        def json(self): return self._b
    class C:
        def __init__(self, body): self.body = body
        def get(self, url, headers=None): return R(True, self.body)
    assert substack.cookie_is_live(C({"post": {"id": 1, "is_ai_generated_text": True}}), "c", 1)
    assert not substack.cookie_is_live(C({"post": {"id": 1}}), "c", 1)
    assert not substack.cookie_is_live(C({"post": {"id": 1, "is_ai_generated_text": True}}), None, 1)

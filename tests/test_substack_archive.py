from substack_pangram import substack


class FakeClient:
    def __init__(self):
        self.calls = []

    def get(self, url, headers=None):
        self.calls.append((url, headers))
        return None


def test_archive_page_uses_cursor_paging():
    c = FakeClient()
    substack.archive_page(c, "x.substack.com", None, 50, None)
    substack.archive_page(c, "x.substack.com", "abc=", 50, "sid=1")
    assert c.calls[0][0] == "https://x.substack.com/api/v1/archive?sort=new&search=&limit=50&paging=cursor"
    assert c.calls[0][1] is None
    assert c.calls[1][0].endswith("&paging=cursor&cursor=abc=")
    assert c.calls[1][1] == {"Cookie": "sid=1"}


def test_archive_posts_accepts_both_shapes():
    assert substack.archive_posts([{"id": 1}, "junk", {"id": 2}]) == ([{"id": 1}, {"id": 2}], None)
    assert substack.archive_posts({"posts": [{"id": 1}], "nextCursor": "eyJ9"}) == ([{"id": 1}], "eyJ9")
    assert substack.archive_posts({"posts": [], "nextCursor": None}) == ([], None)
    assert substack.archive_posts({"errors": []}) is None
    assert substack.archive_posts("nope") is None

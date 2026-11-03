"""Wave drawing is deterministic for a seed and never repeats an id across waves."""
import sqlite3

from substack_pangram import db, sample


class FakeCtx:
    def __init__(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(db.SCHEMA)
        self.settings = {"frame": {"id_min": 100, "frontier_queries": [], "frontier_pages": 1}}
        self.run_id = None
        self.counts = {}

    def bump(self, k, n=1):
        self.counts[k] = self.counts.get(k, 0) + n

    def commit(self):
        self.conn.commit()


def test_draw_is_seeded_and_disjoint():
    a = FakeCtx()
    sample.draw(a, 50, id_max=1000, seed=7)
    first = [r[0] for r in a.conn.execute("SELECT post_id FROM frame ORDER BY draw_order")]
    b = FakeCtx()
    sample.draw(b, 50, id_max=1000, seed=7)
    assert first == [r[0] for r in b.conn.execute("SELECT post_id FROM frame ORDER BY draw_order")]
    assert len(set(first)) == 50 and all(100 <= i <= 1000 for i in first)
    sample.draw(a, 50, id_max=1000, seed=7)
    assert tuple(a.conn.execute("SELECT COUNT(DISTINCT post_id), COUNT(*) FROM frame").fetchone()) == (100, 100)
    assert a.conn.execute("SELECT COUNT(*) FROM waves").fetchone()[0] == 2

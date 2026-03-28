"""Tests for orphan-index."""
import os
import tempfile
import unittest

from orphan_index.core import OrphanIndex, OrphanRepo


class TestOrphanRepo(unittest.TestCase):
    def test_create(self):
        o = OrphanRepo(
            full_name="user/abandoned-gem",
            stars=500,
            description="Great idea, no maintainer",
            days_dormant=730,
            death_cause="maintainer-burnout",
            rescue_potential="high",
        )
        self.assertEqual(o.stars, 500)
        self.assertEqual(o.death_cause, "maintainer-burnout")


class TestOrphanIndex(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = os.path.join(self.tmp, "test.db")
        self.idx = OrphanIndex(self.db)

    def test_store_and_search(self):
        o = OrphanRepo(
            full_name="alice/mesh-toolkit",
            stars=200,
            description="Mesh networking library for embedded",
            language="Rust",
            days_dormant=500,
            death_cause="lost-interest",
            rescue_potential="medium",
            url="https://github.com/alice/mesh-toolkit",
        )
        self.idx._store(o)
        results = self.idx.search("mesh")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["full_name"], "alice/mesh-toolkit")

    def test_list_filter(self):
        for i, cause in enumerate(["burnout", "superseded", "burnout"]):
            o = OrphanRepo(
                full_name=f"user/repo-{i}",
                stars=100 + i,
                death_cause=cause,
                rescue_potential="medium",
            )
            self.idx._store(o)
        burnouts = self.idx.list_all(cause="burnout")
        self.assertEqual(len(burnouts), 2)

    def test_stats(self):
        self.idx._store(OrphanRepo(
            full_name="a/b", stars=50, death_cause="abandoned",
            rescue_potential="low", language="Python"))
        s = self.idx.stats()
        self.assertEqual(s["total_indexed"], 1)
        self.assertIn("abandoned", s["by_death_cause"])

    def test_heuristic_offline(self):
        results = self.idx._scan_heuristic("test", 50)
        self.assertEqual(results, [])


class TestCLI(unittest.TestCase):
    def test_stats(self):
        from orphan_index.cli import main
        main(["stats"])

    def test_help(self):
        from orphan_index.cli import main
        main([])


if __name__ == "__main__":
    unittest.main()

"""Smoke test for orphan-index."""
import unittest
from orphan_index.core import OrphanIndex, OrphanRepo


class TestSmoke(unittest.TestCase):
    def test_import(self):
        idx = OrphanIndex(":memory:")
        self.assertIsNotNone(idx)

    def test_repo_create(self):
        o = OrphanRepo(full_name="test/repo", stars=100)
        self.assertEqual(o.full_name, "test/repo")


if __name__ == "__main__":
    unittest.main()

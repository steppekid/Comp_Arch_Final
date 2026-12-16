"""Cache simulator: mapping, LRU, spatial locality, configuration checks."""

import unittest

from analysis.cache import Cache, CacheConfigError, amat, simulate


class TestGeometry(unittest.TestCase):
    def test_sets(self):
        self.assertEqual(Cache(64, 4, 1).num_sets, 16)
        self.assertEqual(Cache(64, 4, 2).num_sets, 8)
        self.assertEqual(Cache(64, 16, 4).num_sets, 1)    # fully associative

    def test_bad_configs(self):
        with self.assertRaises(CacheConfigError):
            Cache(48, 4, 1)
        with self.assertRaises(CacheConfigError):
            Cache(16, 16, 2)          # one set would need 32 bytes


class TestBehaviour(unittest.TestCase):
    def test_spatial_locality_in_a_block(self):
        c = Cache(64, 8, 1)
        self.assertFalse(c.access(0x200))   # cold miss brings in 0x200..0x207
        self.assertTrue(c.access(0x203))
        self.assertTrue(c.access(0x207))
        self.assertFalse(c.access(0x208))   # next block

    def test_direct_mapped_conflict(self):
        c = Cache(16, 4, 1)                 # 4 sets; 0x200 and 0x210 share set 0
        c.access(0x200)
        c.access(0x210)
        self.assertFalse(c.access(0x200))   # evicted by 0x210

    def test_two_way_removes_that_conflict(self):
        c = Cache(16, 4, 2)                 # 2 sets of 2 ways
        c.access(0x200)
        c.access(0x210)
        self.assertTrue(c.access(0x200))

    def test_lru_evicts_least_recent(self):
        c = Cache(8, 4, 2)                  # one set, two ways
        c.access(0x000)                     # A
        c.access(0x100)                     # B
        c.access(0x000)                     # A is now most recent
        c.access(0x200)                     # C evicts B (least recent)
        self.assertTrue(c.access(0x000))
        self.assertFalse(c.access(0x100))

    def test_opcode_spanning_two_blocks(self):
        c = Cache(64, 2, 1)
        self.assertFalse(c.access(0x201, size=2))   # bytes 0x201 and 0x202
        self.assertTrue(c.access(0x200))            # block 0x200-0x201 loaded
        self.assertTrue(c.access(0x202))            # block 0x202-0x203 loaded
        self.assertEqual(c.stats.accesses, 3)

    def test_stats_and_kinds(self):
        trace = [("I", 0x200, 2), ("I", 0x202, 2), ("R", 0x300, 1), ("R", 0x300, 1)]
        s = simulate(trace, 64, 4, 1)
        self.assertEqual((s.accesses, s.misses), (4, 2))
        self.assertAlmostEqual(s.miss_rate, 0.5)
        self.assertAlmostEqual(s.kind_miss_rate("I"), 0.5)
        self.assertAlmostEqual(s.kind_miss_rate("R"), 0.5)

    def test_amat(self):
        self.assertAlmostEqual(amat(0.1, 1, 20), 3.0)


if __name__ == "__main__":
    unittest.main()

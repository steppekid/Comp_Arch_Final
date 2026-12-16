"""Week 3: locality metrics, the cache sweep and AMAT selection."""

import unittest

from analysis.locality import analyse
from analysis.sweep import best_config, sweep


class TestLocality(unittest.TestCase):
    def test_sequential_and_reuse(self):
        # a 4-instruction loop run 3 times: perfectly sequential within the
        # loop, and every address reused 4 accesses later.
        loop = [("I", 0x200 + 2 * i, 2) for i in range(4)]
        loc = analyse(loop * 3)
        self.assertEqual(loc.instr_footprint_bytes, 8)
        self.assertEqual(loc.data_footprint_bytes, 0)
        self.assertEqual(loc.median_reuse_interval, 4)
        self.assertAlmostEqual(loc.sequential_fetch_share, 9 / 12)

    def test_data_footprint(self):
        loc = analyse([("R", 0x300, 1), ("W", 0x301, 1), ("R", 0x300, 1)])
        self.assertEqual(loc.data_footprint_bytes, 2)


class TestSweep(unittest.TestCase):
    def test_sweep_skips_impossible_and_computes_amat(self):
        trace = [("I", 0x200 + 2 * (i % 8), 2) for i in range(100)]
        rows = sweep(trace, sizes=[16, 32], blocks=[4, 16], associativities=[1, 2],
                     hit_time=1, miss_penalty=20)
        configs = {(r["size"], r["block"], r["ways"]) for r in rows}
        self.assertNotIn((16, 16, 2), configs)          # needs 32 bytes
        self.assertIn((32, 16, 2), configs)
        for r in rows:
            self.assertAlmostEqual(r["amat"], 1 + r["miss_rate"] * 20)

    def test_best_config_prefers_smallest(self):
        rows = [{"size": 64, "block": 8, "ways": 1, "amat": 1.2, "miss_rate": 0.01},
                {"size": 32, "block": 8, "ways": 2, "amat": 1.4, "miss_rate": 0.02},
                {"size": 16, "block": 8, "ways": 1, "amat": 3.0, "miss_rate": 0.1}]
        self.assertEqual(best_config(rows)["size"], 32)


if __name__ == "__main__":
    unittest.main()

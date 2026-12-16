"""Week 3: instruction classes, cycle costs, CPI and pipeline estimates."""

import unittest

from analysis import isa
from analysis.metrics import cpi, instruction_mix, pipeline
from analysis.record import Recorder, Recording, record_scripted
from tests.test_cpu import cpu_with


def recording(*pairs):
    """pairs of (opcode, taken)"""
    rec = Recording("synthetic", "test")
    rec.executed = list(pairs)
    return rec


class TestIsa(unittest.TestCase):
    def test_names(self):
        self.assertEqual(isa.name(0x8124), "8XY4")
        self.assertEqual(isa.name(0xD125), "DXYN")
        self.assertEqual(isa.name(0xF365), "FX65")
        self.assertEqual(isa.name(0x00EE), "00EE")
        self.assertEqual(isa.name(0x0123), "0NNN")

    def test_every_executable_pattern_has_a_group(self):
        patterns = {"00E0", "00EE", "0NNN", "1NNN", "2NNN", "3XNN", "4XNN", "5XY0",
                    "6XNN", "7XNN", "8XY0", "8XY1", "8XY2", "8XY3", "8XY4", "8XY5",
                    "8XY6", "8XY7", "8XYE", "8XY8", "9XY0", "ANNN", "BNNN", "CXNN",
                    "DXYN", "EX9E", "EXA1", "FX07", "FX0A", "FX15", "FX18", "FX1E",
                    "FX29", "FX33", "FX55", "FX65"}
        self.assertEqual(patterns, set(isa.GROUP_OF))

    def test_cycle_table(self):
        self.assertEqual(isa.cycles(0x8124), 1)        # ALU
        self.assertEqual(isa.cycles(0x1234), 2)        # jump
        self.assertEqual(isa.cycles(0x3105), 2)        # skip
        self.assertEqual(isa.cycles(0x2300), 3)        # call
        self.assertEqual(isa.cycles(0x00EE), 3)        # return
        self.assertEqual(isa.cycles(0xF355), 1 + 4)    # V0..V3 = 4 bytes
        self.assertEqual(isa.cycles(0xF065), 1 + 1)
        self.assertEqual(isa.cycles(0xF233), 1 + 3)
        self.assertEqual(isa.cycles(0xD12F, cost_per_row=1), 1 + 15)
        self.assertEqual(isa.cycles(0xD125, cost_per_row=3), 1 + 15)

    def test_register_reads(self):
        self.assertEqual(isa.reads(0x8124), {1, 2})
        self.assertEqual(isa.reads(0x8126), {2})       # shift reads VY
        self.assertEqual(isa.reads(0xF255), {0, 1, 2})
        self.assertEqual(isa.reads(0x6105), set())
        self.assertEqual(isa.loads_from_memory(0xF265), {0, 1, 2})
        self.assertEqual(isa.loads_from_memory(0x6105), set())


class TestMetrics(unittest.TestCase):
    def test_mix_and_cpi(self):
        rec = recording((0x6005, False), (0x7001, False), (0x3005, True),
                        (0xD015, False), (0x1200, True))
        mix = instruction_mix(rec)
        self.assertEqual(mix.by_group, {isa.ARITH: 1, isa.DATA: 2, isa.CONTROL: 2})
        result = cpi(rec, cost_per_row=1, clock_hz=1_000_000)
        # 1 + 1 + 2 + (1 + 5) + 2 = 12 cycles over 5 instructions
        self.assertEqual(result.cycles, 12)
        self.assertAlmostEqual(result.cpi, 12 / 5)
        self.assertAlmostEqual(result.cpu_time_s, 12e-6)
        self.assertAlmostEqual(result.clock_cycle_time_ns, 1000)

    def test_pipeline_penalties(self):
        rec = recording(
            (0xF165, False),   # load V0, V1 from memory
            (0x8014, False),   # reads V0, V1 right after -> 1 stall
            (0x3005, True),    # skip taken -> 2
            (0x4005, False),   # skip not taken -> 0
            (0x2300, True),    # call -> 2
            (0x00EE, True),    # return -> 2
            (0x1200, True),    # jump -> 2
        )
        p = pipeline(rec)
        self.assertEqual((p.taken_jumps, p.taken_skips, p.taken_calls_returns),
                         (1, 1, 2))
        self.assertEqual(p.control_stalls, 8)
        self.assertEqual(p.load_use_stalls, 1)
        self.assertEqual(p.total_cycles, 7 + 4 + 8 + 1)

    def test_load_use_needs_adjacent_reader(self):
        rec = recording((0xF065, False), (0x6105, False), (0x7001, False))
        self.assertEqual(pipeline(rec).load_use_stalls, 0)


class TestRecorder(unittest.TestCase):
    def test_fetch_merged_and_taken_flag(self):
        rec = Recording("t", "test")
        cpu = cpu_with(0x3000, 0x0000, 0xA300, 0xF065)  # V0==0 -> skip
        r = Recorder(rec)
        r.attach(cpu)
        for _ in range(3):
            r.on_step(cpu.step())
        self.assertEqual(rec.executed, [(0x3000, True), (0xA300, False), (0xF065, False)])
        self.assertEqual(rec.accesses, [("I", 0x200, 2), ("I", 0x204, 2),
                                        ("I", 0x206, 2), ("R", 0x300, 1)])

    def test_scripted_recording_is_deterministic(self):
        a = record_scripted("br8kout.ch8", seconds=2)
        b = record_scripted("br8kout.ch8", seconds=2)
        self.assertEqual(a.frames, 120)
        self.assertEqual(a.executed, b.executed)
        self.assertGreater(a.instruction_count, 100)


if __name__ == "__main__":
    unittest.main()

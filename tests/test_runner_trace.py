"""Run loop and --trace formatting."""

import unittest

from chip8.runner import run
from chip8.trace import format_trace
from tests.test_cpu import cpu_with


class TestRunnerAndTrace(unittest.TestCase):
    def test_runner_stops_on_self_jump(self):
        cpu = cpu_with(0x6001, 0x1202)
        result = run(cpu)
        self.assertTrue(result.halted)
        self.assertEqual(result.cycles, 2)

    def test_trace_line(self):
        cpu = cpu_with(0x6A42)
        ins = cpu.step()
        line = format_trace(cpu, ins)
        self.assertTrue(line.startswith("PC=0200 OP=6A42 X=A Y=4 N=2 NN=42 NNN=A42"))
        self.assertIn("VA=42", line)
        self.assertIn("I=0000", line)


if __name__ == "__main__":
    unittest.main()

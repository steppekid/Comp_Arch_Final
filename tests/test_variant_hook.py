"""register_instruction(): the hook for the course variant opcode."""

import unittest

from chip8.cpu import CPU
from tests.test_cpu import cpu_with


class TestVariantHook(unittest.TestCase):
    def test_registered_instruction_runs(self):
        def double_vx(cpu, ins):
            cpu.v[ins.x] = (cpu.v[ins.x] * 2) & 0xFF

        cpu = cpu_with(0x6390, 0xF375)
        cpu.register_instruction("FX75", 0xF0FF, 0xF075, double_vx)
        cpu.step()
        cpu.step()
        self.assertEqual(cpu.v[3], 0x20)  # 0x90 * 2 = 0x120 -> 0x20

    def test_bad_mask_rejected(self):
        with self.assertRaises(ValueError):
            CPU().register_instruction("bad", 0xF000, 0x0F00, lambda c, i: None)


if __name__ == "__main__":
    unittest.main()

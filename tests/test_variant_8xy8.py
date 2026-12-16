"""The Team A variant instruction 8XY8 and its demo program."""

import unittest
from pathlib import Path

from chip8.cpu import CPU
from chip8.hexrun import parse_hex_program
from chip8.runner import run
from chip8.variant import install_variant
from tests.test_cpu import cpu_with

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "variant_8xy8.hex"


class TestMultiply(unittest.TestCase):
    def mul(self, vx, vy, x=1, y=2):
        cpu = install_variant(cpu_with(0x8008 | (x << 8) | (y << 4)))
        cpu.v[x], cpu.v[y] = vx, vy
        cpu.step()
        return cpu.v[x], cpu.v[0xF]

    def test_small_product(self):
        self.assertEqual(self.mul(6, 7), (42, 0))

    def test_product_over_255(self):
        self.assertEqual(self.mul(25, 20), (0xF4, 0x01))   # 500

    def test_largest_product(self):
        self.assertEqual(self.mul(255, 255), (0x01, 0xFE))  # 65025 = 0xFE01

    def test_x_is_f_keeps_high_byte(self):
        self.assertEqual(self.mul(25, 20, x=0xF, y=1), (0x01, 0x01))

    def test_not_installed_means_unknown(self):
        from chip8.cpu import UnknownOpcodeError
        with self.assertRaises(UnknownOpcodeError):
            cpu_with(0x8128).step()


class TestDemoProgram(unittest.TestCase):
    def test_demo_shows_244_and_1(self):
        cpu = install_variant(CPU())
        cpu.load_rom(parse_hex_program(EXAMPLE.read_text(encoding="utf-8")))
        result = run(cpu)
        self.assertTrue(result.halted)
        self.assertEqual(list(cpu.memory[0x300:0x303]), [2, 4, 4])
        self.assertEqual(cpu.v[0xD], 1)
        self.assertGreater(cpu.display.lit_count(), 0)


if __name__ == "__main__":
    unittest.main()

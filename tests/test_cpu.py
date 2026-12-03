"""Machine state, fetch/decode and Milestone A opcodes.

Run all tests with:  py -m unittest discover tests -v
"""

import unittest

from chip8.cpu import (CPU, PROGRAM_START, RomTooLargeError, UnknownOpcodeError,
                       decode)
from chip8.font import FONT, FONT_START


def cpu_with(*words):
    """Make a CPU whose ROM is the given 16-bit opcodes."""
    cpu = CPU()
    data = bytearray()
    for w in words:
        data += bytes([w >> 8, w & 0xFF])
    cpu.load_rom(bytes(data))
    return cpu


class TestInitialState(unittest.TestCase):
    def test_reset_values(self):
        cpu = CPU()
        self.assertEqual(len(cpu.memory), 4096)
        self.assertEqual(cpu.pc, 0x200)
        self.assertEqual(cpu.i, 0)
        self.assertEqual(cpu.sp, 0)
        self.assertEqual(len(cpu.stack), 16)
        self.assertEqual(list(cpu.v), [0] * 16)
        self.assertEqual((cpu.delay_timer, cpu.sound_timer), (0, 0))
        self.assertEqual(cpu.keys, [False] * 16)
        self.assertEqual(cpu.display.lit_count(), 0)

    def test_font_loaded_at_0x050(self):
        cpu = CPU()
        self.assertEqual(bytes(cpu.memory[FONT_START:FONT_START + 80]), FONT)

    def test_quirks_mode_byte(self):
        self.assertEqual(CPU().memory[0x1FF], 1)

    def test_rom_loaded_at_0x200(self):
        cpu = CPU()
        cpu.load_rom(b"\x12\x34")
        self.assertEqual(cpu.memory[0x200], 0x12)
        self.assertEqual(cpu.memory[0x201], 0x34)

    def test_rom_too_large(self):
        with self.assertRaises(RomTooLargeError):
            CPU().load_rom(bytes(4096 - PROGRAM_START + 1))


class TestFetchDecode(unittest.TestCase):
    def test_decode_fields(self):
        ins = decode(0xD123, 0x200)
        self.assertEqual((ins.x, ins.y, ins.n, ins.nn, ins.nnn),
                         (0x1, 0x2, 0x3, 0x23, 0x123))

    def test_fetch_is_big_endian_and_advances_pc(self):
        cpu = cpu_with(0xA2F0)
        opcode, address = cpu.fetch()
        self.assertEqual(opcode, 0xA2F0)
        self.assertEqual(address, 0x200)
        self.assertEqual(cpu.pc, 0x202)

    def test_fetch_wraps_memory_address(self):
        cpu = CPU()
        cpu.memory[0xFFF] = 0xAB
        cpu.memory[0x000] = 0xCD
        cpu.pc = 0xFFF
        opcode, _ = cpu.fetch()
        self.assertEqual(opcode, 0xABCD)

    def test_unknown_opcode_message(self):
        cpu = cpu_with(0x00E0, 0xF0FF)
        cpu.step()
        with self.assertRaises(UnknownOpcodeError) as ctx:
            cpu.step()
        self.assertIn("0xF0FF", str(ctx.exception))
        self.assertIn("PC=0x0202", str(ctx.exception))


class TestMilestoneAOpcodes(unittest.TestCase):
    def test_0nnn_ignored(self):
        cpu = cpu_with(0x0123)
        cpu.step()
        self.assertEqual(cpu.pc, 0x202)

    def test_00e0_clears_screen(self):
        cpu = cpu_with(0x00E0)
        cpu.display.flip(5, 5)
        cpu.step()
        self.assertEqual(cpu.display.lit_count(), 0)

    def test_1nnn_jump(self):
        cpu = cpu_with(0x1ABC)
        cpu.step()
        self.assertEqual(cpu.pc, 0xABC)

    def test_6xnn_set(self):
        cpu = cpu_with(0x6A42)
        cpu.step()
        self.assertEqual(cpu.v[0xA], 0x42)

    def test_7xnn_add_wraps_without_flag(self):
        cpu = cpu_with(0x60FF, 0x7002)
        cpu.v[0xF] = 0x55
        cpu.step()
        cpu.step()
        self.assertEqual(cpu.v[0], 0x01)
        self.assertEqual(cpu.v[0xF], 0x55)  # untouched

    def test_annn_set_i(self):
        cpu = cpu_with(0xA123)
        cpu.step()
        self.assertEqual(cpu.i, 0x123)


class TestDraw(unittest.TestCase):
    def draw(self, x, y, n, sprite, cpu=None):
        cpu = cpu or CPU()
        cpu.memory[0x300:0x300 + len(sprite)] = sprite
        cpu.i = 0x300
        cpu.v[0], cpu.v[1] = x, y
        cpu.memory[cpu.pc] = 0xD0
        cpu.memory[cpu.pc + 1] = 0x10 | n
        cpu.step()
        return cpu

    def test_draws_bits_msb_first(self):
        cpu = self.draw(0, 0, 1, bytes([0b10100000]))
        self.assertEqual([cpu.display.get(x, 0) for x in range(4)], [1, 0, 1, 0])
        self.assertEqual(cpu.v[0xF], 0)

    def test_xor_and_collision(self):
        cpu = self.draw(0, 0, 1, bytes([0xFF]))
        cpu = self.draw(0, 0, 1, bytes([0xFF]), cpu)  # same sprite again
        self.assertEqual(cpu.display.lit_count(), 0)
        self.assertEqual(cpu.v[0xF], 1)

    def test_no_collision_resets_vf(self):
        cpu = CPU()
        cpu.v[0xF] = 1
        cpu = self.draw(0, 0, 1, bytes([0x80]), cpu)
        self.assertEqual(cpu.v[0xF], 0)

    def test_start_position_wraps(self):
        cpu = self.draw(64 + 3, 32 + 2, 1, bytes([0x80]))
        self.assertEqual(cpu.display.get(3, 2), 1)

    def test_clips_right_edge(self):
        cpu = self.draw(60, 0, 1, bytes([0xFF]))
        self.assertEqual(cpu.display.lit_count(), 4)  # x = 60..63 only
        self.assertEqual(cpu.display.get(0, 0), 0)    # did not wrap

    def test_clips_bottom_edge(self):
        cpu = self.draw(0, 30, 4, bytes([0x80] * 4))
        self.assertEqual(cpu.display.lit_count(), 2)  # rows 30, 31 only
        self.assertEqual(cpu.display.get(0, 0), 0)


if __name__ == "__main__":
    unittest.main()

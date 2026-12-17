"""The assembler and our own game Whack-8XY8, which uses the 8XY8 variant."""

import random
import unittest
from pathlib import Path

from chip8.asm import AsmError, assemble
from chip8.cpu import CPU, UnknownOpcodeError
from chip8.runner import run_frame
from chip8.variant import install_variant

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "programs" / "whack8xy8.asm"
ROM = ROOT / "roms" / "games" / "whack8xy8.ch8"


def words(rom):
    return [rom[i] << 8 | rom[i + 1] for i in range(0, len(rom), 2)]


class TestAssembler(unittest.TestCase):
    def test_encodings(self):
        src = """
            CLS
            RET
            JP 0x234
            JP V0, 0x300
            CALL 0x456
            SE V1, 0x22
            SNE V1, 0x22
            SE V1, V2
            SNE V1, V2
            LD V3, 255
            LD V3, V4
            LD I, 0x123
            LD V5, DT
            LD V5, K
            LD DT, V5
            LD ST, V5
            LD F, V5
            LD B, V5
            LD [I], V5
            LD V5, [I]
            ADD V6, 1
            ADD V6, V7
            ADD I, V6
            OR V1, V2
            AND V1, V2
            XOR V1, V2
            SUB V1, V2
            SHR V1, V2
            SUBN V1, V2
            SHL V1, V2
            MUL V1, V2
            RND VA, 0x0F
            DRW V1, V2, 5
            SKP VE
            SKNP VE
        """
        self.assertEqual(words(assemble(src)), [
            0x00E0, 0x00EE, 0x1234, 0xB300, 0x2456, 0x3122, 0x4122, 0x5120,
            0x9120, 0x63FF, 0x8340, 0xA123, 0xF507, 0xF50A, 0xF515, 0xF518,
            0xF529, 0xF533, 0xF555, 0xF565, 0x7601, 0x8674, 0xF61E, 0x8121,
            0x8122, 0x8123, 0x8125, 0x8126, 0x8127, 0x812E, 0x8128, 0xCA0F,
            0xD125, 0xEE9E, 0xEEA1])

    def test_labels_forward_and_back(self):
        rom = assemble("start: JP later\nlater: JP start\ndata: db 1, 0x2, 0b11")
        self.assertEqual(rom, bytes([0x12, 0x02, 0x12, 0x00, 1, 2, 3]))

    def test_errors(self):
        for bad in ("JP nowhere", "LD V1, 256", "FOO V1", "x: CLS\nx: CLS", "DRW V1, V2, 16"):
            with self.assertRaises(AsmError, msg=bad):
                assemble(bad)


class TestWhack8XY8(unittest.TestCase):
    def new_game(self, seed=1, variant=True):
        rng = random.Random(seed)
        cpu = CPU(random_byte=lambda: rng.randrange(256))
        if variant:
            install_variant(cpu)
        cpu.load_rom(ROM.read_bytes())
        return cpu

    def test_committed_rom_matches_source(self):
        self.assertEqual(assemble(SOURCE.read_text(encoding="utf-8")), ROM.read_bytes())

    def test_needs_the_variant(self):
        cpu = self.new_game(variant=False)
        with self.assertRaises(UnknownOpcodeError):
            for _ in range(10):
                run_frame(cpu, 11, True)

    def test_perfect_player_scores_and_game_uses_8xy8(self):
        cpu = self.new_game()
        muls, cells = 0, set()

        def count(ins):
            nonlocal muls
            muls += (ins.opcode & 0xF00F) == 0x8008

        for _ in range(1800):                  # 30 s
            keys = [False] * 16
            if cpu.v[3] < cpu.v[5]:
                keys[9] = True                 # D: right
            elif cpu.v[3] > cpu.v[5]:
                keys[7] = True                 # A: left
            elif cpu.v[4] < cpu.v[6]:
                keys[8] = True                 # S: down
            elif cpu.v[4] > cpu.v[6]:
                keys[5] = True                 # W: up
            else:
                keys[6] = True                 # E: whack
            cpu.keys = keys
            run_frame(cpu, 11, True, count)
            cells.add((cpu.v[5], cpu.v[6]))
        self.assertGreater(cpu.v[8], 20)        # score
        self.assertGreater(muls, 100)
        self.assertTrue(all(c < 8 and r < 3 for c, r in cells))   # VF range scaling
        self.assertGreater(len(cells), 15)

    def test_idle_player_scores_nothing(self):
        cpu = self.new_game()
        for _ in range(600):
            run_frame(cpu, 11, True)
        self.assertEqual(cpu.v[8], 0)


if __name__ == "__main__":
    unittest.main()

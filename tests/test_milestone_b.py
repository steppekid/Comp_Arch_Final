"""Unit tests for the Milestone B opcodes and the frame loop."""

import unittest

from chip8.cpu import CPU, StackOverflowError, StackUnderflowError, UnknownOpcodeError
from chip8.runner import run_frame
from tests.test_cpu import cpu_with


def run_steps(cpu, n):
    for _ in range(n):
        cpu.step()


class TestSubroutines(unittest.TestCase):
    def test_call_and_return(self):
        # 0x200: call 0x206 ; 0x202: V0=1 ; 0x204: (unused) ; 0x206: return
        cpu = cpu_with(0x2206, 0x6001, 0x0000, 0x00EE)
        cpu.step()
        self.assertEqual((cpu.pc, cpu.sp, cpu.stack[0]), (0x206, 1, 0x202))
        cpu.step()
        self.assertEqual((cpu.pc, cpu.sp), (0x202, 0))
        cpu.step()
        self.assertEqual(cpu.v[0], 1)

    def test_stack_overflow(self):
        cpu = cpu_with(0x2200)  # calls itself forever
        run_steps(cpu, 16)
        with self.assertRaises(StackOverflowError):
            cpu.step()

    def test_stack_underflow(self):
        with self.assertRaises(StackUnderflowError):
            cpu_with(0x00EE).step()


class TestSkips(unittest.TestCase):
    def check(self, words, setup, skipped):
        cpu = cpu_with(*words)
        setup(cpu)
        cpu.step()
        self.assertEqual(cpu.pc, 0x204 if skipped else 0x202)

    def test_3xnn(self):
        self.check([0x3105], lambda c: c.v.__setitem__(1, 5), True)
        self.check([0x3105], lambda c: c.v.__setitem__(1, 6), False)

    def test_4xnn(self):
        self.check([0x4105], lambda c: c.v.__setitem__(1, 6), True)
        self.check([0x4105], lambda c: c.v.__setitem__(1, 5), False)

    def test_5xy0_and_9xy0(self):
        same = lambda c: (c.v.__setitem__(1, 7), c.v.__setitem__(2, 7))
        self.check([0x5120], same, True)
        self.check([0x9120], same, False)

    def test_5xy1_is_unknown(self):
        with self.assertRaises(UnknownOpcodeError):
            cpu_with(0x5121).step()

    def test_ex9e_exa1(self):
        def press(c):
            c.v[3] = 0x1A  # only the low nibble (A) matters
            c.keys[0xA] = True
        self.check([0xE39E], press, True)
        self.check([0xE3A1], press, False)


class TestALU(unittest.TestCase):
    def alu(self, op, vx, vy, x=1, y=2):
        cpu = cpu_with(0x8000 | (x << 8) | (y << 4) | op)
        cpu.v[x], cpu.v[y] = vx, vy
        cpu.v[0xF] = 0x55 if x != 0xF and y != 0xF else cpu.v[0xF]
        cpu.step()
        return cpu.v[x], cpu.v[0xF]

    def test_copy(self):
        self.assertEqual(self.alu(0x0, 1, 9)[0], 9)

    def test_logic_resets_vf(self):
        self.assertEqual(self.alu(0x1, 0b1100, 0b1010), (0b1110, 0))
        self.assertEqual(self.alu(0x2, 0b1100, 0b1010), (0b1000, 0))
        self.assertEqual(self.alu(0x3, 0b1100, 0b1010), (0b0110, 0))

    def test_add_carry(self):
        self.assertEqual(self.alu(0x4, 200, 100), (44, 1))
        self.assertEqual(self.alu(0x4, 20, 10), (30, 0))

    def test_sub_borrow(self):
        self.assertEqual(self.alu(0x5, 10, 3), (7, 1))
        self.assertEqual(self.alu(0x5, 3, 10), (249, 0))
        self.assertEqual(self.alu(0x5, 5, 5), (0, 1))

    def test_subn(self):
        self.assertEqual(self.alu(0x7, 3, 10), (7, 1))
        self.assertEqual(self.alu(0x7, 10, 3), (249, 0))

    def test_shifts_use_vy(self):
        self.assertEqual(self.alu(0x6, 0xFF, 0b101), (0b10, 1))
        self.assertEqual(self.alu(0xE, 0xFF, 0x81), (0x02, 1))
        self.assertEqual(self.alu(0xE, 0xFF, 0x41), (0x82, 0))

    def test_flag_wins_when_x_is_f(self):
        # VF is written last, so it holds the flag, not the result.
        self.assertEqual(self.alu(0x4, 200, 100, x=0xF, y=1), (1, 1))
        self.assertEqual(self.alu(0x5, 3, 10, x=0xF, y=1), (0, 0))
        self.assertEqual(self.alu(0x6, 0, 0b11, x=0xF, y=1), (1, 1))

    def test_unknown_8xy_op(self):
        with self.assertRaises(UnknownOpcodeError):
            cpu_with(0x812F).step()


class TestMisc(unittest.TestCase):
    def test_bnnn(self):
        cpu = cpu_with(0xB300)
        cpu.v[0] = 0x10
        cpu.step()
        self.assertEqual(cpu.pc, 0x310)

    def test_cxnn_masks_random(self):
        cpu = CPU(random_byte=lambda: 0xAB)
        cpu.load_rom(bytes([0xC2, 0x0F]))
        cpu.step()
        self.assertEqual(cpu.v[2], 0x0B)

    def test_timers(self):
        cpu = cpu_with(0x6005, 0xF015, 0xF018, 0xF107)
        run_steps(cpu, 3)
        cpu.tick_timers()
        cpu.step()
        self.assertEqual((cpu.delay_timer, cpu.sound_timer, cpu.v[1]), (4, 4, 4))

    def test_timers_stop_at_zero(self):
        cpu = CPU()
        cpu.tick_timers()
        self.assertEqual((cpu.delay_timer, cpu.sound_timer), (0, 0))

    def test_fx1e_fx29(self):
        cpu = cpu_with(0x6003, 0xF01E, 0x610B, 0xF129)
        cpu.i = 0x100
        run_steps(cpu, 2)
        self.assertEqual(cpu.i, 0x103)
        run_steps(cpu, 2)
        self.assertEqual(cpu.i, 0x050 + 5 * 0xB)

    def test_fx33_bcd(self):
        cpu = cpu_with(0x60FE, 0xA300, 0xF033)
        run_steps(cpu, 3)
        self.assertEqual(list(cpu.memory[0x300:0x303]), [2, 5, 4])

    def test_fx55_fx65_and_i_increment(self):
        cpu = cpu_with(0x6011, 0x6122, 0x6233, 0xA300, 0xF255,
                       0xA300, 0x6000, 0x6100, 0xF165)
        run_steps(cpu, 5)
        self.assertEqual(list(cpu.memory[0x300:0x303]), [0x11, 0x22, 0x33])
        self.assertEqual(cpu.i, 0x303)
        run_steps(cpu, 4)
        self.assertEqual((cpu.v[0], cpu.v[1]), (0x11, 0x22))
        self.assertEqual(cpu.i, 0x302)


class TestKeyWait(unittest.TestCase):
    def test_fx0a_waits_for_press_and_release(self):
        cpu = cpu_with(0xF50A)
        cpu.step()
        self.assertEqual(cpu.pc, 0x200)        # nothing pressed: repeat
        cpu.keys[0x7] = True
        cpu.step()
        self.assertEqual(cpu.pc, 0x200)        # pressed but not released yet
        cpu.step()
        self.assertEqual(cpu.pc, 0x200)
        cpu.keys[0x7] = False
        cpu.step()
        self.assertEqual((cpu.pc, cpu.v[5]), (0x202, 0x7))

    def test_timers_run_while_waiting(self):
        cpu = cpu_with(0xF00A)
        cpu.delay_timer = 5
        run_frame(cpu, 11)
        self.assertEqual(cpu.delay_timer, 4)


class TestFrameLoop(unittest.TestCase):
    def test_timers_tick_once_per_frame(self):
        cpu = cpu_with(0x1200)  # spin
        cpu.delay_timer = cpu.sound_timer = 10
        executed = run_frame(cpu, 11)
        self.assertEqual(len(executed), 11)
        self.assertEqual((cpu.delay_timer, cpu.sound_timer), (9, 9))

    def test_display_wait_ends_frame_after_draw(self):
        cpu = cpu_with(0x6000, 0xD001, 0x6001, 0x6002)
        executed = run_frame(cpu, 11, display_wait=True)
        self.assertEqual(len(executed), 2)


class TestMemoryObserver(unittest.TestCase):
    def test_observer_sees_fetch_read_write(self):
        log = []
        cpu = cpu_with(0xA300, 0xF033, 0xF065)
        cpu.memory_observer = lambda kind, addr: log.append((kind, addr))
        run_steps(cpu, 3)
        self.assertEqual(log[:2], [("fetch", 0x200), ("fetch", 0x201)])
        self.assertIn(("write", 0x302), log)
        self.assertIn(("read", 0x300), log)


if __name__ == "__main__":
    unittest.main()

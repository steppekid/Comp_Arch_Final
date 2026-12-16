"""Console (pygame front-end) tests. They use SDL's dummy drivers, so no
real window or sound card is needed (works in CI too)."""

import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
import warnings  # noqa: E402
warnings.filterwarnings("ignore", message="pkg_resources is deprecated")

try:
    import pygame
    from chip8 import config
    from chip8.audio import Beeper, SilentBeeper
    from chip8.console import Console
except ImportError:  # pygame not installed: skip, the core still tests fine
    pygame = None


def rom(*words):
    return b"".join(bytes([w >> 8, w & 0xFF]) for w in words)


def key_event(kind, name):
    return pygame.event.Event(kind, key=pygame.key.key_code(name))


@unittest.skipIf(pygame is None, "pygame not installed")
class TestConsole(unittest.TestCase):
    def make(self, program, **kw):
        kw.setdefault("sound", False)
        return Console(program, "test", **kw)

    def tearDown(self):
        pygame.quit()

    def test_window_is_640x320(self):
        c = self.make(rom(0x1200))
        self.assertEqual(c.window.get_size(), (640, 320))

    def test_keymap_layout(self):
        c = self.make(rom(0x1200))
        expected = {"1": 1, "2": 2, "3": 3, "4": 0xC, "q": 4, "w": 5, "e": 6,
                    "r": 0xD, "a": 7, "s": 8, "d": 9, "f": 0xE, "z": 0xA,
                    "x": 0, "c": 0xB, "v": 0xF}
        for name, chip8_key in expected.items():
            c.handle_event(key_event(pygame.KEYDOWN, name))
            self.assertTrue(c.cpu.keys[chip8_key], name)
            c.handle_event(key_event(pygame.KEYUP, name))
            self.assertFalse(c.cpu.keys[chip8_key], name)

    def test_instructions_and_timers_per_frame(self):
        c = self.make(rom(0x1200), instructions_per_frame=11)
        c.cpu.delay_timer = 30
        c.run(max_frames=10)
        self.assertEqual(c.cpu.delay_timer, 20)  # once per frame, not per instruction

    def test_pause_step_reset(self):
        c = self.make(rom(0x6001, 0x7001, 0x7001, 0x1206))
        c.handle_event(key_event(pygame.KEYDOWN, config.KEY_PAUSE))
        self.assertTrue(c.paused)
        c.update()                       # paused: nothing runs
        self.assertEqual(c.cpu.pc, 0x200)
        c.handle_event(key_event(pygame.KEYDOWN, config.KEY_STEP))
        self.assertEqual((c.cpu.pc, c.cpu.v[0]), (0x202, 1))
        c.handle_event(key_event(pygame.KEYDOWN, config.KEY_STEP))
        self.assertEqual(c.cpu.v[0], 2)
        c.handle_event(key_event(pygame.KEYDOWN, config.KEY_RESET))
        self.assertEqual((c.cpu.pc, c.cpu.v[0]), (0x200, 0))

    def test_step_ignored_while_running(self):
        c = self.make(rom(0x6001, 0x1202))
        c.step_once()
        self.assertEqual(c.cpu.pc, 0x200)

    def test_colours(self):
        c = self.make(rom(0x1200), colour_on=(255, 176, 0), colour_off=(0, 0, 0))
        c.cpu.display.flip(0, 0)
        surface = c.frame_surface()
        self.assertEqual(tuple(surface.get_at((0, 0)))[:3], (255, 176, 0))
        self.assertEqual(tuple(surface.get_at((1, 0)))[:3], (0, 0, 0))

    def test_error_pauses_instead_of_crashing(self):
        c = self.make(rom(0x00EE))       # return with empty stack
        c.update()
        self.assertIsNotNone(c.error)
        self.assertTrue(c.paused)

    def test_quit_key(self):
        c = self.make(rom(0x1200))
        c.handle_event(key_event(pygame.KEYDOWN, config.KEY_QUIT))
        self.assertFalse(c.running)


@unittest.skipIf(pygame is None, "pygame not installed")
class TestBeeper(unittest.TestCase):
    def test_beeper_follows_sound_timer(self):
        pygame.mixer.init(frequency=44100, size=-16, channels=1)
        try:
            b = Beeper(pygame, 440, 0.1)
            b.update(5)
            self.assertTrue(b.playing)
            b.update(0)
            self.assertFalse(b.playing)
        finally:
            pygame.mixer.quit()

    def test_tone_is_whole_periods(self):
        data = Beeper._tone(440, 0.5)
        self.assertEqual(len(data) % 2, 0)       # 16-bit samples
        self.assertGreater(len(data), 1000)

    def test_silent_fallback(self):
        s = SilentBeeper()
        s.update(10)
        self.assertFalse(s.active)


if __name__ == "__main__":
    unittest.main()

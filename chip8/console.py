"""The graphical console (Week 2): window, keypad, beeper, 60 FPS frame loop.

The CPU knows nothing about pygame. This module only:
  * turns key events into cpu.keys[...] = True/False,
  * calls runner.run_frame() 60 times per second,
  * paints cpu.display onto a window, and
  * starts/stops the beep from cpu.sound_timer.
"""

import os
import sys
import warnings

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
# pygame 2.6 imports the deprecated pkg_resources; the warning is harmless noise.
warnings.filterwarnings("ignore", message="pkg_resources is deprecated")
import pygame  # noqa: E402

from . import config  # noqa: E402
from .audio import make_beeper  # noqa: E402
from .cpu import CPU, Chip8Error  # noqa: E402
from .display import WIDTH, HEIGHT  # noqa: E402
from .runner import run_frame  # noqa: E402
from .trace import format_trace  # noqa: E402
from .variant import install_variant  # noqa: E402


class Console:
    def __init__(self, rom_bytes, rom_name="ROM", *,
                 instructions_per_frame=config.INSTRUCTIONS_PER_FRAME,
                 display_wait=config.DISPLAY_WAIT, variant=True, sound=True,
                 scale=config.SCALE, colour_on=config.COLOUR_ON,
                 colour_off=config.COLOUR_OFF, keymap=config.KEYMAP,
                 trace=False, on_step=None, on_reset=None):
        """on_step(ins) runs after every instruction and on_reset(cpu) after
        every (re)start; the Week 3 recorder uses them to watch the CPU."""
        self.rom_bytes = rom_bytes
        self.rom_name = rom_name
        self.instructions_per_frame = instructions_per_frame
        self.display_wait = display_wait
        self.variant = variant
        self.trace = trace
        self.on_step = on_step
        self.on_reset = on_reset
        self.scale = scale
        self.on_bytes = bytes(colour_on)
        self.off_bytes = bytes(colour_off)

        pygame.display.init()
        # pygame key code -> CHIP-8 key number
        self.keymap = {pygame.key.key_code(name): value for name, value in keymap.items()}
        self.control_keys = {
            pygame.key.key_code(config.KEY_PAUSE): self.toggle_pause,
            pygame.key.key_code(config.KEY_STEP): self.step_once,
            pygame.key.key_code(config.KEY_RESET): self.reset,
            pygame.key.key_code(config.KEY_QUIT): self.quit,
        }

        self.window = pygame.display.set_mode((WIDTH * scale, HEIGHT * scale))
        self.clock = pygame.time.Clock()
        self.beeper = make_beeper(pygame, config.BEEP_FREQUENCY_HZ,
                                  config.BEEP_VOLUME, enabled=sound)
        self.running = True
        self.paused = False
        self.error = None
        self.frames = 0
        self.reset()

    # ---------------- machine control ----------------

    def reset(self):
        """Fresh CPU with the same ROM: like pressing the reset button."""
        self.cpu = CPU()
        if self.variant:
            install_variant(self.cpu)
        self.cpu.load_rom(self.rom_bytes)
        if self.on_reset:
            self.on_reset(self.cpu)
        self.error = None
        self.update_caption()

    def toggle_pause(self):
        if self.error is None:
            self.paused = not self.paused
            self.update_caption()

    def step_once(self):
        """Run exactly one instruction; only allowed while paused."""
        if self.paused and self.error is None:
            try:
                ins = self.cpu.step()
                print(format_trace(self.cpu, ins))
            except Chip8Error as err:
                self.fail(err)
            self.update_caption()

    def quit(self):
        self.running = False

    def fail(self, err):
        """Stop the machine on an emulator error but keep the window open."""
        self.error = err
        self.paused = True
        print(f"ERROR: {err}", file=sys.stderr)
        self.update_caption()

    # ---------------- input ----------------

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.quit()
        elif event.type in (pygame.KEYDOWN, pygame.KEYUP):
            down = event.type == pygame.KEYDOWN
            if event.key in self.keymap:
                self.cpu.keys[self.keymap[event.key]] = down
            elif down and event.key in self.control_keys:
                self.control_keys[event.key]()
        elif event.type == pygame.WINDOWFOCUSLOST:
            self.cpu.keys = [False] * 16  # don't leave keys stuck down

    # ---------------- one frame ----------------

    def update(self):
        """Advance the machine by one 1/60 s frame (unless paused)."""
        if self.paused:
            self.beeper.update(0)
            return
        def on_step(ins):
            if self.trace:
                print(format_trace(self.cpu, ins))
            if self.on_step:
                self.on_step(ins)
        try:
            run_frame(self.cpu, self.instructions_per_frame, self.display_wait, on_step)
        except Chip8Error as err:
            self.fail(err)
        self.beeper.update(self.cpu.sound_timer)
        self.frames += 1

    def frame_surface(self):
        """The 64x32 framebuffer as a pygame Surface in the team colours."""
        on, off = self.on_bytes, self.off_bytes
        rgb = b"".join(on if p else off for p in self.cpu.display.pixels)
        return pygame.image.frombuffer(rgb, (WIDTH, HEIGHT), "RGB")

    def draw(self):
        scaled = pygame.transform.scale(self.frame_surface(), self.window.get_size())
        self.window.blit(scaled, (0, 0))
        pygame.display.flip()

    def update_caption(self):
        state = "ERROR" if self.error else ("PAUSED" if self.paused else "running")
        extra = f"  PC={self.cpu.pc:04X}" if self.paused else ""
        pygame.display.set_caption(f"CHIP-8 - {self.rom_name} [{state}]{extra}")

    # ---------------- main loop ----------------

    def run(self, max_frames=None):
        """Event -> update -> draw, paced to config.FPS frames per second."""
        try:
            while self.running and (max_frames is None or self.frames < max_frames):
                for event in pygame.event.get():
                    self.handle_event(event)
                self.update()
                self.draw()
                self.clock.tick(config.FPS)
        finally:
            self.beeper.close()
            pygame.quit()

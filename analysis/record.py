"""Record what a game does: every executed instruction and every memory access.

Two ways to get 2 minutes of play:
  * record_scripted(): headless and deterministic. 120 s x 60 FPS = 7200
    frames are emulated as fast as possible, with a seeded random "player"
    pressing the game's control keys. Same seed -> identical results.
  * record_live(): open the window and really play for 120 s while recording.
"""

import random
from dataclasses import dataclass, field
from pathlib import Path

from chip8 import config
from chip8.cpu import CPU
from chip8.runner import run_frame
from chip8.variant import install_variant

GAME_DIR = Path(__file__).resolve().parent.parent / "roms" / "games"


@dataclass
class Recording:
    game: str
    mode: str                                    # "scripted" or "live"
    frames: int = 0
    executed: list = field(default_factory=list)  # (opcode, taken) per instruction
    accesses: list = field(default_factory=list)  # (kind, address, size)

    @property
    def instruction_count(self):
        return len(self.executed)


class Recorder:
    """Attach to a CPU; collects instructions and memory accesses.

    Memory access kinds: "I" instruction fetch (2 bytes, one access),
    "R" data read (1 byte), "W" data write (1 byte).
    """

    def __init__(self, recording):
        self.rec = recording
        self.cpu = None
        self._fetch_high = None   # address of a fetched high byte awaiting its low byte

    def attach(self, cpu):
        self.cpu = cpu
        cpu.memory_observer = self.on_memory

    def on_memory(self, kind, address):
        if kind == "fetch":
            if self._fetch_high is not None and address == (self._fetch_high + 1) & 0xFFF:
                k, a, _ = self.rec.accesses[-1]
                self.rec.accesses[-1] = (k, a, 2)    # merge the 2 opcode bytes
                self._fetch_high = None
                return
            self._fetch_high = address
            self.rec.accesses.append(("I", address, 1))
        else:
            self._fetch_high = None
            self.rec.accesses.append(("R" if kind == "read" else "W", address, 1))

    def on_step(self, ins):
        """Called after each instruction: was the next PC not simply PC+2?"""
        taken = self.cpu.pc != (ins.address + 2) & 0xFFFF
        self.rec.executed.append((ins.opcode, taken))


class ScriptedPlayer:
    """Seeded random key presses: hold one control key (or none) for a while."""

    def __init__(self, keys, seed):
        self.keys = list(keys)
        self.rng = random.Random(seed)
        self.held = None
        self.frames_left = 0

    def keys_for_next_frame(self):
        if self.frames_left == 0:
            self.held = self.rng.choice(self.keys + [None])
            self.frames_left = self.rng.randint(4, 30)
        self.frames_left -= 1
        return [k == self.held for k in range(16)]


def new_cpu(seed):
    rng = random.Random(seed)
    return install_variant(CPU(random_byte=lambda: rng.randrange(256)))


def record_scripted(game, seconds=config.ANALYSIS_SECONDS, seed=config.RANDOM_SEED,
                    instructions_per_frame=config.INSTRUCTIONS_PER_FRAME,
                    display_wait=config.DISPLAY_WAIT):
    rec = Recording(game, "scripted")
    cpu = new_cpu(seed)
    cpu.load_rom((GAME_DIR / game).read_bytes())
    recorder = Recorder(rec)
    recorder.attach(cpu)
    player = ScriptedPlayer(config.ANALYSIS_INPUT_KEYS.get(game, range(16)), seed + 1)

    def on_step(ins):
        recorder.on_step(ins)

    for _ in range(seconds * config.FPS):
        cpu.keys = player.keys_for_next_frame()
        run_frame(cpu, instructions_per_frame, display_wait, on_step)
        rec.frames += 1
    return rec


def record_live(game, seconds=config.ANALYSIS_SECONDS):
    """Play the game in the window for `seconds`; returns the recording."""
    from chip8.console import Console

    rec = Recording(game, "live")
    recorder = Recorder(rec)
    console = Console((GAME_DIR / game).read_bytes(), game,
                      on_step=recorder.on_step, on_reset=recorder.attach)
    console.run(max_frames=seconds * config.FPS)
    rec.frames = console.frames
    return rec

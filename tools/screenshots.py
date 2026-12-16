"""Save amber-on-black PNG screenshots of games (used by the poster).

    py tools/screenshots.py            -> poster/img/<game>.png

Each game runs headless with the same seeded scripted player as the Week 3
analysis, and the frame listed in SHOTS is saved at 10x scale (640x320).
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import warnings  # noqa: E402
warnings.filterwarnings("ignore", message="pkg_resources is deprecated")
import pygame  # noqa: E402

from analysis.record import GAME_DIR, ScriptedPlayer, new_cpu  # noqa: E402
from chip8 import config  # noqa: E402
from chip8.display import HEIGHT, WIDTH  # noqa: E402
from chip8.runner import run_frame  # noqa: E402

# game -> (frame to capture, keys the player may press)
SHOTS = {
    "br8kout.ch8": (900, [0x7, 0x9]),
    "down8.ch8": (1500, [0x5, 0x7, 0x9]),
    "slipperyslope.ch8": (7199, [0x5, 0x6, 0x7, 0x8, 0x9]),
    "superpong.ch8": (600, [0x6, 0x5, 0x8]),
}


def screenshot(cpu, path, scale=config.SCALE):
    on, off = bytes(config.COLOUR_ON), bytes(config.COLOUR_OFF)
    rgb = b"".join(on if p else off for p in cpu.display.pixels)
    surface = pygame.image.frombuffer(rgb, (WIDTH, HEIGHT), "RGB")
    pygame.image.save(pygame.transform.scale(surface, (WIDTH * scale, HEIGHT * scale)), path)


def main():
    out = ROOT / "poster" / "img"
    out.mkdir(parents=True, exist_ok=True)
    for game, (frame, keys) in SHOTS.items():
        cpu = new_cpu(config.RANDOM_SEED)
        cpu.load_rom((GAME_DIR / game).read_bytes())
        player = ScriptedPlayer(keys, config.RANDOM_SEED + 1)
        for _ in range(frame):
            cpu.keys = player.keys_for_next_frame()
            run_frame(cpu, config.INSTRUCTIONS_PER_FRAME, config.DISPLAY_WAIT)
        path = out / game.replace(".ch8", ".png")
        screenshot(cpu, str(path))
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

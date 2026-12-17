"""Run the Timendus chip8-test-suite ROMs and the games, and verify results.

    py tests/run_test_suite.py              # test-suite ROMs vs golden screens
    py tests/run_test_suite.py --games      # also smoke/input-test every game
    py tests/run_test_suite.py --download   # fetch missing test-suite ROMs first
    py tests/run_test_suite.py --save NAME  # store a new golden screen for NAME

Test-suite ROMs draw their verdict on screen (ticks or crosses). Each
scenario below runs a ROM, optionally with scripted key presses, and compares
the final screen with tests/golden/<scenario>.txt. Only save a golden file
after checking the screen by eye.
"""

import argparse
import random
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from chip8.cpu import CPU, Chip8Error   # noqa: E402
from chip8.runner import run, run_frame  # noqa: E402
from chip8.variant import install_variant  # noqa: E402

ROM_DIR = ROOT / "roms"
GAME_DIR = ROM_DIR / "games"
GOLDEN_DIR = ROOT / "tests" / "golden"
SUITE_URL = "https://github.com/Timendus/chip8-test-suite/raw/main/bin/"


@dataclass
class Scenario:
    name: str                 # also the golden file name
    rom: str
    frames: int = 0           # 0 = run until jump-to-self
    preset_1ff: int = 1       # value written to mem[0x1FF] before running
    keys: list = field(default_factory=list)  # [(frames, [keys held]), ...]


SCENARIOS = [
    Scenario("2-ibm-logo.ch8", "2-ibm-logo.ch8"),
    Scenario("3-corax+.ch8", "3-corax+.ch8"),
    Scenario("4-flags.ch8", "4-flags.ch8"),
    # mem[0x1FF]=1 makes the quirks ROM pick CHIP-8 directly; needs display wait.
    Scenario("5-quirks.ch8", "5-quirks.ch8", frames=1200),
    # The keypad ROM also reads mem[0x1FF]: 1 = EX9E, 2 = EXA1, 3 = FX0A test.
    Scenario("6-keypad-ex9e.ch8", "6-keypad.ch8", preset_1ff=1,
             keys=[(60, []), (30, [0x5, 0xC])]),        # 5 and C highlighted
    Scenario("6-keypad-exa1.ch8", "6-keypad.ch8", preset_1ff=2,
             keys=[(60, [0x7])]),                       # all but 7 highlighted
    Scenario("6-keypad-fx0a.ch8", "6-keypad.ch8", preset_1ff=3,
             keys=[(60, []), (40, [0xB]), (40, [])]),   # press, hold, release
]

# Game -> a key that should change what happens on screen.
GAME_INPUT_CHECKS = {
    "br8kout.ch8": 0x9, "down8.ch8": 0x5, "slipperyslope.ch8": 0x9,
    "snek.ch8": 0x8, "flightrunner.ch8": 0x9, "superpong.ch8": 0x6,
    "mastermind.ch8": 0x9, "RPS.ch8": 0x1, "whack8xy8.ch8": 0x9,
}


def download_missing():
    ROM_DIR.mkdir(exist_ok=True)
    for name in sorted({s.rom for s in SCENARIOS}):
        path = ROM_DIR / name
        if not path.exists():
            print(f"downloading {name}")
            urllib.request.urlretrieve(SUITE_URL + name, path)


def screen_text(cpu):
    return cpu.display.render(on="#", off=".", border=False)


def run_scenario(sc):
    """Run one scenario. Returns (cpu, message) or raises Chip8Error."""
    cpu = CPU()
    cpu.load_rom((ROM_DIR / sc.rom).read_bytes())
    cpu.memory[0x1FF] = sc.preset_1ff
    if sc.keys:
        for frames, held in sc.keys:
            cpu.keys = [k in held for k in range(16)]
            for _ in range(frames):
                run_frame(cpu, 11, display_wait=True)
        return cpu, "scripted keys done"
    if sc.frames:
        for _ in range(sc.frames):
            run_frame(cpu, 11, display_wait=True)
        return cpu, f"ran {sc.frames} frames"
    result = run(cpu, max_cycles=200_000)
    if not result.halted:
        raise Chip8Error(result.message)
    return cpu, result.message


def check_scenario(sc, save):
    print(f"=== {sc.name} ===")
    if not (ROM_DIR / sc.rom).exists():
        print("  missing ROM (use --download)")
        return False
    try:
        cpu, message = run_scenario(sc)
    except Chip8Error as err:
        print(f"  ERROR: {err}")
        return False
    screen = screen_text(cpu)
    print(screen)
    print(f"  {message}")

    golden = GOLDEN_DIR / (sc.name + ".txt")
    if save:
        GOLDEN_DIR.mkdir(exist_ok=True)
        golden.write_text(screen + "\n", encoding="utf-8")
        print(f"  saved golden screen to {golden.relative_to(ROOT)}")
        return True
    if golden.exists():
        ok = golden.read_text(encoding="utf-8").rstrip("\n") == screen
        print("  golden match: " + ("PASS" if ok else "FAIL"))
        return ok
    print("  no golden file yet - check the screen by eye")
    return True


def play(rom, frames, seed, held_key=None):
    """Run a game headless with seeded random input, or pulse one key
    (10 frames down, 10 up) so FX0A-style "press and release" menus advance."""
    rng = random.Random(seed)
    cpu = install_variant(CPU(random_byte=lambda: rng.randrange(256)))
    cpu.load_rom(rom)
    for f in range(frames):
        if held_key is not None:
            cpu.keys = [k == held_key and f % 20 < 10 for k in range(16)]
        elif f % 20 == 0:
            cpu.keys = [False] * 16
            cpu.keys[rng.randrange(16)] = rng.random() < 0.7
        run_frame(cpu, 11, display_wait=True)
    return cpu


def check_game(name):
    rom = (GAME_DIR / name).read_bytes()
    try:
        play(rom, 3600, seed=1)                       # 60 s random play
        idle = play(rom, 600, seed=2, held_key=-1)    # no key at all
        pressed = play(rom, 600, seed=2, held_key=GAME_INPUT_CHECKS[name])
    except Chip8Error as err:
        print(f"  {name:18} ERROR: {err}")
        return False
    reacts = idle.display.pixels != pressed.display.pixels
    print(f"  {name:18} 60 s random play OK; reacts to key "
          f"{GAME_INPUT_CHECKS[name]:X}: {'yes' if reacts else 'NO'}")
    return reacts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*", help="scenario names (default: all)")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--save", action="store_true",
                        help="save the resulting screens as golden files")
    parser.add_argument("--games", action="store_true",
                        help="also smoke-test every game in roms/games/")
    args = parser.parse_args()

    if args.download:
        download_missing()
    chosen = [s for s in SCENARIOS if not args.names or s.name in args.names]
    results = {s.name: check_scenario(s, args.save) for s in chosen}
    if args.games:
        print("=== games ===")
        for name in GAME_INPUT_CHECKS:
            results[name] = check_game(name)

    print("\nSummary:")
    for name, ok in results.items():
        print(f"  {'OK  ' if ok else 'FAIL'} {name}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())

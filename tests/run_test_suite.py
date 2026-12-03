"""Run ROMs from Timendus/chip8-test-suite and show/verify the final screen.

    py tests/run_test_suite.py              # run all, compare with golden files
    py tests/run_test_suite.py --download   # fetch missing ROMs first
    py tests/run_test_suite.py --save 2-ibm-logo.ch8   # store a new golden screen

The test ROMs draw their verdict on screen (IBM shows a logo; corax+ and flags
show a tick or cross per test). This script runs each ROM until its final
jump-to-self loop, prints the screen, and, if tests/golden/<rom>.txt exists,
checks the screen matches it exactly. Only save a golden file after you have
checked the screen by eye.
"""

import argparse
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from chip8.cpu import CPU, Chip8Error  # noqa: E402
from chip8.runner import run           # noqa: E402

ROM_DIR = ROOT / "roms"
GOLDEN_DIR = ROOT / "tests" / "golden"
SUITE_URL = "https://github.com/Timendus/chip8-test-suite/raw/main/bin/"
ROMS = ["2-ibm-logo.ch8", "3-corax+.ch8", "4-flags.ch8"]


def download_missing():
    ROM_DIR.mkdir(exist_ok=True)
    for name in ROMS:
        path = ROM_DIR / name
        if not path.exists():
            print(f"downloading {name}")
            urllib.request.urlretrieve(SUITE_URL + name, path)


def screen_text(cpu):
    return cpu.display.render(on="#", off=".", border=False)


def run_rom(name, save=False):
    """Returns True if the ROM ran and matches its golden screen (if any)."""
    path = ROM_DIR / name
    print(f"=== {name} ===")
    if not path.exists():
        print("  missing (use --download)")
        return False

    cpu = CPU()
    cpu.load_rom(path.read_bytes())
    try:
        result = run(cpu, max_cycles=200_000)
    except Chip8Error as err:
        print(screen_text(cpu))
        print(f"  ERROR: {err}")
        return False

    screen = screen_text(cpu)
    print(screen)
    print(f"  {result.message} ({result.cycles} cycles)")
    if not result.halted:
        return False

    golden = GOLDEN_DIR / (name + ".txt")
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("roms", nargs="*", default=ROMS)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--save", action="store_true",
                        help="save the resulting screens as golden files")
    args = parser.parse_args()

    if args.download:
        download_missing()
    results = {name: run_rom(name, args.save) for name in args.roms}
    print("\nSummary:")
    for name, ok in results.items():
        print(f"  {'OK  ' if ok else 'FAIL'} {name}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())

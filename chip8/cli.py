"""Command line for `py -m chip8` and shared helpers for `py -m chip8.hexrun`.

    py -m chip8 ROM                 window (pygame), 60 FPS
    py -m chip8 ROM --headless      no window: run, then print the screen
"""

import argparse
import os
import sys

from .cpu import CPU, Chip8Error
from .runner import run
from .trace import format_registers
from .variant import install_variant


def use_utf8_output():
    # Windows consoles may default to cp1252, which cannot print the block char.
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


def make_cpu(args):
    """A fresh CPU, with our variant instruction unless --no-variant."""
    cpu = CPU()
    if not args.no_variant:
        install_variant(cpu)
    return cpu


def run_and_show(cpu, args):
    """Run the CPU, print the screen and registers. Returns an exit code."""
    try:
        result = run(cpu, max_cycles=args.cycles, trace=args.trace,
                     stop_on_self_jump=not args.no_halt,
                     instructions_per_frame=getattr(args, "ipf", None) or 11)
    except Chip8Error as err:
        print(cpu.display.render())
        print(format_registers(cpu))
        print(f"ERROR: {err}")
        return 1
    print(cpu.display.render())
    print(format_registers(cpu))
    print(f"{result.message} ({result.cycles} cycles)")
    return 0


def add_run_options(parser):
    parser.add_argument("--trace", action="store_true",
                        help="print PC, opcode, fields and registers every step")
    parser.add_argument("--cycles", type=int, default=100_000,
                        help="maximum number of instructions to run")
    parser.add_argument("--no-halt", action="store_true",
                        help="do not stop at a jump-to-self loop")
    parser.add_argument("--no-variant", action="store_true",
                        help="do not install the Team A extra instruction 8XY8")


def run_window(args):
    from . import config
    from .console import Console  # imported here so --headless needs no pygame

    with open(args.rom, "rb") as f:
        rom = f.read()
    console = Console(
        rom, os.path.basename(args.rom),
        instructions_per_frame=args.ipf or config.INSTRUCTIONS_PER_FRAME,
        display_wait=not args.no_display_wait and config.DISPLAY_WAIT,
        variant=not args.no_variant, sound=not args.mute, trace=args.trace)
    console.run()
    return 1 if console.error else 0


def main(argv=None):
    use_utf8_output()
    parser = argparse.ArgumentParser(prog="chip8", description="CHIP-8 emulator")
    parser.add_argument("rom", help="path to a .ch8 ROM")
    parser.add_argument("--headless", action="store_true",
                        help="no window: run in the terminal and print the final screen")
    parser.add_argument("--ipf", type=int, default=None,
                        help="instructions per frame (default from config.py)")
    parser.add_argument("--no-display-wait", action="store_true",
                        help="let DXYN run mid-frame (faster, less authentic)")
    parser.add_argument("--mute", action="store_true", help="no sound")
    add_run_options(parser)
    args = parser.parse_args(argv)

    if not args.headless:
        return run_window(args)
    cpu = make_cpu(args)
    cpu.load_rom_file(args.rom)
    return run_and_show(cpu, args)


if __name__ == "__main__":
    sys.exit(main())

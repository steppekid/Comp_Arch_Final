"""Command-line helpers shared by `py -m chip8` and `py -m chip8.hexrun`."""

import argparse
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
                     stop_on_self_jump=not args.no_halt)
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


def main(argv=None):
    use_utf8_output()
    parser = argparse.ArgumentParser(prog="chip8", description="CHIP-8 emulator")
    parser.add_argument("rom", help="path to a .ch8 ROM")
    add_run_options(parser)
    args = parser.parse_args(argv)

    cpu = make_cpu(args)
    cpu.load_rom_file(args.rom)
    return run_and_show(cpu, args)


if __name__ == "__main__":
    sys.exit(main())

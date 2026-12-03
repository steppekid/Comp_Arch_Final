"""Run a small hand-written program given as hex words.

    py -m chip8.hexrun "00E0 A082 6008 6104 D015 120A"
    py -m chip8.hexrun --file examples/draw_a.hex --trace

Format: 4-hex-digit words separated by spaces, commas or newlines.
Everything after '#' on a line is a comment.
"""

import argparse
import sys

from .cli import add_run_options, run_and_show, use_utf8_output
from .cpu import CPU


def parse_hex_program(text):
    """Turn "00E0 A082 ..." into the bytes b'\\x00\\xE0\\xA0\\x82...'."""
    data = bytearray()
    for line_no, line in enumerate(text.splitlines(), start=1):
        code = line.split("#", 1)[0].replace(",", " ")
        for word in code.split():
            if len(word) != 4:
                raise ValueError(f"line {line_no}: '{word}' is not a 4-digit hex word")
            value = int(word, 16)  # raises ValueError on non-hex
            data.append(value >> 8)
            data.append(value & 0xFF)
    return bytes(data)


def main(argv=None):
    use_utf8_output()
    parser = argparse.ArgumentParser(prog="chip8.hexrun",
                                     description="Run a hex-word CHIP-8 program")
    parser.add_argument("program", nargs="?", help='hex words, e.g. "6005 7001"')
    parser.add_argument("--file", help="read the hex words from a file")
    add_run_options(parser)
    args = parser.parse_args(argv)

    if args.file:
        with open(args.file, encoding="utf-8") as f:
            text = f.read()
    elif args.program:
        text = args.program
    else:
        parser.error("give a program string or --file")

    cpu = CPU()
    cpu.load_rom(parse_hex_program(text))
    return run_and_show(cpu, args)


if __name__ == "__main__":
    sys.exit(main())

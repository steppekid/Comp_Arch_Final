"""A small two-pass CHIP-8 assembler (classic Cowgod mnemonics + our MUL).

    py -m chip8.asm programs/whack8xy8.asm roms/games/whack8xy8.ch8

Syntax, one instruction per line:
    label:                  ; a label is the address of the next line
    LD V3, 0x10             ; ';' starts a comment
    db 0xFF, 0x81, 0b1010   ; raw data bytes

Numbers: decimal, 0x.. hex or 0b.. binary. Labels can be used wherever an
address or byte is expected. Mnemonics are case-insensitive.

Pass 1 walks the program to learn each label's address (every instruction
is 2 bytes, `db` is one byte per value). Pass 2 encodes each line.
"""

import re
import sys

PROGRAM_START = 0x200


class AsmError(Exception):
    pass


REGISTER = re.compile(r"^V([0-9A-F])$", re.IGNORECASE)
SPECIAL = {"I", "DT", "ST", "K", "F", "B", "[I]"}

# 8XY_ register-register ALU operations: mnemonic -> last hex digit
ALU = {"OR": 0x1, "AND": 0x2, "XOR": 0x3, "SUB": 0x5, "SHR": 0x6,
       "SUBN": 0x7, "SHL": 0xE, "MUL": 0x8}   # MUL = Team A variant 8XY8


def parse_number(text, labels, line_no):
    t = text.strip()
    try:
        if t.lower().startswith("0x"):
            return int(t, 16)
        if t.lower().startswith("0b"):
            return int(t, 2)
        return int(t, 10)
    except ValueError:
        pass
    if labels is None:          # pass 1: value not needed yet
        return 0
    if t not in labels:
        raise AsmError(f"line {line_no}: unknown label or number '{t}'")
    return labels[t]


def kind(operand):
    """'V' for a register, the name for I/DT/ST/K/F/B/[I], else 'N' (number/label)."""
    if REGISTER.match(operand):
        return "V"
    if operand.upper() in SPECIAL:
        return operand.upper()
    return "N"


def split_lines(text):
    """Yield (line_no, label_or_None, mnemonic_or_None, [operands])."""
    for line_no, raw in enumerate(text.splitlines(), start=1):
        line = raw.split(";", 1)[0].strip()
        label = None
        if ":" in line:
            label, line = line.split(":", 1)
            label, line = label.strip(), line.strip()
            if not re.match(r"^[A-Za-z_]\w*$", label):
                raise AsmError(f"line {line_no}: bad label name '{label}'")
        if not line:
            yield line_no, label, None, []
            continue
        parts = line.split(None, 1)
        mnemonic = parts[0].upper()
        operands = [o.strip() for o in parts[1].split(",")] if len(parts) > 1 else []
        yield line_no, label, mnemonic, operands


def encode(mnemonic, ops, labels, line_no):
    """Return the 16-bit opcode for one instruction."""
    k = tuple(kind(o) for o in ops)

    def reg(i):
        return int(REGISTER.match(ops[i]).group(1), 16)

    def num(i, limit):
        value = parse_number(ops[i], labels, line_no)
        if labels is not None and not 0 <= value <= limit:
            raise AsmError(f"line {line_no}: {ops[i]} = {value} does not fit (max {limit:#x})")
        return value

    m = mnemonic
    if m == "CLS" and k == ():
        return 0x00E0
    if m == "RET" and k == ():
        return 0x00EE
    if m == "JP" and k == ("N",):
        return 0x1000 | num(0, 0xFFF)
    if m == "JP" and k == ("V", "N") and reg(0) == 0:
        return 0xB000 | num(1, 0xFFF)
    if m == "CALL" and k == ("N",):
        return 0x2000 | num(0, 0xFFF)
    if m in ("SE", "SNE") and k == ("V", "N"):
        return (0x3000 if m == "SE" else 0x4000) | reg(0) << 8 | num(1, 0xFF)
    if m in ("SE", "SNE") and k == ("V", "V"):
        return (0x5000 if m == "SE" else 0x9000) | reg(0) << 8 | reg(1) << 4
    if m == "LD":
        if k == ("V", "N"):
            return 0x6000 | reg(0) << 8 | num(1, 0xFF)
        if k == ("V", "V"):
            return 0x8000 | reg(0) << 8 | reg(1) << 4
        if k == ("I", "N"):
            return 0xA000 | num(1, 0xFFF)
        if k == ("V", "DT"):
            return 0xF007 | reg(0) << 8
        if k == ("V", "K"):
            return 0xF00A | reg(0) << 8
        if k == ("DT", "V"):
            return 0xF015 | reg(1) << 8
        if k == ("ST", "V"):
            return 0xF018 | reg(1) << 8
        if k == ("F", "V"):
            return 0xF029 | reg(1) << 8
        if k == ("B", "V"):
            return 0xF033 | reg(1) << 8
        if k == ("[I]", "V"):
            return 0xF055 | reg(1) << 8
        if k == ("V", "[I]"):
            return 0xF065 | reg(0) << 8
    if m == "ADD":
        if k == ("V", "N"):
            return 0x7000 | reg(0) << 8 | num(1, 0xFF)
        if k == ("V", "V"):
            return 0x8004 | reg(0) << 8 | reg(1) << 4
        if k == ("I", "V"):
            return 0xF01E | reg(1) << 8
    if m in ALU and k == ("V", "V"):
        return 0x8000 | reg(0) << 8 | reg(1) << 4 | ALU[m]
    if m == "RND" and k == ("V", "N"):
        return 0xC000 | reg(0) << 8 | num(1, 0xFF)
    if m == "DRW" and k == ("V", "V", "N"):
        return 0xD000 | reg(0) << 8 | reg(1) << 4 | num(2, 0xF)
    if m == "SKP" and k == ("V",):
        return 0xE09E | reg(0) << 8
    if m == "SKNP" and k == ("V",):
        return 0xE0A1 | reg(0) << 8
    raise AsmError(f"line {line_no}: cannot encode '{mnemonic} {', '.join(ops)}'")


def assemble(text, origin=PROGRAM_START):
    """Assemble source text into ROM bytes."""
    lines = list(split_lines(text))

    # Pass 1: addresses of labels.
    labels, address = {}, origin
    for line_no, label, mnemonic, ops in lines:
        if label:
            if label in labels:
                raise AsmError(f"line {line_no}: label '{label}' defined twice")
            labels[label] = address
        if mnemonic == "DB":
            address += len(ops)
        elif mnemonic:
            encode(mnemonic, ops, None, line_no)   # catches syntax errors early
            address += 2

    # Pass 2: emit bytes.
    out = bytearray()
    for line_no, _, mnemonic, ops in lines:
        if mnemonic == "DB":
            for op in ops:
                value = parse_number(op, labels, line_no)
                if not 0 <= value <= 0xFF:
                    raise AsmError(f"line {line_no}: db value {op} is not a byte")
                out.append(value)
        elif mnemonic:
            word = encode(mnemonic, ops, labels, line_no)
            out += bytes([word >> 8, word & 0xFF])
    return bytes(out)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: py -m chip8.asm SOURCE.asm OUTPUT.ch8")
        return 2
    with open(argv[0], encoding="utf-8") as f:
        rom = assemble(f.read())
    with open(argv[1], "wb") as f:
        f.write(rom)
    print(f"wrote {argv[1]} ({len(rom)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

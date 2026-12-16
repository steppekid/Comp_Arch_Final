"""How the performance model sees each CHIP-8 instruction.

For every opcode this module answers four questions:
  * group()      which instruction class: arithmetic/logic, data transfer, control
  * cycles()     how many clock cycles it costs in the multi-cycle model
  * reads()      which V registers it reads   (for pipeline hazards)
  * loads_from_memory()  which V registers it fills from memory (the "LW")

The cost table comes from the project brief; values the brief does not list
are marked ASSUMPTION and explained in the report.
"""

from chip8 import config

ARITH = "arithmetic/logic"
DATA = "data transfer"
CONTROL = "control"
GROUPS = (ARITH, DATA, CONTROL)


def name(op):
    """Pattern name such as '8XY4' or 'DXYN' for an opcode."""
    top = op >> 12
    if op == 0x00E0:
        return "00E0"
    if op == 0x00EE:
        return "00EE"
    if top == 0x0:
        return "0NNN"
    if top in (0x1, 0x2, 0xA, 0xB):
        return f"{top:X}NNN"
    if top in (0x3, 0x4, 0x6, 0x7, 0xC):
        return f"{top:X}XNN"
    if top in (0x5, 0x9):
        return f"{top:X}XY0"
    if top == 0x8:
        return f"8XY{op & 0xF:X}"
    if top == 0xD:
        return "DXYN"
    return f"{top:X}X{op & 0xFF:02X}"   # EX9E, EXA1, FX07, ... FX65


# Pattern -> group. Every pattern our CPU executes is listed.
GROUP_OF = {
    # arithmetic / logic: compute a new value in the ALU
    "7XNN": ARITH, "8XY1": ARITH, "8XY2": ARITH, "8XY3": ARITH, "8XY4": ARITH,
    "8XY5": ARITH, "8XY6": ARITH, "8XY7": ARITH, "8XYE": ARITH,
    "8XY8": ARITH,          # Team A variant: multiply
    "CXNN": ARITH,          # ASSUMPTION: random AND mask is an ALU operation
    "FX1E": ARITH,          # ASSUMPTION: I += VX is an add
    # data transfer: move a value between registers, memory, timers, screen
    "6XNN": DATA, "8XY0": DATA, "ANNN": DATA, "FX07": DATA, "FX15": DATA,
    "FX18": DATA, "FX29": DATA, "FX33": DATA, "FX55": DATA, "FX65": DATA,
    "DXYN": DATA,           # reads N sprite bytes from memory
    "00E0": DATA,           # writes the whole frame buffer
    "FX0A": DATA,           # moves a key value into VX
    # control: change which instruction runs next
    "00EE": CONTROL, "0NNN": CONTROL, "1NNN": CONTROL, "2NNN": CONTROL,
    "BNNN": CONTROL, "3XNN": CONTROL, "4XNN": CONTROL, "5XY0": CONTROL,
    "9XY0": CONTROL, "EX9E": CONTROL, "EXA1": CONTROL,
}

JUMPS = {"1NNN", "BNNN", "0NNN"}
SKIPS = {"3XNN", "4XNN", "5XY0", "9XY0", "EX9E", "EXA1"}
CALL_RETURN = {"2NNN", "00EE"}


def group(op):
    return GROUP_OF[name(op)]


def cycles(op, cost_per_row=config.DXYN_COST_PER_ROW):
    """Clock cycles in the multi-cycle model (project brief table)."""
    n = name(op)
    x = (op >> 8) & 0xF
    if n in JUMPS or n in SKIPS:
        return 2
    if n in CALL_RETURN:
        return 3
    if n in ("FX55", "FX65"):
        return 1 + (x + 1)          # 1 + bytes accessed (V0..VX)
    if n == "FX33":
        return 1 + 3                # 1 + three BCD bytes written
    if n == "DXYN":
        return 1 + cost_per_row * (op & 0xF)
    return 1                        # ALU ops; ASSUMPTION: other data moves too


def reads(op):
    """Set of V registers the instruction reads."""
    n = name(op)
    x, y = (op >> 8) & 0xF, (op >> 4) & 0xF
    if n in ("3XNN", "4XNN", "7XNN", "EX9E", "EXA1",
             "FX15", "FX18", "FX1E", "FX29", "FX33"):
        return {x}
    if n in ("5XY0", "9XY0", "DXYN") or n in (
            "8XY1", "8XY2", "8XY3", "8XY4", "8XY5", "8XY7", "8XY8"):
        return {x, y}
    if n in ("8XY0", "8XY6", "8XYE"):
        return {y}                  # our shifts read VY (original CHIP-8)
    if n == "BNNN":
        return {0}
    if n == "FX55":
        return set(range(x + 1))
    return set()


def loads_from_memory(op):
    """Registers filled from memory: only FX65 is a real "load word"."""
    if name(op) == "FX65":
        return set(range(((op >> 8) & 0xF) + 1))
    return set()


def is_jump_or_skip(op):
    """Control instructions whose 'taken' case costs a pipeline flush."""
    n = name(op)
    return n in JUMPS or n in SKIPS or n in CALL_RETURN

"""CHIP-8 CPU: machine state and the fetch -> decode -> execute cycle."""

import random
from dataclasses import dataclass

from .display import Display
from .font import FONT, FONT_START

MEMORY_SIZE = 4096
PROGRAM_START = 0x200
STACK_DEPTH = 16
NUM_REGISTERS = 16
NUM_KEYS = 16
MAX_ROM_SIZE = MEMORY_SIZE - PROGRAM_START  # 3584 bytes


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------

class Chip8Error(Exception):
    """Base class for every error the emulator raises on purpose."""


class UnknownOpcodeError(Chip8Error):
    def __init__(self, address, opcode):
        super().__init__(f"Unknown opcode 0x{opcode:04X} at PC=0x{address:04X}")
        self.address = address
        self.opcode = opcode


class RomTooLargeError(Chip8Error):
    pass


# --------------------------------------------------------------------------
# Decoding
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Instruction:
    """One decoded instruction. `address` is where it was fetched from."""
    address: int
    opcode: int
    x: int
    y: int
    n: int
    nn: int
    nnn: int


def decode(opcode, address=0):
    """Split a 16-bit opcode into its fields with shifts and masks."""
    return Instruction(
        address=address,
        opcode=opcode,
        x=(opcode >> 8) & 0x0F,
        y=(opcode >> 4) & 0x0F,
        n=opcode & 0x000F,
        nn=opcode & 0x00FF,
        nnn=opcode & 0x0FFF,
    )


# --------------------------------------------------------------------------
# The CPU
# --------------------------------------------------------------------------

class CPU:
    def __init__(self, random_byte=None):
        # --- memory ---
        self.memory = bytearray(MEMORY_SIZE)
        self.memory[FONT_START:FONT_START + len(FONT)] = FONT
        self.memory[0x1FF] = 1  # makes Timendus quirks ROM auto-pick CHIP-8 mode

        # --- registers ---
        # bytearray only accepts 0..255, so a forgotten "& 0xFF" crashes
        # loudly instead of silently storing a too-big value.
        self.v = bytearray(NUM_REGISTERS)  # V0..VF
        self.i = 0                         # index register (16-bit)
        self.pc = PROGRAM_START            # program counter
        self.stack = [0] * STACK_DEPTH     # return addresses
        self.sp = 0                        # number of entries on the stack

        # --- timers (decremented at 60 Hz by the runner) ---
        self.delay_timer = 0
        self.sound_timer = 0

        # --- I/O ---
        self.display = Display()
        self.keys = [False] * NUM_KEYS  # True = key currently held down

        # Random source is injectable so tests can make CXNN predictable.
        self.random_byte = random_byte or (lambda: random.randint(0, 0xFF))

        # First hex digit of the opcode -> handler.
        # Opcode handlers are added in the next step.
        self.dispatch = {}

    # ---------------- loading ----------------

    def load_rom(self, data):
        """Copy ROM bytes into memory starting at 0x200."""
        if len(data) > MAX_ROM_SIZE:
            raise RomTooLargeError(
                f"ROM is {len(data)} bytes; maximum is {MAX_ROM_SIZE}")
        self.memory[PROGRAM_START:PROGRAM_START + len(data)] = data

    def load_rom_file(self, path):
        with open(path, "rb") as f:
            self.load_rom(f.read())

    # ---------------- the cycle ----------------

    def fetch(self):
        """Read the 2-byte big-endian opcode at PC, then advance PC by 2.

        Returns (opcode, address_it_came_from).
        """
        address = self.pc
        high = self.memory[address & 0xFFF]
        low = self.memory[(address + 1) & 0xFFF]
        self.pc = (self.pc + 2) & 0xFFFF
        return (high << 8) | low, address

    def execute(self, ins):
        """Run one decoded instruction."""
        handler = self.dispatch.get(ins.opcode >> 12)
        if handler is None:
            raise UnknownOpcodeError(ins.address, ins.opcode)
        handler(ins)

    def step(self):
        """One full fetch -> decode -> execute cycle. Returns the instruction."""
        opcode, address = self.fetch()
        ins = decode(opcode, address)
        self.execute(ins)
        return ins

    def tick_timers(self):
        """Count both timers down by one (call this 60 times per second)."""
        if self.delay_timer > 0:
            self.delay_timer -= 1
        if self.sound_timer > 0:
            self.sound_timer -= 1

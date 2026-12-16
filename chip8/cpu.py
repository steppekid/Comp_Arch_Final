"""CHIP-8 CPU: machine state and the fetch -> decode -> execute cycle."""

import random
from dataclasses import dataclass

from .display import Display, WIDTH, HEIGHT
from .font import FONT, FONT_START, FONT_CHAR_SIZE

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


class StackOverflowError(Chip8Error):
    pass


class StackUnderflowError(Chip8Error):
    pass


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


@dataclass(frozen=True)
class ExtraInstruction:
    """A user-registered instruction (for the course 'variant' opcode)."""
    name: str
    mask: int
    match: int
    handler: object  # callable(cpu, instruction)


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

        # --- timers (decremented at 60 Hz by the frame loop) ---
        self.delay_timer = 0
        self.sound_timer = 0

        # --- I/O ---
        self.display = Display()
        self.keys = [False] * NUM_KEYS  # True = key currently held down
        self.key_wait_pressed = None    # FX0A: key seen going down, waiting for release

        # Random source is injectable so tests can make CXNN predictable.
        self.random_byte = random_byte or (lambda: random.randint(0, 0xFF))

        # Optional observer for Week 3: called as observer(kind, address)
        # with kind "fetch", "read" or "write" for every memory access.
        self.memory_observer = None

        # Variant / extra instructions, checked before the built-in table.
        self.extra_instructions = []

        # First hex digit of the opcode -> handler.
        self.dispatch = {
            0x0: self._group_0,
            0x1: self._op_1nnn_jump,
            0x2: self._op_2nnn_call,
            0x3: self._op_3xnn_skip_eq,
            0x4: self._op_4xnn_skip_ne,
            0x5: self._op_5xy0_skip_eq_reg,
            0x6: self._op_6xnn_set,
            0x7: self._op_7xnn_add,
            0x8: self._group_8,
            0x9: self._op_9xy0_skip_ne_reg,
            0xA: self._op_annn_set_i,
            0xB: self._op_bnnn_jump_v0,
            0xC: self._op_cxnn_random,
            0xD: self._op_dxyn_draw,
            0xE: self._group_e,
            0xF: self._group_f,
        }
        # Last hex digit -> handler, for the 8XY_ arithmetic/logic group.
        self.dispatch_8 = {
            0x0: self._op_8xy0_copy,
            0x1: self._op_8xy1_or,
            0x2: self._op_8xy2_and,
            0x3: self._op_8xy3_xor,
            0x4: self._op_8xy4_add,
            0x5: self._op_8xy5_sub,
            0x6: self._op_8xy6_shr,
            0x7: self._op_8xy7_subn,
            0xE: self._op_8xye_shl,
        }
        # Last byte -> handler, for the EX__ and FX__ groups.
        self.dispatch_e = {
            0x9E: self._op_ex9e_skip_key,
            0xA1: self._op_exa1_skip_not_key,
        }
        self.dispatch_f = {
            0x07: self._op_fx07_get_delay,
            0x0A: self._op_fx0a_wait_key,
            0x15: self._op_fx15_set_delay,
            0x18: self._op_fx18_set_sound,
            0x1E: self._op_fx1e_add_i,
            0x29: self._op_fx29_font,
            0x33: self._op_fx33_bcd,
            0x55: self._op_fx55_store,
            0x65: self._op_fx65_load,
        }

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

    # ---------------- extension hook ----------------

    def register_instruction(self, name, mask, match, handler):
        """Add an extra instruction.

        An opcode is handled by `handler(cpu, ins)` when
        (opcode & mask) == match. Example for a made-up "FX75":
            cpu.register_instruction("FX75", 0xF0FF, 0xF075, my_handler)
        Extras are checked FIRST, so they may also override a built-in.
        """
        if match & ~mask & 0xFFFF:
            raise ValueError("match has bits set outside of mask")
        self.extra_instructions.append(
            ExtraInstruction(name, mask & 0xFFFF, match & 0xFFFF, handler))

    # ---------------- memory access ----------------
    # Every data access goes through these two methods so it is masked to
    # 12 bits in one place and can be traced for the cache simulator.

    def read_byte(self, address):
        address &= 0xFFF
        if self.memory_observer:
            self.memory_observer("read", address)
        return self.memory[address]

    def write_byte(self, address, value):
        address &= 0xFFF
        if self.memory_observer:
            self.memory_observer("write", address)
        self.memory[address] = value & 0xFF

    # ---------------- the cycle ----------------

    def fetch(self):
        """Read the 2-byte big-endian opcode at PC, then advance PC by 2.

        Returns (opcode, address_it_came_from).
        """
        address = self.pc
        high_addr = address & 0xFFF
        low_addr = (address + 1) & 0xFFF
        if self.memory_observer:
            self.memory_observer("fetch", high_addr)
            self.memory_observer("fetch", low_addr)
        high = self.memory[high_addr]
        low = self.memory[low_addr]
        self.pc = (self.pc + 2) & 0xFFFF
        return (high << 8) | low, address

    def execute(self, ins):
        """Run one decoded instruction."""
        for extra in self.extra_instructions:
            if ins.opcode & extra.mask == extra.match:
                extra.handler(self, ins)
                return
        self.dispatch[ins.opcode >> 12](ins)  # all 16 first digits are covered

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

    @property
    def waiting_for_key(self):
        """True while the next instruction is an FX0A that is still waiting."""
        hi = self.memory[self.pc & 0xFFF]
        lo = self.memory[(self.pc + 1) & 0xFFF]
        return (hi & 0xF0) == 0xF0 and lo == 0x0A

    def skip_next(self):
        """Skip the next instruction by moving PC forward 2 more bytes."""
        self.pc = (self.pc + 2) & 0xFFFF

    # ---------------- group decoders ----------------

    def _group_0(self, ins):
        """00E0 clear, 00EE return; any other 0NNN is ignored."""
        if ins.opcode == 0x00E0:
            self.display.clear()
        elif ins.opcode == 0x00EE:
            self._op_00ee_return(ins)
        # else: 0NNN (machine-code call on the original hardware) -> ignore

    def _group_8(self, ins):
        handler = self.dispatch_8.get(ins.n)
        if handler is None:
            raise UnknownOpcodeError(ins.address, ins.opcode)
        handler(ins)

    def _group_e(self, ins):
        handler = self.dispatch_e.get(ins.nn)
        if handler is None:
            raise UnknownOpcodeError(ins.address, ins.opcode)
        handler(ins)

    def _group_f(self, ins):
        handler = self.dispatch_f.get(ins.nn)
        if handler is None:
            raise UnknownOpcodeError(ins.address, ins.opcode)
        handler(ins)

    # ---------------- flow control ----------------

    def _op_00ee_return(self, ins):
        if self.sp == 0:
            raise StackUnderflowError(
                f"00EE (return) with empty stack at PC=0x{ins.address:04X}")
        self.sp -= 1
        self.pc = self.stack[self.sp]

    def _op_1nnn_jump(self, ins):
        self.pc = ins.nnn & 0xFFF

    def _op_2nnn_call(self, ins):
        if self.sp == STACK_DEPTH:
            raise StackOverflowError(
                f"2NNN (call) with full stack ({STACK_DEPTH} entries) "
                f"at PC=0x{ins.address:04X}")
        self.stack[self.sp] = self.pc  # PC already points past the call
        self.sp += 1
        self.pc = ins.nnn & 0xFFF

    def _op_3xnn_skip_eq(self, ins):
        if self.v[ins.x] == ins.nn:
            self.skip_next()

    def _op_4xnn_skip_ne(self, ins):
        if self.v[ins.x] != ins.nn:
            self.skip_next()

    def _op_5xy0_skip_eq_reg(self, ins):
        if ins.n != 0:
            raise UnknownOpcodeError(ins.address, ins.opcode)
        if self.v[ins.x] == self.v[ins.y]:
            self.skip_next()

    def _op_9xy0_skip_ne_reg(self, ins):
        if ins.n != 0:
            raise UnknownOpcodeError(ins.address, ins.opcode)
        if self.v[ins.x] != self.v[ins.y]:
            self.skip_next()

    def _op_bnnn_jump_v0(self, ins):
        self.pc = (ins.nnn + self.v[0]) & 0xFFF

    # ---------------- registers / arithmetic ----------------

    def _op_6xnn_set(self, ins):
        self.v[ins.x] = ins.nn

    def _op_7xnn_add(self, ins):
        # No carry flag: VF is left untouched.
        self.v[ins.x] = (self.v[ins.x] + ins.nn) & 0xFF

    def _op_8xy0_copy(self, ins):
        self.v[ins.x] = self.v[ins.y]

    # For 8XY1..8XYE: read the ORIGINAL values first, write VX, then VF
    # last, so VF ends up holding the flag even when X is F.

    def _op_8xy1_or(self, ins):
        self.v[ins.x] = self.v[ins.x] | self.v[ins.y]
        self.v[0xF] = 0

    def _op_8xy2_and(self, ins):
        self.v[ins.x] = self.v[ins.x] & self.v[ins.y]
        self.v[0xF] = 0

    def _op_8xy3_xor(self, ins):
        self.v[ins.x] = self.v[ins.x] ^ self.v[ins.y]
        self.v[0xF] = 0

    def _op_8xy4_add(self, ins):
        vx, vy = self.v[ins.x], self.v[ins.y]
        total = vx + vy
        self.v[ins.x] = total & 0xFF
        self.v[0xF] = 1 if total > 0xFF else 0

    def _op_8xy5_sub(self, ins):
        vx, vy = self.v[ins.x], self.v[ins.y]
        self.v[ins.x] = (vx - vy) & 0xFF
        self.v[0xF] = 1 if vx >= vy else 0  # 1 = no borrow

    def _op_8xy6_shr(self, ins):
        vy = self.v[ins.y]
        self.v[ins.x] = (vy >> 1) & 0xFF
        self.v[0xF] = vy & 0x1

    def _op_8xy7_subn(self, ins):
        vx, vy = self.v[ins.x], self.v[ins.y]
        self.v[ins.x] = (vy - vx) & 0xFF
        self.v[0xF] = 1 if vy >= vx else 0  # 1 = no borrow

    def _op_8xye_shl(self, ins):
        vy = self.v[ins.y]
        self.v[ins.x] = (vy << 1) & 0xFF
        self.v[0xF] = (vy >> 7) & 0x1

    def _op_annn_set_i(self, ins):
        self.i = ins.nnn

    def _op_cxnn_random(self, ins):
        self.v[ins.x] = self.random_byte() & ins.nn

    # ---------------- display ----------------

    def _op_dxyn_draw(self, ins):
        """Draw an 8xN sprite from memory[I] at (VX, VY), XOR-ing pixels.

        The start position wraps around the screen; pixels that would fall
        off the right or bottom edge are clipped (not wrapped).
        VF = 1 if any lit pixel was turned off, else 0.
        """
        start_x = self.v[ins.x] % WIDTH
        start_y = self.v[ins.y] % HEIGHT
        collision = 0

        for row in range(ins.n):
            y = start_y + row
            if y >= HEIGHT:
                break  # clip at the bottom
            sprite_byte = self.read_byte(self.i + row)
            for col in range(8):
                x = start_x + col
                if x >= WIDTH:
                    break  # clip at the right
                bit = (sprite_byte >> (7 - col)) & 1  # leftmost pixel = bit 7
                if bit and self.display.flip(x, y):
                    collision = 1

        self.v[0xF] = collision

    # ---------------- keypad ----------------

    def _op_ex9e_skip_key(self, ins):
        if self.keys[self.v[ins.x] & 0xF]:
            self.skip_next()

    def _op_exa1_skip_not_key(self, ins):
        if not self.keys[self.v[ins.x] & 0xF]:
            self.skip_next()

    def _op_fx0a_wait_key(self, ins):
        """Block until a key is pressed AND released, then VX = that key.

        "Blocking" is done by moving PC back 2 so this same instruction runs
        again next cycle; timers and the display keep working meanwhile.
        """
        if self.key_wait_pressed is None:
            for key in range(NUM_KEYS):
                if self.keys[key]:
                    self.key_wait_pressed = key  # saw it go down
                    break
        elif not self.keys[self.key_wait_pressed]:
            self.v[ins.x] = self.key_wait_pressed  # it came back up: done
            self.key_wait_pressed = None
            return
        self.pc = (self.pc - 2) & 0xFFFF  # not done: repeat this instruction

    # ---------------- timers ----------------

    def _op_fx07_get_delay(self, ins):
        self.v[ins.x] = self.delay_timer

    def _op_fx15_set_delay(self, ins):
        self.delay_timer = self.v[ins.x]

    def _op_fx18_set_sound(self, ins):
        self.sound_timer = self.v[ins.x]

    # ---------------- index register / memory ----------------

    def _op_fx1e_add_i(self, ins):
        self.i = (self.i + self.v[ins.x]) & 0xFFFF

    def _op_fx29_font(self, ins):
        self.i = (FONT_START + FONT_CHAR_SIZE * (self.v[ins.x] & 0x0F)) & 0xFFF

    def _op_fx33_bcd(self, ins):
        value = self.v[ins.x]
        self.write_byte(self.i, value // 100)
        self.write_byte(self.i + 1, (value // 10) % 10)
        self.write_byte(self.i + 2, value % 10)

    def _op_fx55_store(self, ins):
        for r in range(ins.x + 1):
            self.write_byte(self.i + r, self.v[r])
        self.i = (self.i + ins.x + 1) & 0xFFFF

    def _op_fx65_load(self, ins):
        for r in range(ins.x + 1):
            self.v[r] = self.read_byte(self.i + r)
        self.i = (self.i + ins.x + 1) & 0xFFFF

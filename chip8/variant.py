"""Our team's variant extra instruction (variant sheet, Team A).

8XY8: multiply.  VX = low byte of VX * VY,  VF = high byte.

8XY8 is unused by standard CHIP-8 (the 8XY_ group only defines
0-7 and E), so adding it cannot clash with any real program.
"""

VARIANT_NAME = "8XY8"
VARIANT_MASK = 0xF00F    # keep first and last hex digit
VARIANT_MATCH = 0x8008   # ... which must be 8 and 8


def op_8xy8_multiply(cpu, ins):
    product = cpu.v[ins.x] * cpu.v[ins.y]      # 0 .. 255*255 = 65025, 16 bits
    cpu.v[ins.x] = product & 0xFF              # low byte
    cpu.v[0xF] = (product >> 8) & 0xFF         # high byte, written last


def install_variant(cpu):
    """Register 8XY8 on a CPU through the generic extension hook."""
    cpu.register_instruction(VARIANT_NAME, VARIANT_MASK, VARIANT_MATCH,
                             op_8xy8_multiply)
    return cpu

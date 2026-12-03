"""Formatting for --trace mode: one line per executed instruction."""


def format_registers(cpu):
    regs = " ".join(f"V{r:X}={cpu.v[r]:02X}" for r in range(16))
    return f"{regs} I={cpu.i:04X}"


def format_trace(cpu, ins):
    """Describe the instruction that just ran plus the register state after it.

    Example:
    PC=0200 OP=00E0 X=0 Y=E N=0 NN=E0 NNN=0E0 | V0=00 ... VF=00 I=0000
    """
    fields = (f"PC={ins.address:04X} OP={ins.opcode:04X} "
              f"X={ins.x:X} Y={ins.y:X} N={ins.n:X} "
              f"NN={ins.nn:02X} NNN={ins.nnn:03X}")
    return f"{fields} | {format_registers(cpu)}"


def print_trace(cpu, ins, out=print):
    out(format_trace(cpu, ins))

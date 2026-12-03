"""Headless run loop shared by the CLI, the hex runner and the test-suite script."""

from dataclasses import dataclass

from .trace import print_trace

# The CPU runs ~700 instructions/second and timers tick at 60 Hz,
# so we tick the timers once every ~12 instructions.
INSTRUCTIONS_PER_TIMER_TICK = 12


@dataclass
class RunResult:
    cycles: int
    halted: bool   # True if the program reached a "jump to itself" loop
    message: str


def is_self_jump(ins):
    """True for `1NNN` where NNN is the instruction's own address.

    Test ROMs end with this endless loop, so we treat it as "program finished".
    """
    return (ins.opcode >> 12) == 0x1 and ins.nnn == ins.address


def run(cpu, max_cycles=100_000, trace=False, stop_on_self_jump=True, out=print):
    """Execute instructions until a self-jump or the cycle limit."""
    for cycle in range(1, max_cycles + 1):
        ins = cpu.step()
        if trace:
            print_trace(cpu, ins, out)
        if cycle % INSTRUCTIONS_PER_TIMER_TICK == 0:
            cpu.tick_timers()
        if stop_on_self_jump and is_self_jump(ins):
            return RunResult(cycle, True,
                             f"halted: jump-to-self at 0x{ins.address:04X}")
    return RunResult(max_cycles, False, f"stopped after {max_cycles} cycles")

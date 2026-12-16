"""Frame-based run loop shared by the window, the CLI and the test scripts.

Time is measured in frames of 1/60 s. In each frame the CPU executes
`instructions_per_frame` instructions, then both timers tick once.
"""

from dataclasses import dataclass

from .trace import print_trace

DEFAULT_INSTRUCTIONS_PER_FRAME = 11


@dataclass
class RunResult:
    cycles: int    # instructions executed
    frames: int
    halted: bool   # True if the program reached a "jump to itself" loop
    message: str


def is_self_jump(ins):
    """True for `1NNN` where NNN is the instruction's own address.

    Test ROMs end with this endless loop, so we treat it as "program finished".
    """
    return (ins.opcode >> 12) == 0x1 and ins.nnn == ins.address


def is_draw(ins):
    return (ins.opcode >> 12) == 0xD


def run_frame(cpu, instructions_per_frame=DEFAULT_INSTRUCTIONS_PER_FRAME,
              display_wait=False, on_step=None):
    """Run one 60 Hz frame and return the list of executed instructions.

    display_wait: the original COSMAC VIP drew sprites only at the start of
    a video frame, so a DXYN ends the frame early (the "display wait" quirk).
    on_step(ins) is called after every instruction (used by trace/analysis);
    if it returns True the frame stops early.
    """
    executed = []
    for _ in range(instructions_per_frame):
        ins = cpu.step()
        executed.append(ins)
        if on_step and on_step(ins):
            break
        if display_wait and is_draw(ins):
            break
    cpu.tick_timers()
    return executed


def run(cpu, max_cycles=100_000, trace=False, stop_on_self_jump=True, out=print,
        instructions_per_frame=DEFAULT_INSTRUCTIONS_PER_FRAME, display_wait=False):
    """Run headless (no window, no real-time pacing) frame after frame."""
    cycles = frames = 0
    halt_at = None

    def on_step(ins):
        nonlocal cycles, halt_at
        cycles += 1
        if trace:
            print_trace(cpu, ins, out)
        if stop_on_self_jump and is_self_jump(ins):
            halt_at = ins.address
            return True
        return cycles >= max_cycles

    while cycles < max_cycles and halt_at is None:
        run_frame(cpu, instructions_per_frame, display_wait, on_step)
        frames += 1
    if halt_at is not None:
        return RunResult(cycles, frames, True,
                         f"halted: jump-to-self at 0x{halt_at:04X}")
    return RunResult(cycles, frames, False, f"stopped after {cycles} cycles")

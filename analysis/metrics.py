"""Instruction mix, CPI / CPU time, and the 5-stage pipeline estimate."""

from collections import Counter
from dataclasses import dataclass

from chip8 import config

from . import isa


@dataclass
class Mix:
    total: int
    by_group: dict        # group -> count
    by_pattern: Counter   # "8XY4" -> count

    def share(self, group):
        return self.by_group[group] / self.total if self.total else 0.0


def instruction_mix(rec):
    by_pattern = Counter(isa.name(op) for op, _ in rec.executed)
    by_group = {g: 0 for g in isa.GROUPS}
    for pattern, count in by_pattern.items():
        by_group[isa.GROUP_OF[pattern]] += count
    return Mix(len(rec.executed), by_group, by_pattern)


@dataclass
class CpiResult:
    instructions: int
    cycles: int
    cycles_by_group: dict
    cpi: float
    clock_hz: float
    cpu_time_s: float

    @property
    def clock_cycle_time_ns(self):
        return 1e9 / self.clock_hz


def cpi(rec, cost_per_row=config.DXYN_COST_PER_ROW, clock_hz=config.CLOCK_HZ):
    """CPI = total cycles / instruction count;
    CPU time = IC x CPI x clock cycle time (= total cycles / clock rate)."""
    cycles_by_group = {g: 0 for g in isa.GROUPS}
    for op, _ in rec.executed:
        cycles_by_group[isa.group(op)] += isa.cycles(op, cost_per_row)
    total = sum(cycles_by_group.values())
    ic = len(rec.executed)
    value = total / ic if ic else 0.0
    return CpiResult(ic, total, cycles_by_group, value, clock_hz,
                     ic * value * (1.0 / clock_hz))


@dataclass
class PipelineResult:
    instructions: int
    fill_cycles: int          # 4: the first instruction needs 5 cycles to finish
    taken_jumps: int          # 1NNN / BNNN (always taken)
    taken_skips: int          # 3XNN 4XNN 5XY0 9XY0 EX9E EXA1 that did skip
    taken_calls_returns: int  # 2NNN / 00EE (always redirect fetch)
    control_stalls: int       # 2 per taken jump/skip/call/return
    load_use_stalls: int      # 1 per FX65 immediately followed by a reader
    total_cycles: int
    cpi: float
    cpu_time_s: float


BRANCH_PENALTY = 2
LOAD_USE_PENALTY = 1
PIPELINE_DEPTH = 5


def pipeline(rec, clock_hz=config.CLOCK_HZ):
    """Ideal pipeline: 1 instruction finishes per cycle once it is full.

    Extra cycles (with forwarding):
      * 2 lost cycles for every taken jump or skip (the 2 wrongly fetched
        instructions behind it are flushed);
      * 1 stall when an instruction reads a register that the instruction
        just before it loaded from memory (FX65 is our only load).
    """
    jumps = skips = calls = load_use = 0
    previous_loads = set()
    for op, taken in rec.executed:
        pattern = isa.name(op)
        if taken:
            if pattern in isa.JUMPS:
                jumps += 1
            elif pattern in isa.SKIPS:
                skips += 1
            elif pattern in isa.CALL_RETURN:
                calls += 1
        if previous_loads & isa.reads(op):
            load_use += 1
        previous_loads = isa.loads_from_memory(op)

    ic = len(rec.executed)
    fill = PIPELINE_DEPTH - 1 if ic else 0
    control = BRANCH_PENALTY * (jumps + skips + calls)
    stalls = LOAD_USE_PENALTY * load_use
    total = ic + fill + control + stalls
    return PipelineResult(ic, fill, jumps, skips, calls, control, stalls, total,
                          total / ic if ic else 0.0, total / clock_hz)

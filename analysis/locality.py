"""Numbers that show temporal and spatial locality in a memory trace.

Temporal locality: the same address is used again soon.
    -> reuse interval: how many accesses happen between two uses of the
       same byte. Small intervals = strong temporal locality.
Spatial locality: nearby addresses are used close together in time.
    -> sequential fetches: share of instruction fetches at previous PC + 2.
    -> same/next block share: share of accesses that land in the same or the
       next 8-byte block as the previous access of the same kind.
Footprint: how many distinct bytes the program touches at all (an upper
bound on the cache size that is useful).
"""

from dataclasses import dataclass
from statistics import median


@dataclass
class Locality:
    accesses: int
    footprint_bytes: int          # distinct addresses touched (I + data)
    instr_footprint_bytes: int
    data_footprint_bytes: int
    median_reuse_interval: float  # accesses between two uses of one address
    reused_within_64: float       # share of accesses reusing an address seen <= 64 accesses ago
    sequential_fetch_share: float # fetch at previous fetch + 2
    near_block_share: float       # same or next 8-byte block as previous same-kind access


def analyse(accesses, block=8):
    last_seen = {}
    intervals = []
    within = 0
    instr, data = set(), set()
    sequential = fetches = 0
    near = 0
    prev_fetch = None
    prev_block = {}
    for i, (kind, address, size) in enumerate(accesses):
        for b in range(size):
            (instr if kind == "I" else data).add((address + b) & 0xFFF)
        if address in last_seen:
            gap = i - last_seen[address]
            intervals.append(gap)
            if gap <= 64:
                within += 1
        last_seen[address] = i
        if kind == "I":
            fetches += 1
            if prev_fetch is not None and address == (prev_fetch + 2) & 0xFFF:
                sequential += 1
            prev_fetch = address
        blk = address // block
        if kind in prev_block and 0 <= blk - prev_block[kind] <= 1:
            near += 1
        prev_block[kind] = blk
    n = len(accesses)
    return Locality(
        accesses=n,
        footprint_bytes=len(instr | data),
        instr_footprint_bytes=len(instr),
        data_footprint_bytes=len(data),
        median_reuse_interval=median(intervals) if intervals else 0.0,
        reused_within_64=within / n if n else 0.0,
        sequential_fetch_share=sequential / fetches if fetches else 0.0,
        near_block_share=near / n if n else 0.0,
    )

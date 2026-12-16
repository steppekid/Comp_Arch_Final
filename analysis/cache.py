"""A configurable cache simulator with LRU replacement.

Address -> block number = address // block_size
Block   -> set index    = block number % number_of_sets
           tag          = block number // number_of_sets
number_of_sets = cache_size / (block_size * associativity)

associativity 1 = direct-mapped (each block has exactly one place);
associativity = number of blocks = fully associative.
"""

from dataclasses import dataclass, field


def is_power_of_two(n):
    return n > 0 and n & (n - 1) == 0


class CacheConfigError(ValueError):
    pass


@dataclass
class CacheStats:
    accesses: int = 0
    misses: int = 0
    by_kind: dict = field(default_factory=dict)   # kind -> [accesses, misses]

    @property
    def hits(self):
        return self.accesses - self.misses

    @property
    def miss_rate(self):
        return self.misses / self.accesses if self.accesses else 0.0

    def kind_miss_rate(self, kind):
        a, m = self.by_kind.get(kind, (0, 0))
        return m / a if a else 0.0


class Cache:
    def __init__(self, size, block_size, associativity):
        for label, value in (("size", size), ("block size", block_size),
                             ("associativity", associativity)):
            if not is_power_of_two(value):
                raise CacheConfigError(f"{label} must be a power of two, got {value}")
        if block_size * associativity > size:
            raise CacheConfigError(
                f"{size} B cannot hold one set of {associativity} x {block_size} B blocks")
        self.size = size
        self.block_size = block_size
        self.associativity = associativity
        self.num_sets = size // (block_size * associativity)
        # Each set is a list of tags ordered from least to most recently used.
        self.sets = [[] for _ in range(self.num_sets)]
        self.stats = CacheStats()

    def _touch_block(self, block_number):
        """Look up one block; update LRU order. Returns True on a hit."""
        ways = self.sets[block_number % self.num_sets]
        tag = block_number // self.num_sets
        if tag in ways:
            ways.remove(tag)
            ways.append(tag)          # now most recently used
            return True
        if len(ways) == self.associativity:
            ways.pop(0)               # evict the least recently used
        ways.append(tag)
        return False

    def access(self, address, size=1, kind="R"):
        """One memory access of `size` bytes starting at `address`.

        An access that spans two blocks (an opcode split across a block
        boundary) touches both; it counts as one access and is a hit only if
        every block it needs was already there. Returns True on a hit.
        """
        blocks = []
        for i in range(size):
            b = ((address + i) & 0xFFF) // self.block_size
            if b not in blocks:
                blocks.append(b)
        hit = all([self._touch_block(b) for b in blocks])  # list: touch every block
        s = self.stats
        s.accesses += 1
        counts = s.by_kind.setdefault(kind, [0, 0])
        counts[0] += 1
        if not hit:
            s.misses += 1
            counts[1] += 1
        return hit


def simulate(accesses, size, block_size, associativity):
    """Run a recorded trace [(kind, address, size), ...] through a new cache."""
    cache = Cache(size, block_size, associativity)
    for kind, address, nbytes in accesses:
        cache.access(address, nbytes, kind)
    return cache.stats


def amat(miss_rate, hit_time, miss_penalty):
    """Average memory access time = hit time + miss rate x miss penalty."""
    return hit_time + miss_rate * miss_penalty

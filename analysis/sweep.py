"""Cache design-space sweep, AMAT, and the plots for the report."""

import csv

from chip8 import config

from .cache import CacheConfigError, amat, simulate


def sweep(accesses, sizes=config.CACHE_SIZES, blocks=config.BLOCK_SIZES,
          associativities=config.ASSOCIATIVITIES,
          hit_time=config.CACHE_HIT_TIME, miss_penalty=config.MISS_PENALTY_CYCLES):
    """Simulate every (size, block, associativity); skip impossible ones."""
    rows = []
    for size in sizes:
        for block in blocks:
            for ways in associativities:
                try:
                    stats = simulate(accesses, size, block, ways)
                except CacheConfigError:
                    continue
                rows.append({
                    "size": size, "block": block, "ways": ways,
                    "accesses": stats.accesses, "misses": stats.misses,
                    "miss_rate": stats.miss_rate,
                    "instr_miss_rate": stats.kind_miss_rate("I"),
                    "data_miss_rate": (stats.by_kind.get("R", [0, 0])[1]
                                       + stats.by_kind.get("W", [0, 0])[1])
                    / max(1, stats.by_kind.get("R", [0, 0])[0]
                          + stats.by_kind.get("W", [0, 0])[0]),
                    "amat": amat(stats.miss_rate, hit_time, miss_penalty),
                })
    return rows


def write_csv(path, game_rows):
    """game_rows: {game: [row, ...]} -> one CSV with a game column."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = None
        for game, rows in game_rows.items():
            for row in rows:
                if writer is None:
                    writer = csv.DictWriter(f, fieldnames=["game", *row])
                    writer.writeheader()
                writer.writerow({"game": game, **row})


def pick(rows, **where):
    return [r for r in rows if all(r[k] == v for k, v in where.items())]


def best_config(rows, amat_target=1.5):
    """Smallest cache (then simplest) whose AMAT is at or under the target."""
    ok = [r for r in rows if r["amat"] <= amat_target]
    if not ok:
        return min(rows, key=lambda r: r["amat"])
    return min(ok, key=lambda r: (r["size"], r["ways"], r["block"]))


# ---------------------------------------------------------------- plots

GAME_COLOURS = ["#d97706", "#2563eb", "#059669"]   # amber, blue, green
BLOCK_STYLES = {2: ":", 4: "--", 8: "-", 16: "-."}
WAY_MARKERS = {1: "o", 2: "s", 4: "^"}


def _setup():
    import matplotlib
    matplotlib.use("Agg")                 # no window: render straight to files
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True,
                         "grid.alpha": 0.3, "figure.dpi": 150})
    return plt


def _save(fig, out_dir, name):
    # No creation date / software version in the files, so reruns are identical.
    fig.savefig(out_dir / f"{name}.png", bbox_inches="tight", metadata={"Software": None})
    fig.savefig(out_dir / f"{name}.pdf", bbox_inches="tight",
                metadata={"CreationDate": None, "Producer": None, "Creator": None})


def plot_miss_rate_by_block(game_rows, out_dir):
    """One panel per game: miss rate vs cache size, a line per block size
    (direct-mapped), so the block-size trade-off is visible."""
    plt = _setup()
    games = list(game_rows)
    fig, axes = plt.subplots(1, len(games), figsize=(3.3 * len(games), 2.8), sharey=True)
    for ax, game in zip(axes, games):
        for block in config.BLOCK_SIZES:
            rows = pick(game_rows[game], block=block, ways=1)
            ax.plot([r["size"] for r in rows], [100 * r["miss_rate"] for r in rows],
                    BLOCK_STYLES[block], marker="o", ms=3, label=f"{block} B blocks")
        ax.set_xscale("log", base=2)
        ax.set_xticks(config.CACHE_SIZES, [str(s) for s in config.CACHE_SIZES])
        ax.set_title(game.replace(".ch8", ""))
        ax.set_xlabel("cache size (bytes)")
    axes[0].set_ylabel("miss rate (%)")
    axes[-1].legend(frameon=False)
    fig.suptitle("Direct-mapped miss rate vs cache size and block size", y=1.02)
    _save(fig, out_dir, "miss_rate_by_block")
    plt.close(fig)


def plot_miss_rate_by_ways(game_rows, out_dir, block=8):
    plt = _setup()
    games = list(game_rows)
    fig, axes = plt.subplots(1, len(games), figsize=(3.3 * len(games), 2.8), sharey=True)
    for ax, game in zip(axes, games):
        for ways in config.ASSOCIATIVITIES:
            rows = pick(game_rows[game], block=block, ways=ways)
            label = "direct-mapped" if ways == 1 else f"{ways}-way"
            ax.plot([r["size"] for r in rows], [100 * r["miss_rate"] for r in rows],
                    marker=WAY_MARKERS[ways], ms=3, label=label)
        ax.set_xscale("log", base=2)
        ax.set_xticks(config.CACHE_SIZES, [str(s) for s in config.CACHE_SIZES])
        ax.set_title(game.replace(".ch8", ""))
        ax.set_xlabel("cache size (bytes)")
    axes[0].set_ylabel("miss rate (%)")
    axes[-1].legend(frameon=False)
    fig.suptitle(f"Effect of associativity ({block}-byte blocks, LRU)", y=1.02)
    _save(fig, out_dir, "miss_rate_by_ways")
    plt.close(fig)


def plot_amat(game_rows, out_dir, block=8, ways=2):
    plt = _setup()
    fig, ax = plt.subplots(figsize=(4.2, 2.8))
    for colour, (game, rows) in zip(GAME_COLOURS, game_rows.items()):
        rows = pick(rows, block=block, ways=ways)
        ax.plot([r["size"] for r in rows], [r["amat"] for r in rows],
                marker="o", ms=3, color=colour, label=game.replace(".ch8", ""))
    ax.set_xscale("log", base=2)
    ax.set_xticks(config.CACHE_SIZES, [str(s) for s in config.CACHE_SIZES])
    ax.set_xlabel("cache size (bytes)")
    ax.set_ylabel("AMAT (cycles)")
    ax.set_title(f"AMAT = {config.CACHE_HIT_TIME} + miss rate x {config.MISS_PENALTY_CYCLES} "
                 f"({block} B blocks, {ways}-way)")
    ax.legend(frameon=False)
    _save(fig, out_dir, "amat")
    plt.close(fig)


def plot_instruction_mix(mixes, out_dir):
    """Stacked horizontal bars: share of each instruction group per game."""
    from .isa import GROUPS
    plt = _setup()
    fig, ax = plt.subplots(figsize=(5.5, 1.9))
    colours = {"arithmetic/logic": "#d97706", "data transfer": "#2563eb",
               "control": "#6b7280"}
    games = list(mixes)
    left = [0.0] * len(games)
    for g in GROUPS:
        shares = [100 * mixes[game].share(g) for game in games]
        bars = ax.barh([x.replace(".ch8", "") for x in games], shares, left=left,
                       color=colours[g], label=g)
        for bar, share in zip(bars, shares):
            if share > 6:
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_y() + bar.get_height() / 2,
                        f"{share:.0f}%", ha="center", va="center", color="white", fontsize=8)
        left = [a + b for a, b in zip(left, shares)]
    ax.set_xlim(0, 100)
    ax.set_xlabel("share of executed instructions (%)")
    ax.invert_yaxis()
    ax.grid(False)
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.35))
    _save(fig, out_dir, "instruction_mix")
    plt.close(fig)

# CHIP-8: a 1970s game console, rebuilt in Python

COMP 3021 Computer Architecture · Arcade Day · Team A · Kairat Kubatov

> Content source for `arcade_day_poster.html` (the designed A3 poster) and
> `arcade_day_poster.pdf` (built by `py tools/build_docs.py`). Edit the text
> here and in the HTML together. Theme colours are CSS variables at the top of
> the HTML (`--amber`, `--bg`), set to the variant sheet's amber on black.

## Come and play

Br8kout · Down8 · Slippery Slope · Super Pong (+ Snek, Flight Runner, Mastermind, RPS).
All from the CC0 CHIP-8 Archive, plus **Whack-8XY8**, our own game (W A S D move, E whack).

| CHIP-8 keypad | your keyboard |
|---|---|
| `1 2 3 C` | `1 2 3 4` |
| `4 5 6 D` | `Q W E R` |
| `7 8 9 E` | `A S D F` |
| `A 0 B F` | `Z X C V` |

P pause · N single-step one instruction · Backspace reset · Esc quit.

## How it works

* 4 KB memory: font at `0x050`, game loaded at `0x200`.
* 16 × 8-bit registers V0–VF (VF = carry/borrow/collision flag), 16-bit index I, PC, 16-entry stack.
* Every frame (1/60 s): fetch → decode → execute 11 instructions, then tick the delay and sound timers once.
* 64 × 32 display: sprites are XOR-ed on; VF = 1 when a lit pixel is erased (collision detection for free).
* 35 standard opcodes + our variant instruction, all behind one dispatch table.

## Our variant instruction: `8XY8` multiply

VX = low byte of VX × VY, VF = high byte. Example: 25 × 20 = 500 = `0x01F4` → VX = 244, VF = 1.
Added through a one-line hook: `cpu.register_instruction("8XY8", 0xF00F, 0x8008, op)`.
Our own game Whack-8XY8 uses it for grid-to-pixel positions (column × 8) and for random cells: the high byte of `random × 3` is a random row 0–2.

## Verified

Timendus test suite: IBM logo ✓ · corax+ (all opcodes) ✓ · flags ✓ · quirks (CHIP-8 mode) ✓ · keypad EX9E / EXA1 / FX0A ✓.
101 automated unit tests.

## What we measured (2 minutes of play per game)

* CPU busy **< 0.1%** of the time: at 1 MHz a CHIP-8 game needs ~0.1 s of CPU per 2 minutes. The 60 Hz timer sets the pace.
* **CPI 1.81–1.93.** Action games are 51–56% control instructions (jumps, skips, calls).
* 5-stage pipeline (same clock): **0.95× to 1.38×**. Taken branches cost 2 extra cycles, and Br8kout branches so often that pipelining alone does not help it.
* Cache sweep 16–512 B: **bigger blocks win** (85% of Slippery Slope's fetches are sequential, i.e. spatial locality). Br8kout's whole loop fits in 256 B (temporal locality), so its miss rate drops to 0.04%.
* Best: **512 B, 16 B blocks, 4-way** → AMAT 1.00 / 1.38 / 1.93 cycles (miss penalty 20).

github.com/steppekid/Comp_Arch_Final

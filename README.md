# CHIP-8 Emulator: COMP 3021 Final Project (Team A)

A CHIP-8 console written from scratch in Python: the CPU (Week 1), a pygame
console with keypad, sound and debug controls (Week 2), and a performance
study with instruction mix, CPI, pipeline and cache simulation (Week 3).

| Deliverable | Where |
|---|---|
| Emulator | `chip8/`, run with `py -m chip8 ROM` |
| Performance report | [`reports/performance_report.pdf`](reports/performance_report.pdf) (source: `.md`) |
| Arcade Day poster | [`poster/arcade_day_poster.pdf`](poster/arcade_day_poster.pdf) (source: `.html`) |
| Extra-instruction test program | [`examples/variant_8xy8.hex`](examples/variant_8xy8.hex) |
| Analysis results and figures | `reports/results/`, `reports/figures/` |

## Setup

Python 3.10+ (on Windows use `py`, elsewhere `python3`).

```
py -m pip install -r requirements.txt     # pygame, matplotlib, markdown
```

The CPU, the headless runner and the unit tests need only the standard library.
pygame is used for the window, matplotlib for the plots, and markdown for
rebuilding the report.

## Playing

```
py -m chip8 roms/games/br8kout.ch8
```

The window is 640×320: each CHIP-8 pixel is drawn as a 10×10 square in amber on black.
The emulator runs at 60 frames per second, executes 11 instructions per frame, and
ticks the delay and sound timers once per frame. A beep plays while the sound timer
is above zero; without an audio device the emulator runs silently.

| CHIP-8 keypad | Keyboard |
|---|---|
| `1 2 3 C` | `1 2 3 4` |
| `4 5 6 D` | `Q W E R` |
| `7 8 9 E` | `A S D F` |
| `A 0 B F` | `Z X C V` |

| Key | Action |
|---|---|
| `P` | pause / resume |
| `N` | while paused: execute one instruction and print a trace line |
| `Backspace` | reset (reload the ROM) |
| `Esc` | quit |

Options:

| Option | Effect |
|---|---|
| `--trace` | print PC, opcode, decoded fields and registers for every instruction |
| `--ipf N` | instructions per frame |
| `--no-display-wait` | let `DXYN` run mid-frame |
| `--mute` | no sound |
| `--no-variant` | disable `8XY8` |
| `--headless` | no window: run, then print the screen as text |

Games and their controls are listed in [`roms/games/README.md`](roms/games/README.md).
There are eight CC0 games from the CHIP-8 Archive, plus our own Whack-8XY8, which uses
the variant instruction.

## Tests

```
py -m unittest discover tests -v           # 101 unit tests (CPU, console, assembler, analysis, cache)
py tests/run_test_suite.py --games         # Timendus test ROMs + every game
```

`run_test_suite.py` runs each Timendus test ROM and compares its final screen with a saved
golden screen in `tests/golden/`. The ROMs covered are IBM logo, corax+, flags, quirks
(CHIP-8 mode, auto-selected because `mem[0x1FF] = 1`) and the keypad test's EX9E / EXA1 /
FX0A modes, driven by scripted key presses.

With `--games`, it also runs every game for 60 s of game time with random input. Each
game must hit no errors and must react to its control key.

The console tests use SDL's dummy video and audio drivers, so they also run on machines
without a display.

## The variant instruction: `8XY8` (Team A)

`VX = low byte of VX × VY`, `VF = high byte` (VF is written last).

It is implemented in `chip8/variant.py` and added through the generic hook:

```python
cpu.register_instruction("8XY8", mask=0xF00F, match=0x8008, handler=op_8xy8_multiply)
```

The demo program computes 25 × 20 = 500 = `0x01F4`. It draws "244" (the low byte) and
"1" (the high byte):

```
py -m chip8.hexrun --file examples/variant_8xy8.hex
```

### Our own game that uses it: Whack-8XY8

```
py -m chip8 roms/games/whack8xy8.ch8      # W A S D move, E whack
```

A whack-a-mole on an 8 × 3 grid, written in assembly in
[`programs/whack8xy8.asm`](programs/whack8xy8.asm). It uses `8XY8` in two ways:

1. **Grid cell to pixel position.** `x = column × 8` and `y = row × 8`, computed every
   time the cursor or the mole is drawn. This is the same kind of address arithmetic
   that real games otherwise do with shifts and repeated adds.
2. **Random number in a range.** `VF = (random byte × N) >> 8` is uniform in
   `0 … N−1`. That is the *high* byte of the product, which only `8XY8` provides:
   no retry loop and no division needed.

The game does not run without the variant (`--no-variant` stops it with an unknown-opcode
error).

To rebuild it after editing the source:

```
py -m chip8.asm programs/whack8xy8.asm roms/games/whack8xy8.ch8
```

The assembler (`chip8/asm.py`) uses the classic CHIP-8 mnemonics plus `MUL VX, VY`
for `8XY8`.

`py -m chip8.hexrun "00E0 A082 6008 6104 D015 120A"` runs any hand-written hex program.

## Week 3 analysis

```
py -m analysis                 # 2 min of scripted play per game (~20 s total)
py -m analysis --live          # really play each game for 2 minutes in the window
py -m analysis --seconds 30 --games snek.ch8 superpong.ch8 br8kout.ch8
py tools/build_docs.py         # rebuild report and poster HTML/PDF (needs Edge or Chrome)
```

Outputs:

- `reports/results/summary.md` (all tables)
- `summary.json`
- `cache_sweep.csv`
- `reports/traces/*.csv.gz` (memory traces)
- `reports/figures/*.png|pdf`

Scripted runs are seeded, so they give identical results every time.

### Plugging in variant-sheet values

Everything tunable is in **`chip8/config.py`**. The variant sheet's values are in the
section at the top:

| Setting | Team A value |
|---|---|
| `MISS_PENALTY_CYCLES` | 20 |
| `DXYN_COST_PER_ROW` | 1 |
| `COLOUR_ON` / `COLOUR_OFF` | amber `(255, 176, 0)` / black |
| `ANALYSIS_GAMES` | Br8kout, Down8, Slippery Slope |

To use a different extra instruction, change `chip8/variant.py`.

The same file holds:

- the console settings (`SCALE`, `FPS`, `INSTRUCTIONS_PER_FRAME`, `KEYMAP`, debug keys);
- the analysis settings (`CLOCK_HZ`, cache sizes, block sizes, associativities,
  `RANDOM_SEED`, and the keys the scripted player presses).

The poster's colours are CSS variables at the top of `poster/arcade_day_poster.html`.

## Project layout

```
chip8/
  cpu.py        machine state, fetch/decode/execute, all opcodes, extension hook
  display.py    64x32 framebuffer + text renderer
  font.py       built-in 0-F font (loaded at 0x050)
  runner.py     frame loop: N instructions, then one timer tick
  console.py    pygame window, keypad, debug keys (Week 2)
  audio.py      beeper with silent fallback
  variant.py    8XY8 (Team A)
  asm.py        assembler: py -m chip8.asm SOURCE.asm OUT.ch8
  config.py     every tunable value, variant sheet first
  trace.py      --trace formatting
  cli.py, __main__.py, hexrun.py   command line
analysis/
  record.py     records instructions + memory accesses (scripted or live)
  isa.py        instruction classes, cycle costs, register reads/loads
  metrics.py    instruction mix, CPI/CPU time, 5-stage pipeline estimate
  cache.py      cache simulator (size, block, associativity, LRU) + AMAT
  sweep.py      design-space sweep and plots
  locality.py   temporal/spatial locality measurements
  __main__.py   py -m analysis
programs/       our own CHIP-8 programs in assembly (whack8xy8.asm)
roms/           Timendus test ROMs, roms/games/ games (archive + ours)
tests/          unit tests, test-suite runner, golden screens
examples/       hex test programs
reports/        performance report, results, traces, figures
poster/         Arcade Day poster
tools/          build_docs.py (report/poster PDF), screenshots.py
```

## Behaviour choices

- **Memory addresses and registers.** Every memory address is masked with `& 0xFFF` and
  every register write with `& 0xFF`. `V` is a `bytearray`, so a missing mask raises an
  error instead of storing 256+.
- **8XY_ group.** For `8XY4/5/6/7/E` the result and flag come from the original values;
  VX is written first and VF last. `8XY1/2/3` reset VF. Shifts read VY (original CHIP-8).
- **DXYN.** The start position wraps; pixels past the right or bottom edge are clipped.
  VF = 1 when a lit pixel is turned off.
- **FX55/FX65 and FX0A.** `FX55/FX65` advance I by X + 1. `FX0A` waits for a key to be
  pressed *and released*; timers keep running meanwhile.
- **Display wait.** On (COSMAC VIP behaviour): a `DXYN` ends the current frame. This is
  what the quirks test expects in CHIP-8 mode.
- **Errors.** Stack overflow/underflow and unknown opcodes raise a clear error showing the
  PC and the opcode. In the window, the machine pauses instead of crashing.

## Credits

- **Test ROMs:** [Timendus/chip8-test-suite](https://github.com/Timendus/chip8-test-suite).
- **Games:** [CHIP-8 Archive](https://github.com/JohnEarnest/chip8Archive) (CC0).
- **Code:** written for this course, without copying from other emulators.

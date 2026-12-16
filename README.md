# CHIP-8 Emulator — COMP 3021

A CHIP-8 interpreter in plain Python (3.10+, no dependencies).

## Status

| Milestone | Contents | Verified by |
|---|---|---|
| A | Machine state, fetch/decode/execute, `0NNN 00E0 1NNN 6XNN 7XNN ANNN DXYN` | `2-ibm-logo.ch8`, unit tests |
| B | Full instruction set, frame-based run loop | `3-corax+.ch8`, `4-flags.ch8`, unit tests |

## Layout

```
chip8/
  cpu.py        machine state (memory, V0-VF, I, PC, stack, timers, keys),
                decode(), fetch/execute cycle, variant-instruction hook
  display.py    64x32 framebuffer + text renderer
  font.py       built-in 0-F font (loaded at 0x050)
  trace.py      --trace line formatting
  runner.py     headless run loop (timer ticks, stop at jump-to-self)
  cli.py        shared command-line options
  __main__.py   `py -m chip8 ROM`
  hexrun.py     `py -m chip8.hexrun "00E0 A082 ..."`
examples/       hand-written hex programs
roms/           Timendus chip8-test-suite ROMs
tests/          unit tests, test-suite runner, golden screens
```

## Usage (Windows: `py`, elsewhere `python3`)

```
py -m chip8 roms/2-ibm-logo.ch8            # run a ROM, print final screen
py -m chip8 roms/2-ibm-logo.ch8 --trace    # one line per instruction
py -m chip8.hexrun "00E0 A082 6008 6104 D015 120A"
py -m chip8.hexrun --file examples/draw_a.hex --trace
py -m unittest discover tests -v           # unit tests
py tests/run_test_suite.py [--download]    # test-suite ROMs vs golden screens
```

Execution stops when the program jumps to its own address (how the test ROMs
end), or after `--cycles` instructions (default 100000).

Trace line format (registers shown *after* the instruction ran):

```
PC=0204 OP=6008 X=0 Y=0 N=8 NN=08 NNN=008 | V0=08 V1=00 ... VF=00 I=0082
```

## Adding the variant instruction

```python
def my_op(cpu, ins):              # ins has .x .y .n .nn .nnn .opcode .address
    cpu.v[ins.x] = (cpu.v[ins.x] + 1) & 0xFF

cpu.register_instruction("FX75", mask=0xF0FF, match=0xF075, handler=my_op)
```

An opcode runs `handler` when `opcode & mask == match`. Registered
instructions are checked before the built-in table.

## Design notes

- Every memory access is masked with `& 0xFFF`; register writes with `& 0xFF`.
  `V` is a `bytearray`, so a missing mask raises an error instead of storing 256+.
- `mem[0x1FF] = 1` so the Timendus quirks ROM auto-selects CHIP-8 mode.
- `DXYN`: the start position wraps; pixels past the right/bottom edge are clipped.

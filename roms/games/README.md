# Games

All games except `whack8xy8.ch8` come from the [CHIP-8 Archive](https://github.com/JohnEarnest/chip8Archive)
(John Earnest et al.), which releases everything under **CC0 "No Rights Reserved"**.
All of them target plain CHIP-8 (no SCHIP/XO-CHIP), so they run on this emulator.

Controls were found by looking at which keys each ROM tests with `EX9E`/`EXA1`
(the archive does not document them). Host keys follow the
`1234 / QWER / ASDF / ZXCV` layout: CHIP-8 `5`=W, `7`=A, `8`=S, `9`=D, `6`=E.

| ROM | Author | What it is | Controls | Week 3 |
|---|---|---|---|---|
| `br8kout.ch8` | SharpenedSpoon (2014) | Breakout clone | A / D move paddle | analysed |
| `down8.ch8` | tinaun (2015) | Fall down an endless hole | W start, A / D move | analysed |
| `slipperyslope.ch8` | John Earnest (2018) | Ice-sliding puzzle | W A S D move, E action | analysed |
| `snek.ch8` | John Earnest (2021) | Snake in 65 bytes | W A S D | |
| `flightrunner.ch8` | TodPunk (2014) | Side-scrolling flyer | A / D | |
| `superpong.ch8` | offstatic (2021) | Fast pong | E start; W / S and A / D move | |
| `mastermind.ch8` | William Donnelly (2015) | Code-breaking puzzle | A / D select, 4 confirm | |
| `RPS.ch8` | SystemLogoff (2015) | Rock Paper Scissors | any key (menu uses FX0A) | |
| `whack8xy8.ch8` | **Team A (ours)** | Whack-a-mole that uses our `8XY8` multiply | W A S D move, E whack | |

`whack8xy8.ch8` is our own game, assembled from `programs/whack8xy8.asm`. It needs the
Team A variant instruction, so it does not run with `--no-variant`.

Run one with:

```
py -m chip8 roms/games/br8kout.ch8
```

`py tests/run_test_suite.py --games` checks every game automatically:

* it runs 60 s of game time with random key presses and must hit no emulator
  error, and
* for each game it runs two copies with identical random seeds, holds a control
  key in only one, and requires the two screens to differ (the game reacts to
  that key).

That is an automated proxy, not a substitute for playing: try each game in the
window before Arcade Day.

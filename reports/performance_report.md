# CHIP-8 Performance Analysis

**COMP 3021 Computer Architecture: Final Project, Week 3** · Team A · Kairat Kubatov (CPU, input/output, performance)

Variant sheet: extra instruction `8XY8` (multiply), DXYN cost per row = 1 cycle, cache miss penalty = 20 cycles.
All numbers below are produced by `py -m analysis`; the full tables are in `reports/results/summary.md`.

## 1. Method

**Workload.** Three CHIP-8 Archive games, picked because they behave differently: *Br8kout* (breakout clone), *Down8* (endless scrolling faller) and *Slippery Slope* (ice-sliding puzzle with large level graphics).

**Two minutes of play.** Each game runs for 120 s × 60 frames/s = 7,200 frames with 11 instructions per frame and the CHIP-8 *display-wait* behaviour (a `DXYN` ends the frame, as on the COSMAC VIP). The emulator runs headless, so the 2 minutes take about 0.5 s of wall time. A seeded random "player" holds one of the game's control keys (or none) for 4–30 frames at a time, so every run is repeatable. We checked that all three games are still changing the screen in the last frame, so the trace is real gameplay rather than a game-over screen. `py -m analysis --live` records real human play instead.

**What is recorded.** Every executed instruction (opcode, and whether the next PC was not simply PC + 2, i.e. a *taken* jump or skip), and every memory access: one access per 2-byte instruction fetch, one per data byte read (`DXYN` sprite rows, `FX65`) or written (`FX33`, `FX55`).

**Instruction classes.** *Arithmetic/logic:* `7XNN`, `8XY1`–`8XYE`, `8XY8` (our variant), `CXNN`, `FX1E`. *Data transfer:* `6XNN`, `8XY0`, `ANNN`, `FX07/15/18/29/33/55/65`, `DXYN`, `00E0`, `FX0A`. *Control:* `1NNN`, `BNNN`, `2NNN`, `00EE` and the skips `3XNN/4XNN/5XY0/9XY0/EX9E/EXA1`.

**Cost model** (multi-cycle, 1 MHz, so the cycle time is 1 µs): ALU 1 cycle; jumps and skips 2; call and return 3; `FX55`/`FX65`/`FX33` 1 + bytes accessed; `DXYN` 1 + 1·N; other data moves 1 cycle (an *assumption*: the brief does not list them). CPU time = IC × CPI × 1 µs.

## 2. Instruction mix and CPI

| | Br8kout | Down8 | Slippery Slope |
|---|---|---|---|
| Instructions in 2 min (IC) | 54,895 | 55,257 | 52,892 |
| Arithmetic/logic | 9.7% | 8.5% | 33.9% |
| Data transfer | 34.3% | 40.8% | 40.6% |
| Control | 56.1% | 50.7% | 25.5% |
| Total cycles | 105,972 | 101,488 | 95,991 |
| **CPI** | **1.93** | **1.84** | **1.81** |
| **CPU time** | **106.0 ms** | **101.5 ms** | **96.0 ms** |

Figure 1 shows the mix as bars.

The two action games are dominated by **control** instructions. Br8kout's most frequent instructions are `4XNN` (8,633), `2NNN` (7,717) and `00EE` (7,715): it calls one subroutine about once per frame (7,717 calls in 7,200 frames) and tests key and collision state with skips. Down8's top three are `1NNN`, `6XNN` and `3XNN`. Its most common sequence is `FX07` → `3XNN` → `1NNN` (5,152 times), a busy-wait loop on the delay timer. Slippery Slope is different: a third of its work is **arithmetic** (`FX1E`, `8XYE`, `8XY4`), most likely because it computes tile addresses (`I += offset`, doubling with shift-left) to draw its large level graphics.

All three CPIs are close to 1.8–1.9. Control instructions cost 2–3 cycles and `DXYN` costs 1 + N. In Down8, `DXYN` alone accounts for 18,765 of the 39,475 data-transfer cycles (48%). Two minutes of play need only about 0.1 s of a 1 MHz CPU, so **the CPU is busy less than 0.09% of the time**. CHIP-8 games are paced by the 60 Hz timer, not by compute: the instruction budget per frame, not the clock, sets the game speed.

## 3. 5-stage pipeline with forwarding

Ideal pipeline: one instruction completes per cycle, plus 4 cycles to fill. With forwarding, a taken jump or skip loses **2 cycles**, and an instruction that reads a register loaded from memory by the instruction right before it stalls **1 cycle**. `FX65` is the only CHIP-8 instruction that loads registers from memory. We count calls and returns as taken jumps too, because they always redirect fetch.

| | Br8kout | Down8 | Slippery Slope |
|---|---|---|---|
| Ideal cycles (IC + 4) | 54,899 | 55,261 | 52,896 |
| Taken jumps / skips / calls+returns | 2,315 / 10,537 / 15,432 | 8,840 / 11,027 / 1,270 | 5,826 / 1,947 / 134 |
| Control stall cycles (× 2) | 56,568 | 42,274 | 15,814 |
| Load-use stall cycles (× 1) | 0 | 120 | 750 |
| **Pipeline CPI** | **2.03** | **1.77** | **1.31** |
| Speed-up over the multi-cycle model (same 1 MHz clock) | 0.95× | 1.04× | 1.38× |

**Control hazards dominate; data hazards barely matter.** Load-use stalls add at most 750 cycles (1.1% of Slippery Slope's total), because `FX65` is rare and usually followed by an instruction that does not read the loaded registers.

The pipeline's benefit depends on the mix. Multi-byte instructions (`DXYN`, `FX55`, `FX65`) that cost 1 + N cycles in the multi-cycle model complete in one pipeline slot, and untaken skips cost 1 cycle instead of 2. A taken jump, however, costs 3 instead of 2. Br8kout is 56% control, and 52% of its instructions are taken jumps, skips or calls/returns, so at the same clock the pipeline is actually 5% *slower*. Slippery Slope has few taken branches and many multi-byte instructions, so it gains 1.38×.

In a real design the pipeline would also allow a faster clock, roughly 5× in the ideal case. The brief fixes both models at 1 MHz, so the speed-ups above isolate the CPI effect. Branch prediction (e.g. predict "not taken" for skips) or a delayed-branch slot would be the next step for the control-heavy games.

## 4. Cache design space

The recorded traces contain 59,768 / 72,180 / 82,363 accesses. We simulated a unified cache with LRU replacement for every size from 16 to 512 B, block sizes 2/4/8/16 B, and direct-mapped, 2-way and 4-way associativity. Combinations where one set does not fit in the cache are skipped. Figures 2 and 3 plot the results.

| Miss rate, 8 B blocks, 2-way | 16 B | 64 B | 128 B | 256 B | 512 B |
|---|---|---|---|---|---|
| Br8kout | 59.4% | 30.3% | 14.7% | 0.0% | 0.0% |
| Down8 | 26.2% | 17.7% | 7.7% | 6.1% | 3.4% |
| Slippery Slope | 36.6% | 24.5% | 19.0% | 14.8% | 7.5% |

**Size.** Miss rate falls steadily with size until the cache holds the program's *footprint*, the bytes it actually touches. Br8kout touches only 194 bytes of code and 3 bytes of sprite data, so a 256 B cache leaves only cold misses (0.04%). Down8 (658 B code + 860 B data) and Slippery Slope (886 B + 313 B) touch more than 512 B, so capacity misses remain even at the largest size.

**Block size.** In this range bigger blocks almost always help: in every configuration except one, 16 B blocks have the lowest miss rate. The exception is Br8kout at 128 B 4-way, where 4 B blocks win (7.1% vs 9.1%) because only 8 blocks fit. Sequential code makes each miss bring in the next several instructions too. The cost of large blocks (fewer blocks, so more conflicts) never outweighs this gain up to 16 B.

**Associativity.** The gains are small, typically 0.5–3 percentage points. The biggest is at 512 B (Slippery Slope, 8 B blocks: 9.8% direct-mapped → 6.2% 4-way), so conflict misses are a minor part of the total. One counter-example: Br8kout at 64 B is worse with 4-way LRU (31.9%) than direct-mapped (28.3%). Its main loop is slightly larger than the cache, and LRU then evicts exactly the block that will be needed next. Direct mapping keeps some blocks resident by luck.

### AMAT (hit time 1 cycle, miss penalty 20 cycles)

AMAT = 1 + miss rate × 20, so every 1% of misses adds 0.2 cycles (Figure 4).

| AMAT (cycles), 8 B blocks, 2-way | 16 B | 64 B | 128 B | 256 B | 512 B |
|---|---|---|---|---|---|
| Br8kout | 12.88 | 7.05 | 3.94 | 1.01 | 1.01 |
| Down8 | 6.24 | 4.54 | 2.54 | 2.22 | 1.67 |
| Slippery Slope | 8.32 | 5.90 | 4.79 | 3.97 | 2.50 |

Best configuration found: **512 B, 16 B blocks, 4-way**, with AMAT 1.00 / 1.38 / 1.93 for the three games. A 2-way version is almost as good (1.00 / 1.39 / 2.10) and simpler to build. Br8kout alone would be served by a tiny 256 B direct-mapped cache with 2 B blocks (AMAT 1.03). No configuration in the swept range gets Slippery Slope below 1.5 cycles: its footprint is too large for 512 B.

## 5. Temporal and spatial locality

| | Br8kout | Down8 | Slippery Slope |
|---|---|---|---|
| Accesses that reuse an address seen ≤ 64 accesses ago | 90.1% | 70.1% | 25.7% |
| Median reuse interval (accesses) | 38 | 32 | 118 |
| Instruction fetches at previous PC + 2 | 48.5% | 61.7% | 85.0% |
| Accesses in the same or next 8 B block as the previous one | 71.4% | 94.6% | 91.0% |

**Temporal locality** (the same address used again soon) comes from loops. Br8kout spends every frame in the same small loop (194 bytes of code in total): 90% of its accesses reuse an address touched within the last 64 accesses. That is why its miss rate drops to almost zero once the cache holds the 194-byte loop, and why its miss rate jumps between 64 and 256 B rather than falling smoothly. Slippery Slope walks through much more code per frame (level drawing, tile maths), so only 26% of accesses are short-range reuses and the cache needs to be much larger.

**Spatial locality** (nearby addresses used close together) comes from straight-line code and from sprites stored as consecutive bytes. 85% of Slippery Slope's fetches are simply the next instruction, and `DXYN`/`FX65` read consecutive bytes. This is why larger blocks win: one 16-byte miss brings in the next 7 instructions. Br8kout has the weakest spatial locality: it branches every second instruction (48.5% sequential), so its curves for different block sizes converge once the cache is large enough.

Locality also explains the AMAT ranking. Strong temporal locality with a small footprint (Br8kout) gives near-perfect hit rates once the loop fits. Strong spatial locality but weak temporal locality (Slippery Slope) needs both larger blocks and more capacity.

## 6. Limitations and assumptions

* The scripted player is not a human. `py -m analysis --live` repeats the analysis with real play; those results depend on how you play and are not repeatable.
* Data moves that the brief does not price cost 1 cycle. Calls and returns count as taken jumps in the pipeline model. `FX65` is the only "load" for the load-use hazard.
* Display wait reduces the effective rate to about 7.5 instructions per frame (11 is the maximum). Setting `DISPLAY_WAIT = False` in `chip8/config.py` would raise the IC; we did not repeat the study that way.
* The cache is unified (instructions and data) and memory-mapped I/O is not modelled. The keypad, timers and frame buffer live outside the 4 KB memory.

<div class="figures" markdown="1">

## Figures

![Figure 1](figures/instruction_mix.png)
**Figure 1.** Instruction mix over 2 minutes of play.

![Figure 2](figures/miss_rate_by_block.png)
**Figure 2.** Direct-mapped miss rate vs cache size, one line per block size.

![Figure 3](figures/miss_rate_by_ways.png)
**Figure 3.** Effect of associativity at 8-byte blocks (LRU replacement).

<img class="half" src="figures/amat.png" alt="Figure 4">
**Figure 4.** AMAT = 1 + miss rate × 20 for 8-byte blocks, 2-way.

</div>

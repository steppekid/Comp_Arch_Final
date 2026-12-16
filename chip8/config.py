"""Every tunable number in one place.

The VARIANT SHEET section holds the values from our team's variant sheet
(Team A). If the sheet changes, edit only this section.
"""

# ==========================================================================
# VARIANT SHEET (Team A)
# ==========================================================================
VARIANT_TEAM = "A"
EXTRA_INSTRUCTION = "8XY8"      # VX = low byte of VX*VY, VF = high byte (chip8/variant.py)
MISS_PENALTY_CYCLES = 20        # Week 3 cache miss penalty
DXYN_COST_PER_ROW = 1           # Week 3: DXYN costs 1 + cost_per_row * N cycles
SCREEN_COLOURS = "amber on black"
COLOUR_ON = (255, 176, 0)       # amber
COLOUR_OFF = (0, 0, 0)          # black

# Games picked for the Week 3 analysis (files in roms/games/).
ANALYSIS_GAMES = ["br8kout.ch8", "down8.ch8", "slipperyslope.ch8"]

# ==========================================================================
# Console (Week 2)
# ==========================================================================
SCALE = 10                      # each CHIP-8 pixel becomes a 10x10 square
FPS = 60
INSTRUCTIONS_PER_FRAME = 11     # ~660 instructions per second
DISPLAY_WAIT = True             # COSMAC VIP quirk: DXYN waits for the next frame
BEEP_FREQUENCY_HZ = 440
BEEP_VOLUME = 0.25              # 0.0 .. 1.0

# Host key name (as pygame spells it) -> CHIP-8 key.
#   1 2 3 C        1 2 3 4
#   4 5 6 D   <-   Q W E R
#   7 8 9 E        A S D F
#   A 0 B F        Z X C V
KEYMAP = {
    "1": 0x1, "2": 0x2, "3": 0x3, "4": 0xC,
    "q": 0x4, "w": 0x5, "e": 0x6, "r": 0xD,
    "a": 0x7, "s": 0x8, "d": 0x9, "f": 0xE,
    "z": 0xA, "x": 0x0, "c": 0xB, "v": 0xF,
}

# Debug controls.
KEY_PAUSE = "p"
KEY_STEP = "n"                  # one instruction while paused
KEY_RESET = "backspace"
KEY_QUIT = "escape"

# ==========================================================================
# Performance analysis (Week 3)
# ==========================================================================
CLOCK_HZ = 1_000_000            # 1 MHz -> clock cycle time 1 us
ANALYSIS_SECONDS = 120          # "2 minutes of play"
CACHE_HIT_TIME = 1              # cycles
CACHE_SIZES = [16, 32, 64, 128, 256, 512]      # bytes
BLOCK_SIZES = [2, 4, 8, 16]                    # bytes
ASSOCIATIVITIES = [1, 2, 4]                    # 1 = direct-mapped
RANDOM_SEED = 3021              # makes CXNN and scripted input repeatable

# Keys the scripted "player" presses in each analysed game (CHIP-8 key numbers,
# see roms/games/README.md). It holds a random one of them for 4-30 frames,
# sometimes nothing, for the whole 2 minutes.
ANALYSIS_INPUT_KEYS = {
    "br8kout.ch8": [0x7, 0x9],
    "down8.ch8": [0x5, 0x7, 0x9],
    "slipperyslope.ch8": [0x5, 0x6, 0x7, 0x8, 0x9],
}

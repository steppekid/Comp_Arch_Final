; =========================================================================
;  WHACK-8XY8: whack-a-mole for CHIP-8, written for COMP 3021 Team A.
;  It needs our variant instruction 8XY8 (written MUL here):
;    MUL VX, VY  ->  VX = low byte of VX*VY,  VF = high byte
;
;  The board is 8 columns x 3 rows of 8x8-pixel cells (y = 8..31);
;  the score is shown at the top left.
;  W A S D move the cursor, E whacks. Hit the mole before it moves.
;  Every hit beeps, adds 1 point and makes the next mole a bit faster.
;
;  Where 8XY8 is used:
;   1. Grid cell -> pixel position:  x = column * 8,  y = row * 8 + 8.
;   2. Random cell:  VF = (random byte * N) >> 8  is a random number in
;      0 .. N-1. That is the HIGH byte of the product, which only 8XY8
;      gives us (no retry loop, no division needed).
;
;  Build:  py -m chip8.asm programs/whack8xy8.asm roms/games/whack8xy8.ch8
; =========================================================================
;  Registers
;   V0 V1 V2  scratch (score digits, random numbers)
;   V3 V4     cursor column (0-7), row (0-2)
;   V5 V6     mole column (0-7), row (0-2)
;   V7        constant 8 (cell size in pixels)
;   V8        score
;   V9 VA     pixel x, y while drawing
;   VB        scratch
;   VC        input cooldown (frames until the next key is accepted)
;   VD        frames left before the mole moves
;   VE        key number being tested
; =========================================================================

start:
        CLS
        LD   V7, 8
        LD   V3, 0              ; cursor starts top left
        LD   V4, 0
        LD   V8, 0              ; score
        LD   VC, 0
        CALL draw_score
        CALL draw_cursor
        CALL new_mole

main_loop:
        LD   V0, 1              ; wait for the next 60 Hz tick
        LD   DT, V0
wait_tick:
        LD   V0, DT
        SE   V0, 0
        JP   wait_tick

        ADD  VD, 0xFF           ; mole timer -1 (7XNN wraps, so +255 = -1)
        SE   VD, 0
        JP   read_keys
        CALL draw_mole          ; time is up: erase the mole (XOR) ...
        CALL new_mole           ; ... and it pops up somewhere else

read_keys:
        SE   VC, 0              ; still cooling down from the last key?
        JP   cooling
        LD   VE, 5              ; W = CHIP-8 key 5
        SKNP VE
        CALL move_up
        LD   VE, 8              ; S = key 8
        SKNP VE
        CALL move_down
        LD   VE, 7              ; A = key 7
        SKNP VE
        CALL move_left
        LD   VE, 9              ; D = key 9
        SKNP VE
        CALL move_right
        LD   VE, 6              ; E = key 6
        SKNP VE
        CALL whack
        JP   main_loop
cooling:
        ADD  VC, 0xFF
        JP   main_loop

; ---------------------------------------------------------------- cursor
move_up:
        SNE  V4, 0              ; already on the top row: do nothing
        RET
        CALL draw_cursor        ; drawing again erases it (XOR)
        ADD  V4, 0xFF
        JP   moved
move_down:
        SNE  V4, 2
        RET
        CALL draw_cursor
        ADD  V4, 1
        JP   moved
move_left:
        SNE  V3, 0
        RET
        CALL draw_cursor
        ADD  V3, 0xFF
        JP   moved
move_right:
        SNE  V3, 7
        RET
        CALL draw_cursor
        ADD  V3, 1
moved:
        CALL draw_cursor        ; draw at the new place
        LD   VC, 5              ; ignore keys for 5 frames
        RET

draw_cursor:                    ; 8x8 frame around cell (V3, V4)
        LD   V9, V3
        MUL  V9, V7             ; x = column * 8          <-- 8XY8
        LD   VA, V4
        MUL  VA, V7             ; y = row * 8             <-- 8XY8
        ADD  VA, 8              ;     + 8 (below the score)
        LD   I, cursor_sprite
        DRW  V9, VA, 8
        RET

; ---------------------------------------------------------------- whack
whack:
        LD   VC, 8
        SE   V3, V5             ; cursor on the mole?
        RET
        SE   V4, V6
        RET
        LD   V0, 4              ; hit! short beep
        LD   ST, V0
        CALL draw_score         ; erase old score
        ADD  V8, 1
        CALL draw_score         ; draw new score
        CALL draw_mole          ; erase the mole
        CALL new_mole
        RET

; ---------------------------------------------------------------- mole
new_mole:                       ; random cell + lifetime, then draw it
        RND  V0, 0xFF
        LD   V1, 8
        MUL  V0, V1             ; VF = (rand * 8) >> 8 = 0..7   <-- 8XY8
        LD   V5, VF
        RND  V0, 0xFF
        LD   V1, 3
        MUL  V0, V1             ; VF = (rand * 3) >> 8 = 0..2   <-- 8XY8
        LD   V6, VF
        ; lifetime VD = 90 - 2 * score frames, but at least 25
        LD   VD, 90
        LD   V0, V8
        ADD  V0, V8             ; V0 = 2 * score (VF = carry)
        SE   VF, 0
        JP   fastest
        SUB  VD, V0             ; VF = 1 if no borrow
        SE   VF, 1
        JP   fastest
        LD   V0, VD
        LD   V1, 25
        SUB  V0, V1             ; VF = 0 if VD < 25
        SE   VF, 0
        JP   draw_mole
fastest:
        LD   VD, 25
draw_mole:                      ; 6x6 mole inside cell (V5, V6)
        LD   V9, V5
        MUL  V9, V7             ; x = column * 8          <-- 8XY8
        ADD  V9, 1
        LD   VA, V6
        MUL  VA, V7             ; y = row * 8             <-- 8XY8
        ADD  VA, 9
        LD   I, mole_sprite
        DRW  V9, VA, 6
        RET

; ---------------------------------------------------------------- score
draw_score:                     ; 3 decimal digits at (1, 1); XOR draw
        LD   I, digits
        LD   B, V8              ; hundreds, tens, ones -> memory
        LD   V2, [I]            ; -> V0, V1, V2
        LD   V9, 1
        LD   VA, 1
        LD   F, V0
        DRW  V9, VA, 5
        ADD  V9, 5
        LD   F, V1
        DRW  V9, VA, 5
        ADD  V9, 5
        LD   F, V2
        DRW  V9, VA, 5
        RET

; ---------------------------------------------------------------- data
cursor_sprite:
        db 0b11111111
        db 0b10000001
        db 0b10000001
        db 0b10000001
        db 0b10000001
        db 0b10000001
        db 0b10000001
        db 0b11111111
mole_sprite:
        db 0b01111000
        db 0b10110100
        db 0b11111100
        db 0b11001100
        db 0b01111000
        db 0b00110000
digits:
        db 0, 0, 0

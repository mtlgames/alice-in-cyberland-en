; Subtitles for the voiced EVENT cutscenes, appended to EVENT.BIN (docs/re/voices.md).
; tools/voicesubs.py assembles this and points six calls of EVENT.BIN at the three jumps below.
; The text, glyphs and packet buffer sit behind the cutscene script, in the block tools/voicesubs.py adds to I_CMDnn.BIN.
.psx
.create "event_subs.bin", 0x8009A24C

DrawOTag  equ 0x8004153C
LoadImage equ 0x80041200
VSync     equ 0x8003B218
PlayClip  equ 0x8002BEF0; a0: clip id = start it, "\" = stop, 0 = poll
STATE     equ 0x80049654  ; clip player: 5 = sounding
BLOCK     equ 0x801EF000  ; RECT, then pointers: atlas, glyphs (biased to character 0), packets; cues at +0x20

  j     voice
  nop
  j     draw
  nop
  j     stop
  nop

vars:                     ; loaded with the overlay, so zero at every cutscene
  .word 0                 ; +0  first cue of the clip, 0 = none
  .word 0                 ; +4  cue the packets hold
  .word 0                 ; +8  1 once the clip sounds
  .word 0                 ; +12 VSync count at that moment

; the script starts a clip: a0 = id, upper case, NUL padded when 7 long
voice:
  addiu sp, sp, -0x18
  sw    ra, 0x14(sp)
  jal   PlayClip
  sw    a0, 0x10(sp)
  li    a0, BLOCK
  lw    a1, 8(a0)
  jal   LoadImage         ; every time: nothing guards that corner of VRAM
  nop
  lw    a0, 0x10(sp)
  li    v1, vars
  lw    t0, 0(a0)
  lw    t1, 4(a0)
  sw    zero, 0(v1)
  sw    zero, 4(v1)
  sw    zero, 8(v1)
  li    v0, BLOCK + 0x20
@@cue:
  lw    t2, 0(v0)
  lw    t3, 4(v0)
  beqz  t2, @@done
  nop
  bne   t2, t0, @@next
  nop
  beq   t3, t1, @@found
  nop
@@next:
  b     @@cue
  addiu v0, v0, 16
@@found:
  sw    v0, 0(v1)
@@done:
  lw    ra, 0x14(sp)
  nop
  jr    ra
  addiu sp, sp, 0x18

; the scene is over
stop:
  li    v1, vars
  j     PlayClip
  sw    zero, 0(v1)

; in place of the frame's last DrawOTag
draw:
  addiu sp, sp, -0x28
  sw    ra, 0x24(sp)
  sw    s0, 0x20(sp)
  sw    s1, 0x1C(sp)
  jal   DrawOTag
  sw    s2, 0x18(sp)
  li    s0, vars
  lw    s1, 0(s0)
  lw    t1, 8(s0)
  beqz  s1, @@out
  li    t2, 5
  bnez  t1, @@time
  li    t0, STATE
  lw    t0, 0(t0)
  nop
  bne   t0, t2, @@out
  nop
  jal   VSync
  li    a0, -1
  li    t0, 1
  sw    t0, 8(s0)
  sw    v0, 12(s0)
@@time:
  jal   VSync
  li    a0, -1
  lw    t0, 12(s0)
  move  s2, s1
  subu  v0, v0, t0        ; frames since the clip began to sound
@@cue:
  lhu   t0, 8(s2)
  lhu   t1, 10(s2)
  sltu  t2, v0, t0
  bnez  t2, @@next
  sltu  t2, v0, t1
  bnez  t2, @@found
  nop
@@next:
  addiu s2, s2, 16
  lw    t0, 0(s2)
  lw    t1, 0(s1)
  lw    t2, 4(s2)
  lw    t3, 4(s1)
  bne   t0, t1, @@out
  nop
  beq   t2, t3, @@cue
  nop
  b     @@out
  nop
@@found:
  lw    t0, 4(s0)
  nop
  beq   t0, s2, @@show
  nop
  sw    s2, 4(s0)
  jal   build             ; the frame began with DrawSync, so the old packets are done with
  move  a0, s2
@@show:
  li    a0, BLOCK
  lw    a0, 16(a0)
  jal   DrawOTag
  nop
@@out:
  lw    ra, 0x24(sp)
  lw    s0, 0x20(sp)
  lw    s1, 0x1C(sp)
  lw    s2, 0x18(sp)
  jr    ra
  addiu sp, sp, 0x28

; a0 = cue. Text: rows of {x, y, characters, 0}, a row with y 0 ends it. All outlines first, then all letters.
build:
  li    t1, BLOCK
  lhu   t0, 12(a0)
  lw    a1, 16(t1)
  lw    a2, 12(t1)
  addu  t9, t0, t1
  li    a3, 0x7FD00000    ; CLUT at (256, 511); the letters' one is 16 pixels on
  li    v1, 2
@@pass:
  move  t0, t9
@@row:
  lbu   t1, 0(t0)
  lbu   t2, 1(t0)
  addiu t0, t0, 2
  beqz  t2, @@passed
  nop
@@char:
  lbu   t3, 0(t0)
  addiu t0, t0, 1
  beqz  t3, @@row
  sll   t3, t3, 3
  addu  t3, a2, t3        ; {u, v, w, h, y, advance, texture page, x}
  lbu   t4, 3(t3)
  lbu   t5, 2(t3)
  beqz  t4, @@advance
  lbu   t6, 6(t3)
  addiu t7, a1, 24
  sll   t8, t7, 8
  srl   t8, t8, 8
  lui   v0, 0x0500
  or    t8, t8, v0
  sw    t8, 0(a1)         ; five words, link to the next packet
  li    v0, 0xE1000400
  or    v0, v0, t6
  sw    v0, 4(a1)         ; texture page
  li    v0, 0x65808080
  sw    v0, 8(a1)         ; sprite, texture colours as they are
  lbu   v0, 4(t3)
  lbu   t8, 7(t3)
  addu  v0, v0, t2
  sll   v0, v0, 16
  addu  t8, t8, t1
  or    v0, v0, t8
  sw    v0, 12(a1)
  lhu   v0, 0(t3)
  sll   t8, t4, 16
  or    v0, v0, a3
  sw    v0, 16(a1)
  or    t8, t8, t5
  sw    t8, 20(a1)
  move  a1, t7
@@advance:
  lbu   t6, 5(t3)
  b     @@char
  addu  t1, t1, t6
@@passed:
  addiu v1, v1, -1
  lui   t8, 1
  bnez  v1, @@pass
  addu  a3, a3, t8
  li    t8, 0x05FFFFFF    ; the last packet ends the list
  jr    ra
  sw    t8, -24(a1)

.close

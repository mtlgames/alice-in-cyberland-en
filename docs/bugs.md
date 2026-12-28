# Bugs from the phase 9 agent playtest

Sessions: `work/playtest/p1`..`p7` (p1 Part 1 from boot, p2..p6 the later parts from chapter-start states, p7 ending
and menus). A warp-made savestate is only good inside its scene (`warp.lua`'s return hook is not in it): the game
exception at pc 8008A9E0 past a scene's end is the harness, and the same on the original disc.

- [x] Extra Part, locker letter: stray mark after "Yuka Imai" (fixed: the last stroke of the Japanese erased)
- [x] Ending, "2D Graphics" credits page ran off the screen (fixed: split into two pages, `tests/test_insert.py`)
- [x] Part 5, ID card said "MoI" (fixed: "Ministry of Information" spelled out)
- [x] Prologue movie: specks under "Tokyo, 21st Century" (fixed: the Japanese caption's drop shadow erased too)
- [x] waived: the MESSAGE window title sits close to the title-bar icons; it fits and reads
- [x] waived: the title logo keeps its Japanese art above the game's own English (D5)
- [x] waived: choice rows are spaced wider than dialogue: the game's fixed-width cells
- [x] waived: a page of more than three rows scrolls, and the speaker's name with it: the original's own scroll codes
- [x] waived: P3S010A "me, Minazuki-san?" breaks early: the wrap keeps a last word from standing alone
- [x] waived: P5S151A's one-option choice shows the wrong line: the original disc does the same
- [x] waived: only the first row of a two-row credits heading is underlined: the underline comes with the section break,
  and one-row headings would run under the pictures
- [x] waived: exception at pc 8002804C after the copyright card of a warped ending: the original disc does the same
  (`docs/re/markers.md`)

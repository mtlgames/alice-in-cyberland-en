# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 5. Engine spike and marker build, not started (phase 4 extract passed 2026-12-28).
- **Done:**
  - Setup: emulator, BIOS, disc tools, hooks. The original disc boots, takes pad input and runs Lua headless. Keyboard input
    in the emulator's own window was not tried (unattended session).
  - Recon (`docs/re/text.md`, `graphics.md`): formats and drawn-text survey. Cast, terms, songs and staff from the web
    (`docs/re/game.md`); draft names in `glossary.md`.
  - Debug tool (`docs/re/engine.md`): `tools/debug/warp.lua` reaches all 131 scene packs, battles, maps, events, title
    menu, config, load, karaoke, DOKA, subtitle cards, game over and ending from a cold boot (179 scenes,
    `scenes.tsv`); `tools/debug/viewer.lua` shows a pack's strings in the game's own box. A full regen takes ~12 min.
  - Identity build: `tools/build.py` (`--identity` = byte-identical to the dump). Patches go in `build.patch()`
    (ALICE.PAC files, nested packs recursed; `pac.pack`).
  - Extract: `tools/extract.py` -> `script/` (2,227 entries: 1,868 scene, 62 overlay Shift-JIS, 120 karaoke lines, 177
    staff roll). `tests/test_extract.py` rebuilds every `.SCB` and `cSTR` byte for byte from each entry's `src`
    (`extract.scene_tokens`, `build_scb`, `cstr_encode` are the inserter's base).
- **Next:** phase 5: font/VWF choice and marker build. Screenshot the "Not yet seen" items in `docs/re/graphics.md`.
- **For phase 5:** advance words are per glyph (a row-down advance = line break, `[n]` in `jp`); delay words time the
  typing to the voice (put English pauses at punctuation). Still unread: how overlays draw Shift-JIS, `KARAOKE.BIN` line
  timing, staff-roll layout codes.
- **For phase 6:** karaoke and staff-roll `jp` use glyph-shared kana/kanji (カ/力). `[scroll]`/`[clear]` page choices are
  the inserter's to place; `[c16]`/`[c32]` must survive (choice separators/markers, **guess**).
- **For phase 8:** no save editor (no scene needed one); build one if stress saves turn out to need it. The viewer has
  not been run over every pack; pass `START` until `VIEW_DONE`. No warp yet for a karaoke song playing. Confirm on battle
  shots that the `MOJI00.TIM` kanji never appear.
- **Open bugs:** none
- **Waiting on the user:** nothing

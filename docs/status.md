# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 6. Translate, not started. Phase 5 passed 2026-12-28.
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
  - Engine spike and marker disc (`docs/re/markers.md`, `docs/boxes.tsv`). `python -X utf8 tools/markers.py check`
    builds `build/markers.cue`, measures 15 groups, checks ink in PCSX screenshots and runs boxes.py. The normal
    build still needs English insertion in phase 7. All generated shots are under `work/qa/markers/`.
- **Next:** phase 6. Adapt batches.py, update the glossary and briefs, translate and review the script and the drawn
  text survey (including `docs/re/graphics-stills.tsv`). Use codex for independent review per harness.
- **For phase 6:** Skip layout-only sys.055 and staff.174. Keep [c16] between options and [c32] after the number
  where present. All 42 [c16] entries are choices regardless of JSON box. Reflow dialogue, including [n], [scroll]
  and [clear], in the inserter. Check P1S190A.01A19010's speaker split. Karaoke and staff names can share glyphs
  (カ/力). The pair fonts and short system slots may need more engine work for full names. See the marker notes.
- **For phase 8:** no save editor (no scene needed one); build one if stress saves turn out to need it. The viewer has
  not been run over every pack. Pass `START` until `VIEW_DONE`. Song and sound-test routes are in `tools/marker_tour.py`.
  Confirm on battle shots that the `MOJI00.TIM` kanji never appear.
- **Open bugs:** Debug ending warp pauses at PC 8002804C after the credits on both original and marker discs
  (around 17,120 frames). Stop this warp at 15,800. Verify the natural return separately in phase 8.
- **Waiting on the user:** nothing

# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check: not started. Phase 6 passed 2026-12-28.
- **Done:**
  - Setup: emulator, BIOS, disc tools, hooks. The original disc boots, takes pad input and runs Lua headless. Keyboard input
    in the emulator's own window was not tried (unattended session).
  - Recon (`docs/re/text.md`, `graphics.md`): formats and drawn-text survey. Cast, terms, songs and staff from the web
    (`docs/re/game.md`).
  - Debug tool (`docs/re/engine.md`): `tools/debug/warp.lua` reaches all 131 scene packs, battles, maps, events, title
    menu, config, load, karaoke, DOKA, subtitle cards, game over and ending from a cold boot (179 scenes,
    `scenes.tsv`); `tools/debug/viewer.lua` shows a pack's strings in the game's own box. A full regen takes ~12 min.
  - Identity build: `tools/build.py` (`--identity` = byte-identical to the dump). Patches go in `build.patch()`
    (ALICE.PAC files, nested packs recursed; `pac.pack`).
  - Extract: `tools/extract.py` -> `script/`. `tests/test_extract.py` rebuilds every `.SCB` and `cSTR` byte for byte from
    each entry's `src` (`extract.scene_tokens`, `build_scb`, `cstr_encode` are the inserter's base).
  - Engine spike and marker disc (`docs/re/markers.md`, `docs/boxes.tsv`): `tools/markers.py check`.
  - Translation: 2,227 entries, lint clean. codex reviewed all 15 batches, then all 7 chapters twice; every finding is
    applied or waived (`docs/polish.md`). The chapters' last fixes were not reviewed a third time.
  - Drawn text: 40 pictures and 3 movie captions in English (`tools/draw.py`, `gfx/list.tsv`, `docs/re/graphics.md`),
    looked at zoomed in, none seen in the game yet.
  - `python -X utf8 tools/translated.py` proves all three. It needs `work/` (story verdicts, drawn pictures); after a
    fresh clone run `tools/gfx.py export` and `tools/draw.py`, and redo the story pass.
- **Next:** phase 7. Insert the script in `build.patch()`, then write the picture importers: TIM, FA2 (LZSS) and tpk (Huffman)
  packers, MDEC encoder for `.BS` stills and the 3 `.STR` files. Apply `gfx/rects.tsv`.
- **For phase 7:** Skip layout-only sys.055 and staff.174. Keep [c16] between options and [c32] after the number
  where present. All 42 [c16] entries are choices regardless of JSON box. Reflow dialogue, including [n], [scroll]
  and [clear], in the inserter. Check P1S190A.01A19010's speaker split. The pair fonts and short system slots may need
  more engine work for full names. After any script edit: `batches.py chapters`, `qa_gate.py init`, new verdicts.
  Review fixes go through `tools/spread.py` + `batches.py fix`; spread also changes twins of a line, so read its output.
- **For phase 8:** no save editor (no scene needed one); build one if stress saves turn out to need it. The viewer has
  not been run over every pack. Pass `START` until `VIEW_DONE`. Song and sound-test routes are in `tools/marker_tour.py`.
  Confirm on battle shots that the `MOJI00.TIM` kanji never appear. Look closely at the menu labels (`CON0000.TIM`), the
  rotated tutorial strips and "Round" in the janken game.
- **Open bugs:** Debug ending warp pauses at PC 8002804C after the credits on both original and marker discs
  (around 17,120 frames). Stop this warp at 15,800. Verify the natural return separately in phase 8.
- **Waiting on the user** (nothing blocks):
  - Are the kept pictures fine (D11)?
  - 恵城, the school in the class mail picture, is read "Keijo" by guess. Is there an official reading?

# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check: text is in the build, pictures and movies are not. Phase 6 passed 2026-12-28.
- **Phase 7 so far:** `tools/insert.py` (run by `tools/build.py`) puts in the script, lyrics, staff roll and system
  strings; `tests/test_insert.py`. Track names and save titles that outgrew their slots are moved; the save code's
  fixed-length title copies are rewritten in all four overlays (checked in unicorn, **no real save made yet**).
  KARAOKE's font staging buffer is doubled (up to 224 cells); VRAM below it (y 384-438) is **not proven free**: one
  frame per song looked right. `python -X utf8 tools/marker_tour.py` shoots the layouts on the English disc into
  `work/qa/en/`: dialogue, choices, sound test, karaoke and staff roll looked right.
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
  - Translation: 2,227 script entries and 193 timed movie subtitles (`script/movie/`, `docs/re/movies.md`), lint clean. codex
    reviewed every batch and gave all 7 chapters `ok` in their final wording; its last notes are waived with reasons
    (`docs/polish.md`), among them one Important: the wording of S6A.13, which the sound does not settle. Three speech models heard the movie Japanese and the cue times come from the sound
    (`tools/listen.py`); **no person has listened to it**. `movies.md` lists the doubtful lines, and reviewers see the doubts.
  - Drawn text: all 1,542 pictures and movies ruled on (`gfx/survey.tsv`); the Japanese ones are drawn in English or kept with
    a reason (`tools/draw.py`, `gfx/list.tsv`, `docs/re/graphics.md`). Looked at zoomed in, none seen in the game yet.
  - `python -X utf8 tools/translated.py` proves all of it, and fails on missing English, on any line changed since its story
    review and on a forgotten picture (`tests/test_translated.py`). It needs `work/` (story verdicts, drawn pictures);
    after a fresh clone run `tools/gfx.py export` and `tools/draw.py`, and redo the story pass.
- **Open review finding (Important, phase 6 review r3):** nobody has checked the movie transcripts by ear. No agent can;
  not waived. Say so in the release README's known limits unless a Japanese speaker has checked them by then.
- **Next:** phase 7, the pictures. Write the importers: TIM, FA2 (LZSS) and tpk (Huffman)
  packers, MDEC encoder for `.BS` stills and `.STR` movies. Apply `gfx/rects.tsv`. Burn the subtitles into the 16 movies of
  `script/movie/`, clear of the location captions in PROLOGUE and S0A.
- **For phase 7:** `docs/polish.md` and the one-command gate (`status.json` phase 7 `check`, not written yet) close it.
  After any script edit: `batches.py chapters`, `tools/review.py story` on the changed
  chapters, `qa_gate.py init`, `qa_gate.py verdict`. `tools/draw.py check` redraws every picture and fails if a saved one is
  stale or changed outside `gfx/bounds.tsv`; after a meant change, look at it beside the original and update its row.
  Review fixes go through `tools/spread.py` + `batches.py fix`; spread also changes twins of a line, so read its output.
- **For phase 8:** no save editor (no scene needed one); build one if stress saves turn out to need it. The viewer has
  not been run over every pack. Pass `START` until `VIEW_DONE`. Song and sound-test routes are in `tools/marker_tour.py`.
  Confirm on battle shots that the `MOJI00.TIM` kanji never appear. Look closely at the menu labels (`CON0000.TIM`), the
  rotated tutorial strips and "Round" in the janken game.
- **Open bugs:** Debug ending warp pauses at PC 8002804C after the credits on both original and marker discs
  (around 17,120 frames). Stop this warp at 15,800. Verify the natural return separately in phase 8.
- **Waiting on the user** (nothing blocks):
  - Are the kept pictures (D11, D12) and the subtitled movies and opening song (D13) fine?
  - Could a Japanese speaker listen to the seven doubtful movie lines in `docs/re/movies.md`? S6A.13 needs it most.
  - 恵城, the school in the class mail picture, is read "Keijo" by guess. Is there an official reading?

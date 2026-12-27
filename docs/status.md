# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 8. QA in the emulator: not started. Phase 7 passed 2026-12-28 (`python -X utf8 tools/inserted.py`: tests,
  lint, phase 6 checks, build, disc compared with the original). Its review findings are fixed: `sys.062` "Formatting..."
  added (unseen in game), code writes checked against `tools/ranges.tsv` with a write log, disc checked by part and movie
  frame, movie cache keyed on source, code, fonts and output. Second review's 3 Important findings fixed: the built text is
  read back off the disc (`tools/textcheck.py`: every system-string reference, slot scan with `tools/jp_known_*.txt`, scene,
  lyric and credit records), and `tests/conftest.py` unpacks the disc before collection. Its Minor one is open (measured-box
  check still marker-only; `docs/re/markers.md` says 2,225 entries, now 2,226).
- **On the disc:** script, lyrics, staff roll, system strings, all redrawn pictures, 17 subtitled or recaptioned movies.
  Seen on a cold boot of the English build: dialogue, choices, sound test, karaoke, staff roll (`tools/marker_tour.py`),
  PROLOGUE with subtitles, chapter card 1, the janken title screen. **Every other picture and movie is unseen in game.**
  Save titles: checked in unicorn, **no real save made yet**. KARAOKE's doubled font staging buffer: the VRAM below it
  (y 384-438) is **not proven free**, one frame per song looked right.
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
  - Translation: 2,228 script entries and 193 timed movie subtitles (`script/movie/`, `docs/re/movies.md`), lint clean. codex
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
- **Next:** phase 8. Warp to every redrawn picture (`gfx/list.tsv`) and shoot it zoomed: the palette the game uses can
  differ from the file's first one (it did for both janken 4 bpp sheets), so check `CON0000.TIM`, `KARA_SPR.TIM`,
  `MAP0000.TIM` and the janken in-match calls and tutorial especially. Play a few movies late in the game.
- **After any script or picture edit:** `batches.py chapters`, `tools/review.py story` on the changed chapters,
  `qa_gate.py init`, `qa_gate.py verdict`. `tools/draw.py check` redraws every picture and fails if a saved one is
  stale or changed outside `gfx/bounds.tsv`; after a meant change, look at it beside the original and update its row.
  Review fixes go through `tools/spread.py` + `batches.py fix`; spread also changes twins of a line, so read its output.
  A redrawn janken block must fit its old bytes (`tools/pictures.py` says by how much it does not).
- **Also for phase 8:** the P1S190A speaker box (`docs/polish.md`); no save editor (no scene needed one); build one if stress saves turn out to need it. The viewer has
  not been run over every pack. Pass `START` until `VIEW_DONE`. Song and sound-test routes are in `tools/marker_tour.py`.
  Confirm on battle shots that the `MOJI00.TIM` kanji never appear. Look closely at the menu labels (`CON0000.TIM`), the
  rotated tutorial strips and "Round" in the janken game.
- **Open bugs:** Debug ending warp pauses at PC 8002804C after the credits on both original and marker discs
  (around 17,120 frames). Stop this warp at 15,800. Verify the natural return separately in phase 8.
- **Waiting on the user** (nothing blocks):
  - Are the kept pictures (D11, D12) and the subtitled movies and opening song (D13) fine?
  - Could a Japanese speaker listen to the seven doubtful movie lines in `docs/re/movies.md`? S6A.13 needs it most.
  - 恵城, the school in the class mail picture, is read "Keijo" by guess. Is there an official reading?

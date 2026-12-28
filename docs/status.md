# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Release: passed 2026-12-28 (`python -X utf8 tools/release.py --version 1.0 --force`; v1.0 zip in
  `release/`, not published). All phases done. Phase 9 found 12 sprite windows the picture survey had missed (now
  redrawn), a credits page taller than the screen and a caption shadow; agent playtests are in `docs/bugs.md`.
- **On the disc:** script, lyrics, staff roll, system strings, all redrawn pictures, 17 subtitled or recaptioned movies. All
  of it was seen in game from cold boots, beside the same shots of the original (codex reviewed the sheets). Exceptions:
  - no player can reach these: `EMER00.TIM`, `AD_39.BS`, `AD_116B.BS`, `SALES.TIM`, `TITLE3.TIM` (`docs/re/graphics.md`) and
    the pack P5S151A, whose question shows the wrong line on the original disc too;
  - no whole playthrough yet: scenes were warped to, one by one. KARAOKE's doubled font staging buffer: the VRAM below it
    (y 384-438) is not proven free, but all three songs ran to their end and looked right.
- **Done:**
  - Setup: emulator, BIOS, disc tools, hooks. Recon: `docs/re/text.md`, `graphics.md`, `game.md`.
  - Debug tool (`docs/re/engine.md`): `tools/debug/warp.lua` reaches all 131 scene packs, battles, maps, events, menus, songs,
    chapter cards, game over and ending from a cold boot (`scenes.tsv`); `tools/debug/viewer.lua` shows a pack's strings;
    `tools/debug/play.lua` plays from New Game to a real save on the first map.
  - Build (`tools/build.py`), extraction (`tools/extract.py`), insertion (`tools/insert.py`, `tools/pictures.py`).
  - Translation: 2,228 script entries, 193 timed movie subtitles (`docs/re/movies.md`), lint clean, all 7 chapters reviewed
    `ok`; waived notes in `docs/polish.md`. Three speech models heard the movie Japanese; **no person has listened to it**.
  - Voiced event scenes (2026-12-28): the 31 EVENT cutscenes speak and the original shows no text; 343 subtitles in
    `script/voice`, drawn by a routine added to EVENT.BIN (`docs/re/voices.md`). `tools/voicetour.py run` plays them all.
    Transcribed by the same three speech models; **no person has listened to it**.
  - Drawn text: all 1,820 pictures and movies ruled on (`gfx/survey.tsv`, `gfx/list.tsv`, `tools/draw.py`).
  - Saves: a save made in play loads on both discs. `tools/tour.py` makes two stress cards from it, with all six chapter
    names in the load list. A save made after a warp has an empty slot table and answers "Access failed", on the original too.
- **QA tour** (`tools/tour.py`, order in its docstring): a full run is ~250 jobs and 35 minutes a disc; a job is skipped
  while what it depends on is unchanged. Then `qa_gate.py init ... --glob "*.png" --build build/alice_en.bin` (without the
  glob it leaves sheets out), `qa_gate.py todo`, `vqa.py codex`. Rulings for the reviewer: `docs/visual-qa-brief.md`.
  The base saves `work/saves/{en,jp}.mcd` are not in git; `play.lua` makes them again.
- **Open review finding (Important, phase 6 review r3):** nobody has checked the movie transcripts by ear. No agent can;
  not waived. Listed in the release README's known limits (`docs/release_readme.md`).
- **Open, Minor (phase 7 review r3):** the measured-box check runs on marker text only.
- **Next:** the user rules on D14, then publishes. The v1.0 zip in `release/` was rebuilt with the event scene subtitles.
- **After any script or picture edit:** `batches.py chapters`, `tools/review.py story` on the changed chapters,
  `qa_gate.py init`, `qa_gate.py verdict`. `tools/draw.py check` redraws every picture and fails if a saved one is
  stale or changed outside `gfx/bounds.tsv`; after a meant change, look at it beside the original and update its row.
  Review fixes go through `tools/spread.py` + `batches.py fix`; spread also changes twins of a line, so read its output.
  Any edit to `draw.py` or `pictures.py` renders all movies again (~5 minutes), so collect such edits.
- **Open bugs:** none known.
- **Waiting on the user** (nothing blocks):
  - **Before publishing:** the patch carries 124 MB, mostly re-encoded movie footage under the subtitles (D14). Publish it
    so, or drop the movie subtitles for a patch of about 10 MB?
  - Are the kept pictures (D11, D12) and the subtitled movies and opening song (D13) fine?
  - Could a Japanese speaker listen to the seven doubtful movie lines in `docs/re/movies.md`? S6A.13 needs it most.

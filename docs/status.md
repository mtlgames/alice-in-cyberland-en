# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon in progress (setup done 2026-12-28). No build yet.
- **Done:**
  - Setup: emulator, BIOS, disc tools, hooks. The original disc boots, takes pad input and runs Lua headless. Keyboard input
    in the emulator's own window was not tried (unattended session).
  - Recon so far (`docs/re/text.md`): ALICE.PAC unpacks; scene script format decoded, 1,868 strings roundtrip
    (`tools/scb.py`, `tests/test_scb.py`); 472 of 903 glyphs named from the writers' comments (`tools/crib.py`).
  - Cast, terms, songs and staff from the web (`docs/re/game.md`); draft names in `glossary.md`.
- **Next (rest of phase 1):**
  1. Name the other 431 glyphs: labelled zoomed sheets of `ALICE13.FNT` + script context -> `tbl/`.
  2. `.GG` bytecode: how it calls text keys, choices (commands 16 and 32), scene jumps. Phase 2's warp needs it too.
  3. Text outside the scene packs: BATTLE.EXE, STATUS.FA, KARAOKE, SUBT, ENDING, DOKA, CSEL, memory-card messages.
  4. FA2 decompressor. Graphics-text survey into `docs/re/graphics.md`: TIMs (MENU, TITLE, EYE, MOJI00, MAP), BS stills,
     movies with text (the intro shows 「21世紀、東京」), battle textures.
  5. Free space: scene-pack load buffer size, room for extra glyphs in the font.
- **Open bugs:** none
- **Waiting on the user:** nothing

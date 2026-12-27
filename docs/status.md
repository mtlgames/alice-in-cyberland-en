# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool not started (phase 1 recon passed 2026-12-28). No build yet.
- **Done:**
  - Setup: emulator, BIOS, disc tools, hooks. The original disc boots, takes pad input and runs Lua headless. Keyboard input
    in the emulator's own window was not tried (unattended session).
  - Recon (`docs/re/text.md`, `graphics.md`): scene script format (1,868 strings roundtrip), all 903 glyphs in
    `tbl/font.txt` (`tools/dump.py` -> `work/script_jp.tsv`), decoders for TIM, FA2/MBD, BS/STR and tpk, drawn-text survey.
  - Cast, terms, songs and staff from the web (`docs/re/game.md`); draft names in `glossary.md`.
- **Next (phase 2, debug tool):**
  1. `.GG` bytecode: how it calls text keys, choices (commands 16 and 32), scene jumps. The warp needs it.
  2. Warp + `tools/debug/scenes.tsv`, string viewer, `scene_states.py regen`.
  3. Screenshot the "Not yet seen" items in `docs/re/graphics.md` once reachable.
- **For phase 4 (extract):** text not mapped yet: BATTLE.EXE move names (`MOJI00.TIM` kanji), karaoke lyrics, staff roll
  (`sroll.tpk` `cSTR`), memory-card messages (Shift-JIS, four overlays).
- **Open bugs:** none
- **Waiting on the user:** nothing

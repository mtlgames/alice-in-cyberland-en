# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 4. Extract not started (phase 3 identity build passed 2026-12-28).
- **Done:**
  - Setup: emulator, BIOS, disc tools, hooks. The original disc boots, takes pad input and runs Lua headless. Keyboard input
    in the emulator's own window was not tried (unattended session).
  - Recon (`docs/re/text.md`, `graphics.md`): scene script format (1,868 strings roundtrip), all 903 glyphs in
    `tbl/font.txt` (`tools/dump.py` -> `work/script_jp.tsv`), decoders for TIM, FA2/MBD, BS/STR and tpk, drawn-text survey.
  - Cast, terms, songs and staff from the web (`docs/re/game.md`); draft names in `glossary.md`.
  - Debug tool (`docs/re/engine.md`): `tools/debug/warp.lua` reaches all 131 scene packs, battles, maps, events, title
    menu, config, load, karaoke, DOKA, subtitle cards, game over and ending from a cold boot (179 scenes,
    `scenes.tsv`); `tools/debug/viewer.lua` shows a pack's strings in the game's own box. A full regen takes ~12 min.
  - Identity build: `tools/build.py` (`--identity` = byte-identical to the dump; `tests/test_identity.py`). Patches go
    in `build.patch()` (ALICE.PAC files, nested packs recursed; `pac.pack`); built image boots (smoke ok).
- **Next:**
  1. Phase 4: extract text to `script/` with a roundtrip test.
  2. Screenshot the "Not yet seen" items in `docs/re/graphics.md` (now reachable with the warp).
- **For phase 4 (extract):** text not mapped yet: BATTLE.EXE move names (`MOJI00.TIM` kanji), karaoke lyrics, staff roll
  (`sroll.tpk` `cSTR`), memory-card messages (Shift-JIS, four overlays).
- **For phase 8:** no save editor (no scene needed one); build one if stress saves turn out to need it. The viewer has
  not been run over every pack; pass `START` until `VIEW_DONE`. No warp yet for a karaoke song playing.
- **Open bugs:** none
- **Waiting on the user:** nothing

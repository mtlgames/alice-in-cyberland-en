# Skill gotchas

- references/emulator-qa.md (Debug tool): `scene_states.py` proves a scene with one flag byte; when a scene's identity is a
  string, compare it in warp.lua and give the TSV a dummy `0=0`.
- references/pipeline.md (Extract): `str.isprintable()` is False for U+3000, so a printable-only filter drops every
  Shift-JIS string padded with ideographic spaces (memory-card messages).
- references/platform-ps1.md: PCSX-Redux exec breakpoints can rewrite registers (`PCSX.getRegisters().GPR.n.v0 = x`), so a
  warp can swap a script interpreter's handler at its dispatch `jalr` with no ROM patch.

# Skill gotchas

- references/graphics.md (Survey): a survey read from thumbnails marked 12 sprite pages with whole Japanese windows
  "none", and QA passed them. Re-read every exported picture at full size with a second reader (`tools/resurvey.py`).
- references/platform-ps1.md: PCSX-Redux savestates hold VRAM in protobuf field 5.3 (first 1 MiB); grepping the assets for
  a row of its bytes finds the file behind a picture on screen.
- references/emulator-qa.md (Agent playtest): a warp-made `--state` is only good inside its scene; past the end it throws
  a game exception, because the warp script's return hook is not loaded.

- references/emulator-qa.md (Debug tool): `scene_states.py` proves a scene with one flag byte; when a scene's identity is a
  string, compare it in warp.lua and give the TSV a dummy `0=0`.
- references/pipeline.md (Extract): `str.isprintable()` is False for U+3000, so a printable-only filter drops every
  Shift-JIS string padded with ideographic spaces (memory-card messages).
- references/platform-ps1.md: PCSX-Redux exec breakpoints can rewrite registers (`PCSX.getRegisters().GPR.n.v0 = x`), so a
  warp can swap a script interpreter's handler at its dispatch `jalr` with no ROM patch.
- references/emulator-qa.md (Debug tool): swapping the first movie for an ending verifies the roll, but continuing the
  substituted op past its return paused PCSX at PC 8002804C on both original and marker discs. End this warp after
  the last credit (15,800 frames). Test the real return path through the story.
- references/translation.md (Voiced FMV): faster-whisper's cue times ran 0.5 s early on 97 checked lines and it invented a
  "thank you" over music. Check each line with a second model family (anime-whisper, and a CTC model such as reazon wav2vec2):
  compare rival readings by likelihood, and take the times from CTC forced alignment.
- references/pipeline.md §Checks (PS1): unicorn prints a Windows "access violation" trace under pytest while the tests still pass; read the exit code.
- platform-ps1.md: a tpk/TIM palette read a few bytes off still renders plausibly; compare an in-game shot of the original with the exported PNG before redrawing.
- platform-ps1.md: `.STR` movies re-encode well with a small numpy MDEC v2 encoder (qscale search per frame, keep sector count); ffmpeg `psxstr` verifies it.

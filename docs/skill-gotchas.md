# Gotchas for the skill (one line each: reference file, then the fact)

- setup.md: `fetch_emu.py` takes one target per call; `fetch_emu.py pcsx psx-bios ...` fails with "unrecognized arguments", though SKILL.md Step 0 reads as if several work.
- platform-ps1.md: a scene file can keep the writers' Shift-JIS lines (`// speaker:text`) beside a script coded as glyph numbers; aligning the two names most of the glyph table without OCR.
- platform-ps1.md: to find an overlay's load base, match the gaps between its out-of-EXE `jal` targets with the gaps between its function prologues; counting string references alone gave several tied wrong answers.

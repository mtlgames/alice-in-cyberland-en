# Alice in Cyberland (PS1) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json; other agents: the SKILL.md in the folder `python tools/skill.py` prints). `python -X utf8 tools/skill.py <script.py> ...` runs a skill script. Read it before ROM, text or QA work.

## Commands (run from repo root)
- Unpack:   `tools/mkpsxiso/mkpsxiso-2.30-win64/dumpsxiso.exe -x work/disc/tree -s work/disc/layout.xml "rom/Alice in Cyberland (Japan).cue"`, then `python -X utf8 tools/pac.py unpack work/disc/tree/ALICE.PAC work/pac`
- Extract:  `python -X utf8 tools/extract.py` -> `script/` (keeps `en`; codec for insertion lives there too)
- Build:    `python -X utf8 tools/build.py` -> `build/alice_en.bin` + `.cue` (checks the dump against `rom.sha1` first; `--identity` = no patches, must equal the original)
- Markers:  `python -X utf8 tools/markers.py check` -> `build/markers.cue`, cold boots and width gate (`docs/re/markers.md`, `docs/boxes.tsv`)
- Script:   `python -X utf8 tools/batches.py lint`; fixes: `tools/spread.py`, then `batches.py fix`. Pictures: `python -X utf8 tools/gfx.py export`, `tools/draw.py`. All of phase 6: `tools/translated.py`; phase 7 (build + disc compare): `tools/inserted.py`
- QA tour:  `python -X utf8 tools/tour.py run`, `view`, `sheets` (also `--jp`; order in its docstring); phase 8: `tools/toured.py`
- Check:    `python -X utf8 tools/check.py`  (tests + lint; the pre-commit hook runs this)
- Smoke:    `python -X utf8 tools/skill.py emu.py build/alice_en.cue --out work/qa/smoke --frames 2400 --smoke`
- Warp:     `python -X utf8 tools/skill.py emu.py <cue> --out work/qa/warp --debugger --script tools/debug/warp.lua --var "SCENE='P1S020A'" --frames 1500 --sheet` (names: `tools/debug/scenes.tsv`; add `--script tools/debug/viewer.lua --var START=0 --mash 60 --mash-key circle` to show that pack's strings)
- Scenes:   `python -X utf8 tools/skill.py scene_states.py regen tools/debug/scenes.tsv --rom <cue> --warp tools/debug/warp.lua --out work/states --jobs 8 --frames 1800 --debugger`
- Release:  `python -X utf8 tools/release.py` (written in phase 9; patch + verify; never publish without the user)
- Fresh clone: `git config core.hooksPath tools/hooks`; `python tools/skill.py fetch_emu.py <pcsx|psx-bios|mkpsxiso|armips|xdelta3>`, one target per call

## Paths
- Original disc: `rom/Alice in Cyberland (Japan).bin` + `.cue` (gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`). Emulator: `tools/pcsx/` (PCSX-Redux QA fork, release qa-3, https://github.com/mtlgames/pcsx-redux/releases/tag/qa-3; gitignored). BIOS: `tools/bios/scph5500.bin`. Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/` (JSON). Tables: `tbl/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose: their short tool list cuts each agent's start-up context from ~43k to ~9k tokens.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- Every overlay `.BIN` loads at `0x80089E60`; all text codes are glyph numbers in `ALICE13.FNT`, not Shift-JIS (`docs/re/text.md`).

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.

# Alice in Cyberland English translation

Unofficial English fan translation of **Alice in Cyberland** (ありす イン サイバーランド; PlayStation, Glams, 1996,
SLPS-00636): the source text and tools that build the patch.

This repository holds no game data you can play; you need your own dump of the Japanese game. Patch releases, when
published, are on the Releases page. How to apply one and what is known to be limited:
[`docs/release_readme.md`](docs/release_readme.md).

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue / story | Translated |
| Menus, battle, system messages | Translated |
| Title screen, graphics with text | Redrawn |
| Songs, voiced movies and event scenes (subtitles), credits roll | Translated |

## What's here

| Path | What it is |
|---|---|
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python tools: unpack, script codec, checks. |
| `tests/` | pytest suite (disc-dependent tests skip when the disc isn't unpacked). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Base disc

`rom/Alice in Cyberland (Japan).bin`: 597,330,384 bytes, SHA-1 `e4adfc633a6f2931fa224ef7a1798440d06ca7e4`,
MD5 `159e05f7fae792460cd0af4625dbd131`. The tools refuse any other dump (`rom.sha1`).

```sh
git clone https://github.com/mtlgames/alice-in-cyberland-en
cd alice-in-cyberland-en
python -X utf8 tools/check.py
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text is Glams' and is included only so the translation can be
checked against it. Alice in Cyberland is (c) Glams; this project is not affiliated with them. Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.

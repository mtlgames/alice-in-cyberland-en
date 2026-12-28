# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D9 are the owner's standing answers from the harness prompt (2026-12-28), not asked again for this game.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-28 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order (given name first) |
| D2 | 2026-12-28 | Romanization source for names | official art, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons |
| D3 | 2026-12-28 | Credits | stay Japanese, translate | English |
| D4 | 2026-12-28 | Abbreviations | engine work first (default), abbreviate | Skill default: engine work first |
| D5 | 2026-12-28 | Graphics text left in Japanese | none (default), list | Translate all of it; the original Japanese logo stays only if it has no official English version |
| D6 | 2026-12-28 | Specs and plans | need approval, pre-approved | Pre-approved: continue through every checkpoint |
| D7 | 2026-12-28 | Review agent | claude, codex, opencode, antigravity | codex, through the skill's `review_agent.py` / `vqa.py` |
| D8 | 2026-12-28 | Existing saves | - | None: build the debug tool |
| D9 | 2026-12-28 | Publishing | - | Commit and push to main after each phase. Never `gh release create`, never change repo visibility; stop at a verified release zip |
| D10 | 2026-12-28 | Rena/Lena, Lucia/Rucia | sources disagree (`docs/re/game.md`) | Agent's choice under D2: Rena and Lucia. The game's own files say `RENA_TMD`, `RENS00`, `LUS441`; the Lena/Rucia spellings come from one anime database |
| D11 | 2026-12-28 | Pictures kept as they are | redraw, keep | Agent's choice under D5, no owner answer yet: 11 stills whose signs can't be read or are English, `A06W0161.TIM` (specks). No readable Japanese is kept. Each has its reason in `gfx/list.tsv` |
| D12 | 2026-12-28 | `MOJI00.TIM` battle kanji | redraw, out of scope | Out of scope: its drawing routine never ran in 5 battles (`tools/debug/mojicheck.lua`), so no player sees it. If phase 8 ever shows it, redraw it (D5) |
| D13 | 2026-12-28 | Speech in movies | subtitles, none | Agent's choice under the skill's rule: English subtitles for all 15 movies that speak and for the opening song (`docs/re/movies.md`) |
| D14 | 2026-12-28 | Patch carries re-encoded movie footage | allow, drop movie subtitles | **No owner answer yet; confirm before publishing.** Agent's default under the run's blanket pre-approval: keep the subtitles (D13). Burned-in subtitles re-encode every subtitled frame, so the 116 MB patch carries 124 MB of its own (`patchaudit.py`), mostly the game's footage. Without movie subtitles it would be about 10 MB. `MAX_CARRY_MB` in `tools/release.py` |
| D15 | 2026-12-28 | Voiced event scenes without text | subtitles, none | The user asked for them. 343 subtitles in `script/voice` (`docs/re/voices.md`) |
| D16 | 2026-12-28 | EVENT07.2A18020, Juri on Rena's bust (麗奈って胸おっきくて) | literal, softened | **User: literal, keep it faithful.** "No fair... Rena, your chest is so big..."; it sets up the password guess in P2S230A.02A23160 |
| D17 | 2026-12-28 | EVENT25.6A07050, the delegate's mock-Chinese ある | broken English, plain | **User: keep it faithful.** Lightly broken English: "Then we close trade and industry path with Japan, yes?" |

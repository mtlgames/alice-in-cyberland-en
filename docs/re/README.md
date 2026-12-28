# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| `text.md` | ALICE.PAC, overlays, scene script encoding, commands, font, free space | original formats and glyph tables verified, battle kanji open |
| `markers.md` | English renderers, control flow, measured budgets, cold-boot proof | verified in the phase 5 marker build |
| `engine.md` | overlays, story script (SF_01A.GG), scene keys, text lookup | verified by the debug tool |
| `graphics.md` | TIM, FA2/MBD, BS/STR, tpk formats, drawn-in Japanese survey | ending and sprite samples seen in game |
| `movies.md` | which movies speak, play order, transcript method, doubtful hearings | subtitles not in the game yet |
| `voices.md` | voice clips, the EVENT cutscenes that speak without text, their subtitle routine and free RAM | verified in game on both discs |
| `game.md` | Cast, terms, structure, credits from the web | sourced, spellings marked |

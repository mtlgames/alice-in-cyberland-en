# Translator brief - Alice in Cyberland (PS1, 1996)

You translate part of the Japanese script of Alice in Cyberland into English for a fan patch: a voiced anime adventure,
light school comedy that turns serious in Parts 4 and 5. Three schoolgirls dive into the net as "Alice 3".
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the
next. Do all translation yourself; do not dispatch subagents. Read files over ~4 KB in parts (offset/limit).

## Read first
1. `docs/style-reference.md` - a voice per character.
2. `build/terms_<batch>.txt` - binding glossary rows for this batch (full table and rulings in `glossary.md`).
3. `docs/synopsis.md` - plot, who is who and the late reveals. Don't give a reveal away early.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>box<TAB>limit<TAB>Japanese`, in story order. `[n]`, `[scroll]`, `[clear]` are the Japanese line breaks.
- `dialog`: one utterance, no breaks needed; up to 240 glyphs with the name.
- `choice` (or any line with `[c16]`): keep every `[c16]` and `[c32]`, each option starts with its number, 39 characters.
- `movie`: spoken subtitle; two lines of 40 characters, 15 characters per second. The Japanese was transcribed from the audio by speech models (`docs/re/movies.md`).
- Menus, songs and credits have cell limits; `[n]` in English only splits a credit into two rows.

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. Plain ASCII: straight quotes, `...`, `--`.

## Validate
`python -X utf8 tools/batches.py check <batch>` until it prints OK. Dry-run one line:
`python -X utf8 tools/batches.py fit "text" --id ID`. Merged batches: `batches.py export <batch>` writes the output file again from
the script.

## Style
- Faithful: keep the information and order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Jokes must land.
- Keep the speaker audible: Juri's drawls (`I'm hungryyy`), Rena's bluntness, Torquemada without contractions.
- Names and terms exactly as in the glossary, never abbreviated to fit. Honorifics kept (Yuka-chan), Western name order.
- Punctuation: 「」 -> "...", ……… -> `...`, ！？ -> `!?`.
- Mistakes earlier reviews found: emphatic って/だろ flattened to a plain statement; Lucia giving orders where she is
  asking; explanations of who has done what turned around; school terms Americanised.

## Consistency
Never edit `glossary.md`. For a recurring name or term not in it, pick a form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.

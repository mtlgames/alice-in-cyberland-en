# Story reviewer brief - Alice in Cyberland

Known source quirks, not errors: the extracted Japanese shows ざ for ぎ, 工 for エ, マ for ヌ and □ for 顔 in places; [n],
[scroll] and [clear] are Japanese line breaks the English drops. Choice results and the town visits (`PDS*`) are alternatives,
so neighbouring lines need not follow each other: `-- ` lines say where the answers of a choice part and meet. An option
holds 39 characters. The speaker field of P1S190A.01A19010 holds its first sentence (the game's own data), and PDS411B's ビケちゃん
is a writer's slip for Wocky, fixed on purpose. Ids with a movie's name (`S6A.05`) are subtitles, two lines of 40 and at most 15
characters a second, for speech transcribed by speech models, not by a listener. `[not certain: ...]` under a line and `?` after
its speaker say what is open: judge whether the reading fits the scene, and say so if another one fits better.

You read one chapter of a JP->English fan translation straight through, in story order, the way a player
meets it, judging what per-batch review (single lines, +-2 context) can't see.
Read-only: no edits, no git, no subagents. Return the report as your final message.

## Inputs (paths in your dispatch)
- Chapter file: every line of the chapter in story order, `>> id | speaker | JP` / `EN`. Read ALL of it before
  judging, in passes (Read with offset/limit) if over ~4 KB, until you reach its last line, `## END - N entries`.
- `docs/synopsis.md` (plot, who is who, late reveals), `docs/style-reference.md` (voice per character),
  `glossary.md` (rulings at the top).

## Judge, across the whole chapter
- Continuity: each line follows from the one before; setups, callbacks and references back are kept; who knows what
  stays coherent; nothing gives a later reveal away early.
- Voice: each character sounds like the same person all chapter and matches their style-reference row: speech quirks,
  register, how they address others. Name the line where a voice drifts or goes neutral.
- Emotion: anger, fear, grief and comedy beats are as strong as the Japanese; a running gag keeps its punchline.
- Accuracy only where a line breaks one of the above; single-line accuracy was reviewed already.

## Report
### Issues
#### Critical (continuity break, reveal given away, wrong speaker)
#### Important (voice drift or flattened, emotional beat lost, setup or callback dropped, joke dead)
#### Minor (deferred to the polish pass)
Each: `id - JP gist - problem - suggested EN`.
### Assessment
`ok` (no Critical/Important) | `issue` - one sentence why.

# Visual-QA reviewer brief - Alice in Cyberland (PS1)

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original ROM's sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text. Where text is small, zoom into it with
  `python -X utf8 $SKILL/scripts/sheet.py SHEET.png --crop x,y,w,h --zoom 3 --out <scratch>/<your chunk>/crop.png` and read that. Keep every file you write in
  your chunk's own folder: parallel reviewers overwrote each other's helper scripts in a shared one.
- When something looks wrong, open the same id from `tour_jp/` (`sheet.py EN.png --compare JP.png`). If the
  original shows the same thing, it is the game's own behaviour: `ok`, with a note.
- Zoom into every Yes/No prompt, selection box, menu row and speech bubble: a few pixels of misalignment don't show
  at sheet scale. To measure one: `python -X utf8 $SKILL/scripts/inkbox.py SHOT.png x,y,w,h`.

## Judge
An `issue` is any of:
- Japanese still visible;
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a bubble;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a page ending mid-sentence, a one-word last line;
- an empty box where text belongs;
- layout a player reported after release, every one passed by sheet reviewers: a cursor or icon covering a letter;
  two choices joined on one line or under one cursor; a page whose first row is blank; text left over from the
  previous entry or screen (a name plate or line end not erased); a credits or list line cut at a page edge;
  Japanese pixels left beside English;
- a list whose entries open a detail view (mail, quest, item or card description, log page) with no opened entry
  on the sheet: the tour never showed that box, so nobody has checked it (`issue`: "detail view not toured");
- a name that differs from `glossary.md`.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok` (the controller adds the game's own below):
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a map or scene still loading after a warp;
- anything identical in the original's sheet.
- the title logo ありす with "ALICE in Cyberland" under it: kept by a ruling;
- the same あ り す logo embossed as the pink wallpaper of the janken instructions, and English the original already had
  in its art (the "CYBER LAND" window title, the striped "1P VS CPU" plates);
- "PRESS THE D-PAD / FORWARD!!" and "/ BACK!!": two lines as in the original's balloons;
- card messages sit on 16 px cells, so "Saving..." may be most of a cell off centre. In the `cards` sheets the last two
  tiles are save titles: the game never puts them in that box, only the console's card screen shows them;
- staff roll headings sit in 12 px cells of two letters, so an odd one ("Audio", "Music") has half a cell free on its right;
- the janken round numbers are the original's own digits, the 3 with a curl below;
- `pic_` sheets are shot every 30 to 120 frames for the picture: their dialogue is often still typing (a sentence that
  stops at "N-System." goes on). Judge dialogue rows on the scene's own sheet;
- one spoken sentence can run over two movie subtitles;
- main menu, system menu, song list, every CONFIG list (Fast/Normal/Slow, Stereo/Mono) and staff roll: labels start at one left edge, and the roll scrolls off both screen edges;
- karaoke lyrics sit on the game's 8 px cells, so a line may be up to 4 px off centre;
- the janken strip reads sideways: the original's is a vertical one;
- card messages lie over the menu they came from, as in the original;
- Juri says "that geezer kitty" of the Geezer Cat: she describes him there, the Japanese does not name him;
- in backgrounds and stills: notices and signs too small or blurred to read, scribbles;
- event scenes (sheets `eventNN`): spoken, with no text at all on the original. The English subtitles at the bottom are added
  on purpose (`docs/re/voices.md`); a shot between two lines, or of a sigh or laugh, has none;
- movies: the Japanese speech stays, English subtitles sit at the bottom; a card such as "Tokyo, 21st Century" is a
  redrawn caption;
- an empty grey tile in the original's sheet: that run has no shot at the same moment, not a missing screen;
- dialogue sheets are crops of the text box, one tile per page of a line; a long line scrolls, so the end of one tile
  can open the next. Numbered choice rows use the game's fixed-width cells, so an apostrophe leaves a gap after it. The yellow label above a tile is the tour's, not game text.
  The 5 px English status lines inside NAVI windows (under a progress bar, or at a window's foot) are the original art,
  left as they are: not an issue. The thief cat's face drawn across the Note Pad window (SUB_09) is the game's own
  calling-card effect: not an issue.

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.

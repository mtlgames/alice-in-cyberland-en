# Movie speech

All 22 `.STR` files hold audio. `gfx/survey.tsv` says which ones speak and how long each is; `script/movie/NAME.json` holds the
lines: `start` and `end` are seconds from the movie's start, `box` is `movie` (40 characters x 2 lines, at most 20 a second,
checked by `batches.py lint`). Phase 7 burns them in as subtitles.

- 15 movies speak and `OPENING.STR` is the theme song: verse 1 and the last chorus of the karaoke song `kara.alice`, whose
  English it reuses. `LOGO`, `S0P`, `BANKA`, `BANKC`, `BANKD` and `S2B` have music, effects and shouts, no words.
- `SF_01A.GG` plays them in this order: LOGO PROLOGUE OPENING S0P S0A S0B, BANKA-D around every dive, S1B S1C S1D after
  PCS115A, S2A before and S2B after P2S190A, S5B after P5S153A, S6A after P6S1001, S6B S6Z after P6S160A, S6C after P6S200A,
  S6D after P6S220A. `S5A.STR` has no call in any script (**guess**: unused; translated anyway).
- **How transcribed:** faster-whisper large-v3 on each whole track (three settings), then 6-8 decodes of each doubtful window,
  plain and voice-band filtered. Speakers from one frame per second, mouth movement, pitch and what the line says.
- **On-screen captions** stay separate: `PROLOGUE`, `S0A` and `S0P` rows of `gfx/list.tsv`. Subtitles must not cover them:
  check each when burning in.

## Heard, not certain
| line | heard | taken as | why |
|---|---|---|---|
| S2A.05 | 黄色い 三月/三角 の タイタン/旦那 | 三月の旦那 (Mr. March Hare) | the singer is a hare in a dinner suit |
| S2A.14 | なんで | the hare, puzzled | question marks round it |
| S6A.06 | サイバーナント | Cybernaut | the same in 8 of 8 decodes; not in the script |
| S6D.01 | ありがと | Alice, waving goodbye | 5 of 24 decodes; the rest heard only music |
| S0A.02 | ジュミナイ / ジェミナイ | Gemini | a merging twin virus |
| S5B.07 | アリ... under a scream | Juri calling Alice | who it is said to |

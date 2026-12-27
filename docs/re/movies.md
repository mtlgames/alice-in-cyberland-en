# Movie speech

All 22 `.STR` files hold audio. `gfx/survey.tsv` says which ones speak and how long each is; `script/movie/NAME.json` holds the
lines: `start` and `end` are seconds from the movie's start, `box` is `movie` (40 characters x 2 lines, a second or more, at most
15 characters a second, checked by `batches.py lint`), `doubt` is what the sound leaves open (reviewers see it; a doubt that
starts with "speaker" puts `?` after the name). Phase 7 burns them in as subtitles.

- 15 movies speak and `OPENING.STR` is the theme song: verse 1 and the last chorus of the karaoke song `kara.alice`, whose
  English it reuses. `LOGO`, `S0P`, `BANKA`, `BANKC`, `BANKD` and `S2B` have music, effects and shouts, no words.
- `SF_01A.GG` plays them in this order: LOGO PROLOGUE OPENING S0P S0A S0B, BANKA-D around every dive, S1B S1C S1D after
  PCS115A, S2A before and S2B after P2S190A, S5B after P5S153A, S6A after P6S1001, S6B S6Z after P6S160A, S6C after P6S200A,
  S6D after P6S220A. `S5A.STR` has no call in any script (**guess**: unused; translated anyway).
- **On-screen captions** stay separate: `PROLOGUE`, `S0A` and `S0P` rows of `gfx/list.tsv`. Subtitles must not cover them:
  check each when burning in.

## How the Japanese was heard
**No person has listened to it.** Every line rests on three speech models and the pictures:
1. faster-whisper large-v3: each whole track, then 6-8 decodes of each doubtful window.
2. `tools/listen.py`, 2026-12-28: anime-whisper (tuned on acted Japanese) and reazon wav2vec2 (letters straight from the sound),
   each on the plain track and on demucs's voice stem, over every spoken cue (the song excepted). `score` compares rival readings.
   The stretches between subtitles and the wordless movies went through both too: breathing, laughs and roars, no words.
3. Speakers from one frame per second, mouth movement, pitch and what the line says.

Most lines came out the same from all three. What the second pass changed:
| line | was | is | why |
|---|---|---|---|
| S6A.06 | サイバーナント (Cybernaut) | サイバーランド | best score with both models on both tracks (-109 to -136); large-v3 also has it on the whole track |
| S2A.05 | 三月の旦那 (Mr. March Hare) | 三角財団 | の in half of large-v3's decodes only; the word ends in -ざい/だい/たい + だん/たん for all; 三月の旦那 scores -251 to -217 |
| S2A.14 | なんで？ | えっ？ | scores -29 to -61 |
| S6A.13 | 早く戻さなきゃ | おくとばしなきゃ | both new models on both tracks, and large-v3 in 6 of 8 decodes; 早く戻さなきゃ was a guess at the sense |
| S6D.01 | ありがとう (Alice) | removed | Alice's mouth stays shut (17-23 s); the new models hear breath, and large-v3 is known to make up thanks over music |
| S6C.01 | 17.0 s | 19.6 s | the subtitle came before the voice |

Times come from the letters model's alignment (its first letter falls on the voice's onset); the first pass ran about half a second
early. Short shouts it could not align use the voice stem's loudness.

## Heard, not certain (for a Japanese speaker)
| line | heard | taken as | why |
|---|---|---|---|
| S2A.05 | 黄色い さんかく/さんがつ ざいだん/だいだん/かいだん | 三角財団, the Yellow Triangle Foundation | best scores on the voice stem; a joke name on a karaoke request |
| S2A.14 | えっ | the hare, puzzled | question marks round it; the speaker is a guess |
| S6A.04 | コンシャス / コーシャス・レギュレーター | conscious regulator | large-v3 hears コンシャス, the other two コーシャス (cautious); she switches a limiter off |
| S6A.13 | おくとばしなきゃ | "We've got to hurry, or Juri...!" | the sound is clear, the word is not: 早く/遠く + 飛ばす score worse. The English names no action on purpose |
| S6A.13 (again, 2026-12-28) | 送り飛ばさ/飛ばし, 送り戻さ, 送り返さ, 追い出さ, 起こさ, 送り出さなきゃ | none taken | `score`: all far below おくとばしなきゃ on both models and tracks |
| S6A.06 | サイバーランド / サイバーナント | Cyberland | large-v3 hears サイバーナント when given the short window |
| S0A.02 | ジュミナイ / ジェミナイ | Gemini | a merging twin virus |
| S5B.07 | アリ... under a scream | Juri calling Alice | アリス scores best |

`S1D` 26-30 s, where the first decodes split between やったー and a shout: both new models hear no words, and no reading scores
clearly best. It has no subtitle.

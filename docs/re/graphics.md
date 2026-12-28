# Graphics and drawn-in text

## Formats
| Format | Where | Tool | Proof |
|---|---|---|---|
| TIM | loose, sub-PACs, FA, inside `.BIN` | `tools/tim.py sheets` | renders |
| FA2 = LZSS archive of `.MBD` | 272 cutscene files | `tools/fa2.py`, `tools/mbd.py sheets` | **verified**: all 272 decompress to a `pac.py` directory of MBDs (decoder read from EVENT.BIN 0x80093AF0). No compressor yet |
| MDEC `.BS` stills, `.STR` movies | ALICE.PAC, disc root | `tools/str.py` (ffmpeg) | renders. 320x224; `.STR` video sectors have width/height 0 |
| `.tpk` (hTIX/hFNT, cCLT + Huffman cBIT) | csel, ending, sroll, alice/rena/juri, dokabaki | `tools/tpk.py sheets` (runs the game's decoder in unicorn) | 4/8 bpp render; **15 bpp (ending.tpk#0, sroll.tpk) decode black**, hFNT not decoded |
| `.SPA` sprites, `.ANM` | character sprites, animations | not decoded | not surveyed (sprites of people; **guess**: no text) |
| `MBD` screen layout (`cMAP`) | inside FA2 | `tools/mbd.py` | renders whole screens |

## Japanese drawn as graphics (to redraw, decisions D5)
| File | Text | Screen |
|---|---|---|
| `SBTI01..06.TIM` | PART.1-5 / EXTRA PART titles: ジャバウォッキー, マッド・ハッカーのお茶会, ヴィーナス・オーヴァードライヴ, サイバーナキスト, ゾーン, 下級生 | chapter cards |
| `MENU.PAC/CON0000.TIM` | menu labels: part names, セーブ, ロード, コンフィグ, サウンド, カラー, メッセージ, ボイス, ステレオ, モノラル, はやい, ふつう, おそい, はじめから, つづきから, サウンドテスト, 店を出る, ありす/れな/じゅり | system menus |
| `MOJI00.TIM` | kanji set for battle move names (近中遠距離必殺攻撃開始勝負敗秒…); first rows are ASCII + dev line | BATTLE.EXE |
| `EMER00.TIM` | 警告 敵接近 | battle alert |
| `A05D2000.TIM` | 未知の実行ファイルを検知 TYPE:パラサイト・ボム | alert window |
| `A06A0401.TIM` | Net Diver dialogs (強行/キャンセル, password prompt, jack-in prompt) | cutscene UI |
| `KARAPRI.PAC/KARA_SPR.TIM` | V.R 通信カラオケ | karaoke |
| `MAP0000.TIM` | shop signs ブティック, カラオケ (others English) | town map |
| `A06W0161.TIM` | analysis panels, tiny labels (check zoomed) | cutscene |
| `dokabaki.tpk#0.2`, `#0.3` | names じゅり ゆうこ さき まい れな ありす; menu 1P VS CPU / 2P, ルール説明, ゲームスタート; calls こんちにゅー, やったー, あいこで, じゃんけんポン, 勝者, 引き分け, 本, はじめ, 第戦 | janken minigame (DOKA) |
| `dokabaki.tpk#2.0` | ドカバキジャンケン logo | janken title |
| `dokabaki.tpk#3.2-3.6` | ゲーム説明, 方向キーを前/後だ, 勝ったら, 負けたら, 健闘を祈る, ルールは簡単, まずはじゃんけん, ボタンを押そう | janken tutorial |

Missed by the phase 6 survey (thumbnails) and found in phase 9 on a chapter-start shot; `tools/resurvey.py` then had
codex re-read every exported picture at full size (no other misses):

| File | Text | Screen |
|---|---|---|
| `SUB_01/05/06/09/11-13.SPA` | NAVI popup windows: mail, virus tracer, note pad, exam ranking, newspaper, search | story insets |
| `SUB_03.SPA`, `SUB_19..22.SPA` | missing-pet flyer, ID card, error box, envelope, map marker | story insets |
| `YUK_05.SPA` | ありー on a NAVI WATCH screen | character inset |

## Stills and movies (`.BS`, `.STR`)
Full list with timestamps: `graphics-stills.tsv` (58 rows; read from 256 px thumbnails, one frame per 2 s).
- News title cards AD_136..139 and captions AD_116A/B, AD_124: large Japanese, story text.
- Street, shop and floor signs AD_17..AD_97: mostly small background signage.
- Movie hardsubs: PROLOGUE 「21世紀、東京」, S0A 「システム管制室」, S0P 「情報省 中央センター」: subtitle, not redraw.
- Title logo (ありす / ALICE in Cyber Land) carries its own English: stays (D5).

## Cutscene screens (FA2/MBD)
| File | Text |
|---|---|
| `006D0300.MBD` | class mail on a PC screen: 来週、恵城の子たちがパーティーやんだって。ちこっと行ってみない？by ちゅり (window chrome is English) |
| `004A0430.MBD` | hand-drawn hologram message: トップ おめでとう／新しい NAVI WACTH 買ったの？／いいなぁ |
| `Tero0001.MBD` | caption 情報省 中央センター |

Other hits are English (NAVI, GLAMS, DELETED, DREAM, CAT, NO EVENT FILE) or illegible wall screens. The survey viewed
downscaled sheets: faint or tiny text could be missed.

## In-game follow-up (phase 5)
- The ending and staff roll use full-screen illustrations and inset art. No extra Japanese lettering seen in the
  sampled pictures. See `work/states/ending.png`, `work/qa/markers/ending/sheet*.png` and `work/qa/markers/last/sheet*.png`
  (one-off 250-frame and 200-frame samples). The survey did not decode each 15 bpp block individually.
- `sroll.tpk#0` and the last nested blocks of `alice/rena/juri.tpk#0` are hFNT, covered by the text build. The
  marker tour shows all four in game. Their cBIT data is raw font rows. Skip them in image decoder sweeps.
- Character sprites and portraits appear without embedded captions in the two P1S020A box layouts and the P1S200A
  group shot. This samples SPA/ANM in the game, without a complete offline sprite decode.

## English versions (phase 6)
- `gfx/list.tsv` has every picture with its state: `redraw`, `movie`, or `keep` with the reason. `tools/gfx.py export` writes the
  originals to `work/gfx/orig/`, `tools/draw.py` the English ones to `work/gfx/en/` (4 s for all 40; needs OpenCV). Both
  folders stay out of git: they hold the game's art.
- Indexed pictures use only colours of the original, so an importer can look each pixel up in the picture's own CLUT.
- `gfx/bounds.tsv` holds the regions each redraw may change. All 44 were looked at beside the original with the changed pixels
  marked, 2026-12-28: lettering and clean-up only. `tools/draw.py check` fails on a pixel outside them or a stale picture.
- `KARA_SPR.TIM`: the game draws the whole sheet uncropped, so "ONLINE KARAOKE" may start 9 px left of the Japanese (seen in
  the karaoke scene on a test disc with only this picture swapped).
- Movie captions: `draw.movie_caption(name, frame)` on every frame from first to last in `draw.MOVIES`. Outside that
  range it can take bright scenery for a caption.
- `CON0000.TIM`: each label stays in the cells of the Japanese one. The code that cuts them was not found; no uv table turned
  up in the overlays (**guess**: immediates). 下級生 has 48 px, so it reads "Extra".
- DOKA.BIN label records, 20 bytes: u16 u, v, w, h, u32 0, s16 dx, dy, u32 palette. The table for sheet #0.3 starts at
  0xB444; sheet #0.2's names start at 0xB274 (field meanings read from the data, **not** from code). "Round" needs the
  edit in `gfx/rects.tsv`.

## Insertion (phase 7, `tools/pictures.py`, `tools/mdec.py`)
- TIM: only changed pixels get new indices (or words at 16 bpp), from colours the original used.
- FA2: greedy LZSS comes out smaller than the original. MBD: a tile shown twice with different new pixels gets a free tile.
- tpk cBIT is not Huffman: a bit stream read MSB first from 32-bit little-endian words, one code per 2 pixels x 2 rows
  (ENDING.BIN 0x8008EF04 for 4 bpp, 0x8008F198 for 8 bpp; DOKA.BIN has its own copy): `00` as the unit to the left,
  `01` as two rows up, `11` raw pixels, `10` + 4 bits (two row modes) + one shared value + the other values
  (row mode 0 both raw, 1 new then shared, 2 shared then new, 3 both shared). Our streams match the original's size.
- tpk cCLT colours start at byte 16. In `dokabaki.tpk#0.2` (from y 120) and `#0.3` (from y 48) the DOKA.BIN label
  records pick 16-colour row 6 of the CLUT.
- MDEC: version 2 frames, re-encoded at the finest quantiser that fits the old size. Only frames with a subtitle or
  caption are re-encoded; audio and other sectors keep their bytes (mkpsxiso recomputes EDC/ECC).

## Left as is
- `TITLE01.TIM`, `ELOGO.TIM`: logo with "ALICE in Cyberland" (D5).
- `MOJI00.TIM`: never drawn (D12). `SALES.TIM` and `TITLE3.TIM` are redrawn although nothing on the disc loads them.
- Redrawn but never seen in game, because no player can reach them: `EMER00.TIM` (only `FIGPRI.BIN` names it, and `GG.EXE`
  has no such overlay), `AD_39.BS` and `AD_116B.BS` (in ADV's background table, asked for by no scene).
- `gfx/survey.tsv` rules on all 1,820 pictures and movies; `tools/survey.py check` fails on one missing there or on a
  Japanese one missing from `gfx/list.tsv`.
- `csel.tpk`: PLAYER SELECT, ALICE/RENA/JURI, Now Loading are already English.

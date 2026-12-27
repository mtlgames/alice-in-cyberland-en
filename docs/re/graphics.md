# Graphics and drawn-in text

## Formats
| Format | Where | Tool | Proof |
|---|---|---|---|
| TIM | loose, sub-PACs, FA, inside `.BIN` | `tools/tim.py sheets` | renders |
| FA2 = LZSS archive of `.MBD` | 272 cutscene files | `tools/fa2.py`, `tools/mbd.py sheets` | **verified**: all 272 decompress to a `pac.py` directory of MBDs (decoder read from EVENT.BIN 0x80093AF0). No compressor yet |
| MDEC `.BS` stills, `.STR` movies | ALICE.PAC, disc root | `tools/str.py` (ffmpeg) | renders. 320x224; `.STR` video sectors have width/height 0 |
| `.tpk` (hTIX/hFNT, cCLT + Huffman cBIT) | csel, ending, sroll, alice/rena/juri, dokabaki | `tools/tpk.py sheets` (runs the game's decoder in unicorn) | 4/8 bpp render; **15 bpp (ending.tpk#0, sroll.tpk) decode black**, hFNT not decoded |
| `.SPA` sprites, `.ANM` | character sprites, animations | not decoded | not surveyed (sprites of people; **guess**: no text) |
| `MBD` screen layout (`cMAP`) | inside FA2 | not decoded | pages are viewed raw |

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

## Stills and movies (`.BS`, `.STR`)
Full list with timestamps: `graphics-stills.tsv` (58 rows; read from 256 px thumbnails, one frame per 2 s).
- News title cards AD_136..139 and captions AD_116A/B, AD_124: large Japanese, story text.
- Street, shop and floor signs AD_17..AD_97: mostly small background signage.
- Movie hardsubs: PROLOGUE 「21世紀、東京」, S0A 「システム管制室」, S0P 「情報省 中央センター」: subtitle, not redraw.
- Title logo (ありす / ALICE in Cyber Land) carries its own English: stays (D5).

## Left as is
- `TITLE01.TIM`, `ELOGO.TIM`: logo with "ALICE in Cyberland" (D5).
- `SALES.TIM`, `TITLE3.TIM` ("PS EXPO ばーじょん"): trade-show screens (**guess**: unused in retail).
- `csel.tpk`: PLAYER SELECT, ALICE/RENA/JURI, Now Loading are already English.

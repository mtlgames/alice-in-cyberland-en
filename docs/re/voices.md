# Voiced cutscenes without text

The EVENT cutscenes (stills and pans, not `.STR` movies) speak, and the Japanese disc shows no text for it. `script/voice/eventNN.json`
holds their subtitles: ids `EVENTnn.CLIP` (`.2`, `.3` for a clip's next line), `start` and `end` in seconds from the moment the
clip sounds, `box` `movie` for the same limits as the movie subtitles (`batches.py lint`).

## Where the voices are - **verified** (every clip of every event heard in the emulator, `tools/voicetour.py run --jp`)
- `XA.XA`: 2336-byte sectors, 32 channels interleaved, mono 18.9 kHz 4-bit ADPCM. `tools/voice.py wav DIR` decodes it.
- `SLPS_006.36` file offset 0xB878: 2,915 records `{char id[8], s16 blocks, u8 channel, u8 0, u32 first block}`, sorted by id.
- `I_CMDnn.BIN` is the script of cutscene nn. Op 0x51 `id\0` plays a clip and waits for its end, 0x50 plays and goes on.
  31 cutscenes play 326 different clips. Event 34 also asks for 6A03090, which has no record: silence.
- Every other clip a scene pack names (`.SCB` rows `{key, text offset, clip}`) belongs to a line the text box shows. Battle, minigame
  and memory card shouts have no picture to explain and stay as they are. 858 records are named by no file (**guess**: unused, or
  battle ids put together by code).

## How the subtitles get on screen - `tools/voicesubs.py`, `tools/asm/event_subs.asm`
- `EVENT.BIN` (loads at 80089E60) grows by the routine at 8009A24C. Its two calls that start a clip, the one that stops the sound at
  the end, and its three last-of-the-frame DrawOTag calls go through it. The clip player's state byte 80049654 is 5 while it sounds;
  VSync counts from there pick the cue. A new clip clears the old one's text.
- `I_CMDnn.BIN` loads at 801EE000 and is under 4 KB. The build pads it to 4 KB and adds a block: RECT, pointers, cues, text, glyph
  table, letters (4-bit, 31 rows) and palettes. The packets are built behind it.
- **Free RAM, verified:** RAM filled with A5 before each cutscene of the original disc: nothing wrote to 801EF800-801F7920 in any of
  the 31, nor to 801EF000-801EF7FF in 30 of them (event 20 did; event 37 wrote 8 bytes at 801EFFF8, after the scene). On the English
  disc `voicetour.py run` compares the block after every clip with the first: `CHANGED` in a log is a failure.
- **VRAM:** letters at (256, 480), 32 rows, uploaded again at every clip because nothing reserves that corner.

## How the Japanese was heard
**No person has listened to it.** faster-whisper large-v3, anime-whisper and reazon wav2vec2 heard every clip; where they differ, the
picture, the scene around it and the glossary decided. Speakers come from the picture and what the line says. Sighs, laughs and
gasps get no subtitle, nor does 6A25012: Juri reads out the mail on the screen.

| line | heard | taken as | why |
|---|---|---|---|
| 6A25012 | けいじょう | 恵城 = Keijo | the voice reads the mail aloud; this settles the school's name |
| 6A05040 | ID 3224-3131 / 321313131 | 3224-3131 | two of three models |
| 6A05020 | すんの / すんな | "You're doing it?" | the speaker is a guess |
| 6A07050 | 通商産業 / 通称作業パス | trade and industry path | the only reading that makes sense |
| 6A07140 | フォーダブリュー | the WWWW | the script names that body |
| 6A07170 | メル | メール | the line before announces an audio mail |

# Alice in Cyberland - English translation v{VERSION}

Unofficial English fan translation of **Alice in Cyberland** (ありす イン サイバーランド; PlayStation, Glams, 1996,
SLPS-00636). This archive holds only an xdelta patch. You need your own dump of the Japanese disc. No pre-patched
images are offered; please don't share patched ones.

## What is translated

Story and dialogue, menus, battle and system messages, chapter cards and other text drawn as pictures, song lyrics,
the staff roll, and subtitles or new captions for the voiced movies and the voiced event scenes.

## Apply the patch

Base disc (one .bin file; check yours before patching):

    Alice in Cyberland (Japan).bin
    {BASE}

With xdelta3 (or any xdelta patcher such as Delta Patcher):

    xdelta3 -d -B 597330384 -s "Alice in Cyberland (Japan).bin" AliceInCyberland_EN_v{VERSION}.xdelta "Alice in Cyberland (English).bin"

Then use a .cue file like your original's, naming the new .bin. The result should be:

    {PATCHED}

Start the game from power-on and use in-game saves. Savestates made on the Japanese disc show stale Japanese text.

Tested in PCSX-Redux. Not tested on real hardware or in other emulators.

## Known limits

- The movie and event scene dialogue was transcribed by speech recognition models; no person has checked it by ear, so a subtitle may
  be wrong. Corrections are very welcome.
- Scenes were checked one at a time with a debug tool and by automated play, not by a person playing start to finish.
- One battle kanji sheet (MOJI00) is left as it is: the game never draws it in any battle tried.
- One question in the game shows the wrong line on the original Japanese disc too, and is left so.

## Credits and licence

Translation tools and English text: MIT. The game is (c) Glams; this project is not affiliated with them. Fonts:
Liberation (SIL OFL), Fredoka (SIL OFL), Bangers (SIL OFL), X11 misc-fixed (public domain).
The translation was made with extensive AI assistance (Claude by Anthropic).
Report bugs: https://github.com/mtlgames/alice-in-cyberland-en/issues

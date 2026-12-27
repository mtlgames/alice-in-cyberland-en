# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `tools/lettering.py` | Original artwork for this project, phase 5 | MIT (see LICENSE) | Yes | SCB dialogue and choices, karaoke, staff roll | 95 printable ASCII glyphs, drawn as 5-bit rows. The encoder trims blank columns for dialogue and packs pairs into hFNT. |
| `fonts/LiberationSans-Bold.ttf`, `fonts/LiberationSerif-Bold.ttf` | Liberation Fonts 2.1.5, https://github.com/liberationfonts/liberation-fonts | SIL OFL 1.1, `fonts/LICENSE-Liberation.txt` | Yes, as rendered pixels | `tools/draw.py`: menus, dialogs, news cards, signs | None |
| `fonts/LiberationSansNarrow-Bold.ttf` | Liberation Sans Narrow 1.07.5, https://github.com/liberationfonts/liberation-sans-narrow | SIL OFL 1.1, `fonts/LICENSE-LiberationNarrow.txt` | Yes, as rendered pixels | `tools/draw.py`: narrow labels, Ministry caption | None |
| `fonts/Fredoka.ttf` | Fredoka variable, Google Fonts (ofl/fredoka) | SIL OFL 1.1, `fonts/OFL-Fredoka.txt` | Yes, as rendered pixels | `tools/draw.py`: chapter cards, janken calls, mail, hologram | None |
| `fonts/Bangers-Regular.ttf` | Bangers, Google Fonts (ofl/bangers) | SIL OFL 1.1, `fonts/Bangers-OFL.txt` | Yes, as rendered pixels | `tools/draw.py`: janken logo, buttons, balloons | None |
| `fonts/6x13B.bdf`, `fonts/7x13B.bdf` | X11 misc-fixed, https://gitlab.freedesktop.org/xorg/font/misc-misc | Public domain | Yes | `tools/draw.py`: battle alert, karaoke sheet, town map | None |

The system messages and sound test use the original runtime Shift-JIS renderer. The build includes no BIOS font data.

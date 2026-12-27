# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `tools/lettering.py` | Original artwork for this project, phase 5 | MIT (see LICENSE) | Yes | SCB dialogue and choices, karaoke, staff roll | 95 printable ASCII glyphs, drawn as 5-bit rows. The encoder trims blank columns for dialogue and packs pairs into hFNT. |

The system messages and sound test use the original runtime Shift-JIS renderer. The build includes no BIOS font data.

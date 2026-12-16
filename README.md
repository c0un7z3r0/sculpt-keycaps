# Sculpt – Parametric Keycap Generator by Ergohaven

<img width="2146" height="945" alt="Sculpt render" src="https://github.com/user-attachments/assets/3502d56c-482f-4ded-8752-ab155e7663f7" />

## Overview

Sculpt is a parametric ergonomic keycap generator for CadQuery and CQ-Editor, built for multi-axis, concave keycap design on ergonomic keyboards. It gives direct control over key height, sweep, pitch, yaw, local face tilt, and thumb cluster geometry, while keeping the workflow simple and editable from a single Python file.

The script generates not only the keycaps themselves, but also integrated printable support geometry designed to preserve surface quality and make the models easier to manufacture.

Sculpt can export both STL files for printing and STEP files for further CAD editing.

## Features

- Fully parametric sculpted keycap generation
- Per-key control of pitch, yaw, face tilt, and height
- Dedicated thumb cluster tuning
- Cherry MX-compatible stem geometry
- Integrated printable support geometry
- Optional recessed top legends with one or two lines, Unicode text, and Nerd Font icons
- Independent left/right legend matrices and thumb legends
- Tactile homing bumps retained with or without top legends
- STL and STEP export
- Works in CQ-Editor, OCP CAD Viewer, and CLI mode

## Examples of finished keycaps

<p align="center">
  <img src="images/examples-finished-keycaps-01.png" alt="Finished Sculpt keycaps installed on ergonomic keyboards" width="49%" />
  <img src="images/examples-finished-keycaps-02.png" alt="Close-up view of finished Sculpt keycaps" width="49%" />
</p>

<p align="center">
  <img src="images/examples-finished-keycaps-03.png" alt="Finished Sculpt keycap set with printed support structures" width="49%" />
  <img src="images/examples-finished-keycaps-04.png" alt="Finished Sculpt keycap sets shown off the keyboard" width="49%" />
</p>

## Requirements

- [Python 3](https://www.python.org/downloads/)
- [CadQuery](https://cadquery.readthedocs.io/en/latest/installation.html)
- [jmwright-CQ-Editor](https://github.com/jdegenstein/jmwright-CQ-Editor/releases) or another CadQuery-compatible viewer
- [OCP modules used by CadQuery](https://cadquery.readthedocs.io/en/latest/installation.html)

For top engraving only, install a font containing the required glyphs (the default is [JetBrainsMono Nerd Font Propo](https://www.nerdfonts.com/), Bold). Automatic font discovery uses `fc-match` (fontconfig); alternatively, supply an explicit font file path. The optional `fonttools` package enables glyph coverage validation (`pip install fonttools`).

## Quick Start

### CQ-Editor

1. Open `Sculpt_keycaps_v3.py` in CQ-Editor.
2. Edit the main parameters at the top of the file.
3. Set:
   - `MODE = "single" | "left" | "right" | "both"`
   - `QUALITY = "draft" | "production"`
   - `INCLUDE_FN_ROW = True | False`
   - `TOP_LEGEND_ENABLED = True | False`
4. Run the script.
5. Export the result as STL or STEP.

### CLI

```bash
python Sculpt_keycaps_v3.py --mode single --quality production --output test_keycap.step
python Sculpt_keycaps_v3.py --mode left --quality production --output left_hand.step
python Sculpt_keycaps_v3.py --mode both --quality draft --fn-row --output sculpt_full.step
```

Generate both halves with or without top engraving:

```bash
python Sculpt_keycaps_v3.py --mode both --quality draft --legends --output sculpt_full.stl
python Sculpt_keycaps_v3.py --mode both --quality draft --no-legends --output sculpt_blank.stl
```

`--legends` and `--no-legends` are mutually exclusive. If neither is specified, the script uses `TOP_LEGEND_ENABLED` (default: `True`). Disabling top legends preserves internal key identifiers, homing bumps, and printable supports, and skips top-legend font discovery.

You can also override the quality preset manually:

```bash
python Sculpt_keycaps_v3.py --mode left --slices 20 --output left_hand.step
```

## Main Parameter Groups

### Keycap parameters

- `KC_BASE_WIDTH`
- `KC_FACE_WIDTH`
- `KC_BASE_RADIUS`
- `KC_FACE_RADIUS`
- `KC_CAVITY_SCALE`
- `KC_SUPPORT_TOP_THIN`
- `KC_SUPPORT_ANGLE`
- `KC_SLICES`
- `KC_DIMPLE_INSET`
- `KC_DIMPLE_TRANSITION_FILLET`
- `KC_TOP_THICKNESS_MIN`

These parameters define the outer keycap shape, cavity scale, support geometry, dimple behavior, and minimum shell thickness.

### Stem parameters

- `STEM_BASE_HEIGHT`
- `STEM_BASE_SPACING`
- `STEM_KEY_WIDTH`
- `STEM_BASE_LIFT`
- `STEM_WING_BREADTH`
- `STEM_WING_THICKNESS`
- `STEM_OUTER_DIAMETER`

These parameters control the Cherry MX stem geometry and fit.

### Layout parameters

- `LAYOUT_UNIT`
- `LAYOUT_DIMPLE_DEPTH`
- `DEFAULT_FACE_TILT`
- `KEYCAP_BOOT_HEIGHT`
- `STEM_BOOT_HEIGHT`
- `LAYOUT_COLUMNS`
- `LAYOUT_ROWS`

These parameters control key spacing, dimple depth, boot/support height, and matrix dimensions.

### Thumb cluster parameters

- `THUMB_HEIGHTS`
- `THUMB_SWEEP`
- `THUMB_FACE_TILT`

These parameters define the thumb cluster height, sweep angles, and local face tilt.

### Per-key tuning

- `KEY_ANGLES`
- `KEY_FACE_TILT`
- `KEY_HEIGHT`

These arrays control the sculpt of each individual key.

- `KEY_ANGLES` sets per-key pitch and yaw
- `KEY_FACE_TILT` adds local top-surface tilt
- `KEY_HEIGHT` defines explicit key height values

Together, they provide full control over the final shape of the layout.

### Top legend parameters

| Parameter | Default | Description |
| --- | --- | --- |
| `TOP_LEGEND_ENABLED` | `True` | Enable recessed top engraving |
| `TOP_LEGEND_FONT` | `"JetBrainsMono Nerd Font Propo"` | Font family |
| `TOP_LEGEND_FONT_KIND` | `"bold"` | Font style |
| `TOP_LEGEND_FONT_PATH` | `None` | Automatic font discovery or explicit font file path |
| `TOP_LEGEND_SIZE` | `3.8` | Initial text size (mm) |
| `TOP_LEGEND_DEPTH` | `0.3` | Engraving depth along local face Z (mm) |
| `TOP_LEGEND_MAX_WIDTH` | `10.0` | Maximum legend width (mm) |
| `TOP_LEGEND_MAX_HEIGHT` | `8.0` | Maximum legend height (mm) |
| `TOP_LEGEND_LINE_GAP` | `1.0` | Gap between lines (mm) |
| `TOP_LEGEND_OFFSET_X` / `TOP_LEGEND_OFFSET_Y` | `0.0` | Local legend offsets (mm) |
| `TOP_LEGEND_MIN_REMAINING` | `0.5` | Minimum remaining shell thickness checked by the engraving routine (mm) |
| `TOP_LEGEND_TEST` | Configurable string | Legend used in single-key mode |

Legends are centered and scaled to fit the available area. On keys with homing bumps, the maximum legend height is limited to 5 mm and the legend is shifted by 2 mm along local Y to make room for the bump. The engraving follows the concave top surface; depth is measured along local face Z, not along the surface normal.

## Customizing Top Legends

### Fonts and Unicode

With `TOP_LEGEND_FONT_PATH = None`, the script resolves the requested family and style using `fc-match`. It rejects a different family or style rather than silently substituting a font. To use a specific font, set an absolute path or a path relative to the script:

```python
TOP_LEGEND_FONT = "JetBrainsMono Nerd Font Propo"
TOP_LEGEND_FONT_KIND = "bold"
TOP_LEGEND_FONT_PATH = None
# TOP_LEGEND_FONT_PATH = "fonts/JetBrainsMonoNerdFontPropo-Bold.ttf"
```

Use `fc-list` to inspect installed fonts on systems with fontconfig. The font must contain all requested glyphs. Font files are supplied separately.

Legends support ordinary Unicode text, mixed alphabets, and Nerd Font icons. Both native Unicode escapes and UTF-16 surrogate pairs copied from icon catalogs are accepted:

```python
BACKSPACE = "\udb80\udf0d"  # Equivalent to "\U000F030D"
TOP_LEGEND_TEST = f"{BACKSPACE}\nF12"
```

Use `\n` to separate up to two lines. Define reusable icon constants before the matrices. In f-strings, write literal braces as `{{` and `}}`.

### Legend matrices

- `KEY_LEGENDS_LEFT` and `KEY_LEGENDS_RIGHT`: five rows (A, B, C, D, T), seven columns each, in physical left-to-right order.
- `THUMB_LEGENDS_LEFT` and `THUMB_LEGENDS_RIGHT`: four entries each, in physical left-to-right order. The generator reverses the left thumb legend array internally to match the geometry index order.
- `FN_LEGENDS_LEFT` and `FN_LEGENDS_RIGHT`: seven entries each for the optional function row.

Keep empty strings for disabled positions and for keys that should have no engraving. In the supplied layout, the disabled main column is on the right of the left half and on the left of the right half. Do not mirror the main legend matrices manually. The geometry is controlled separately by the height and angle arrays.

Examples of individual legend entries:

```python
"Q Й"                      # Mixed alphabets
"1 !\nF1"                  # Two lines
f"{BACKSPACE}\nF12"        # Icon and text
f"] }} Ъ\n{LOWER}"         # Literal brace and layer icon
""                         # No top engraving
```

## Output

Sculpt can generate:

- a single test keycap
- the left-hand layout
- the right-hand layout
- both halves together

Export formats:

- `.stl` for 3D printing
- `.step` for CAD editing and downstream modeling workflows

## Printing Notes

Sculpt includes integrated support geometry intended to make printing easier while preserving the visible surfaces of the keycaps. This support strategy was developed specifically for SLA printing.

For engraved keycaps, check the smallest glyph strokes and engraving depth in the slicer and on a test print before producing a full set.

The generated models are designed to be placed on the print bed at a print-friendly angle. Final fit may still require small tolerance adjustments depending on your printer, material, slicer profile, and stem calibration.

## Acknowledgments

This project was inspired in part by [key-sweep](https://github.com/sammy-hughes/key-sweep) by Sammy Hughes.

## License

See [LICENSE](./LICENSE).


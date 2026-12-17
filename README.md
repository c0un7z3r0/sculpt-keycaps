# Sculpt v4 – Parametric Keycap Generator by Ergohaven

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
- Profile-specific legend matrices for the main matrix, thumb cluster, and Fn row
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

1. Open `Sculpt_keycaps_v4.py` in CQ-Editor.
2. Edit the main parameters at the top of the file.
3. Set:
   - `MODE = "single" | "left" | "right" | "both"`
   - `QUALITY = "draft" | "production"`
   - `LAYOUT_PROFILE = "original" | "custom" | "sofle" | "lily58" | "k03"`
   - `INCLUDE_FN_ROW = True | False` (force all Fn positions when true)
   - `TOP_LEGEND_ENABLED = True | False`
4. Run the script.
5. Export the result as STL or STEP.

### CLI

```bash
python Sculpt_keycaps_v4.py --mode single --quality production --output test_keycap.step
python Sculpt_keycaps_v4.py --mode left --quality production --output left_hand.step
python Sculpt_keycaps_v4.py --mode both --quality draft --fn-row --output sculpt_full.step
```

Generate both halves with or without top engraving:

```bash
python Sculpt_keycaps_v4.py --mode both --quality draft --legends --output sculpt_full.stl
python Sculpt_keycaps_v4.py --mode both --quality draft --no-legends --output sculpt_blank.stl
```

`--legends` and `--no-legends` are mutually exclusive. If neither is specified, the script uses `TOP_LEGEND_ENABLED` (default: `True`). Disabling top legends preserves internal key identifiers, homing bumps, and printable supports, and skips top-legend font discovery.

You can also override the quality preset manually:

```bash
python Sculpt_keycaps_v4.py --mode left --slices 20 --output left_hand.step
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
- `THUMB_DIMPLE_DEPTH`

These parameters define the thumb cluster height, sweep angles, and local face tilt.

### Per-key tuning

- `KEY_ANGLES`
- `KEY_FACE_TILT`
- `KEY_HEIGHT`

These arrays control the sculpt of each individual key.

- `KEY_ANGLES` sets per-key pitch and yaw
- `KEY_FACE_TILT` adds local top-surface tilt
- `KEY_HEIGHT` defines explicit key height values

Together, they provide full control over the final shape of the layout. All heights must be positive; use profile masks to disable keys.

### Independent Fn cluster

`FN_HEIGHTS`, `FN_ANGLES`, `FN_FACE_TILT`, and `FN_DIMPLE_DEPTH` define seven Fn positions per hand. Fn geometry is extrapolated from rows B and A, not copied from A.

### Layout profiles and coordinate IDs

`LAYOUT_PROFILES` contains six binary masks per profile: `left` and `right` (5 × 7), `thumb_left` and `thumb_right` (5), and `fn_left` and `fn_right` (7). All masks and legends are in physical left-to-right order. Geometry for the main matrix and Fn is defined for the left hand and mirrored; thumb geometry is inner-to-outer.

- `original`: 58 keys (default).
- `custom`: all 94 positions enabled initially; edit its masks freely.
- `sofle`: 58 keys; three E-row keys and two thumb-cluster keys per hand.
- `lily58`: 58 keys; seven D-row keys, two E-row keys, and two thumb-cluster keys per hand. Lower and Raise legends are on the inner D-row keys.
- `k03`: 60 keys; seven D-row keys, two E-row keys, and three thumb-cluster keys per hand. Lower and Raise legends are on the thumb cluster.
- `--fn-row`: forces all seven Fn positions per selected hand without changing stored masks.

Coordinate IDs are stable across profiles: `LA1`–`LA7`, `RFN1`–`RFN7`, `LE1`–`LE7`, `LT1`–`LT5`, etc. `E` is the bottom matrix row; `T` is the thumb cluster. Internal labels differ from v3 and earlier v4 revisions: former T-row IDs are now E-row IDs, and former TH-cluster IDs are now T-cluster IDs. `HOMING_KEYS = {"LC5", "RC3", "LT3", "RT3"}` assigns tactile marks by ID.

Support angles are calculated from active keys only, using the same algorithm for every profile. Fn has its own support group. Very shallow supports omit bottom notches if the standard pair cannot fit. Both-hand export adds one pitch of separation between halves when both shared inner positions are enabled, avoiding coincident key centers; positions within each half are unchanged.

```bash
python Sculpt_keycaps_v4.py --list-layouts
python Sculpt_keycaps_v4.py --help
python Sculpt_keycaps_v4.py --layout custom --mode both --quality draft --no-legends --output custom.stl
```

CAD generation has been checked by the maintainer in earlier v4 revisions. The current profile definitions retain the same geometry parameters; full CAD and print validation of the new profiles remain separate steps.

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

### Legend profiles

`LEGEND_PROFILES` contains the top legends for every layout in `LAYOUT_PROFILES`. Both dictionaries use the same profile names and six fields:

| Field | Shape | Meaning |
| --- | --- | --- |
| `left`, `right` | 5 × 7 | Main rows A, B, C, D, E |
| `thumb_left`, `thumb_right` | 5 entries each | Thumb cluster |
| `fn_left`, `fn_right` | 7 entries each | Fn row |

All entries are strings in physical left-to-right order, including disabled positions. Do not mirror legend matrices manually. An empty string means no top engraving, not a disabled key. A nonempty legend on a disabled position is allowed and is used only when that position becomes active.

Select a single profile in CQ-Editor or via CLI; it selects both masks and legends automatically:

```python
LAYOUT_PROFILE = "sofle"
```

```bash
python Sculpt_keycaps_v4.py --layout sofle --mode both --output sofle.stl
python Sculpt_keycaps_v4.py --layout lily58 --mode both --no-legends --output lily58_blank.stl
```

There is no independent legend-profile selector. `--fn-row` enables Fn positions without modifying their stored legends; the `custom` profile supplies F1–F6 at LFN1–LFN6 and F7–F12 at RFN2–RFN7, with LFN7 and RFN1 blank. Other supplied profiles have empty Fn legends. Single-key mode uses `TOP_LEGEND_TEST` instead of a profile matrix.

### Adding a layout or language variant

Add the same new profile name to both dictionaries. You can define a layout from scratch or copy an existing profile.

#### Creating a new layout from scratch

Add the following code after both dictionary definitions and before running the generator. This complete example defines a 58-key layout with simple English legends, without copying another profile or importing anything:

```python
LAYOUT_PROFILES["my_layout"] = {
    "left": [
        [1, 1, 1, 1, 1, 1, 0],  # A
        [1, 1, 1, 1, 1, 1, 0],  # B
        [1, 1, 1, 1, 1, 1, 0],  # C
        [1, 1, 1, 1, 1, 1, 0],  # D
        [0, 0, 1, 1, 0, 0, 0],  # E
    ],
    "right": [
        [0, 1, 1, 1, 1, 1, 1],  # A
        [0, 1, 1, 1, 1, 1, 1],  # B
        [0, 1, 1, 1, 1, 1, 1],  # C
        [0, 1, 1, 1, 1, 1, 1],  # D
        [0, 0, 0, 1, 1, 0, 0],  # E
    ],
    "thumb_left":  [0, 1, 1, 1, 0],
    "thumb_right": [0, 1, 1, 1, 0],
    "fn_left":     [0, 0, 0, 0, 0, 0, 0],
    "fn_right":    [0, 0, 0, 0, 0, 0, 0],
}

LEGEND_PROFILES["my_layout"] = {
    "left": [
        ["` ~", "1 !", "2 @", "3 #", "4 $", "5 %", ""],  # A
        ["Esc", "Q",   "W",   "E",   "R",   "T",   ""],  # B
        ["Tab", "A",   "S",   "D",   "F",   "G",   ""],  # C
        ["Shift", "Z", "X",   "C",   "V",   "B",   ""],  # D
        ["",    "",    "Ctrl", "Cmd", "",  "",    ""],  # E
    ],
    "right": [
        ["", "6 ^", "7 &", "8 *", "9 (", "0 )", "- _"],  # A
        ["", "Y",   "U",   "I",   "O",   "P",   "Bksp"], # B
        ["", "H",   "J",   "K",   "L",   "; :", "'"],    # C
        ["", "N",   "M",   "Up",  ", <", ". >", "/ ?"],  # D
        ["", "",    "",    "Down", "Right", "", ""],    # E
    ],
    "thumb_left":  ["", "Alt", "Lower", "Space", ""],
    "thumb_right": ["", "Enter", "Raise", "Left", ""],
    "fn_left":     ["", "", "", "", "", "", ""],
    "fn_right":    ["", "", "", "", "", "", ""],
}
```

Edit the binary masks to match your physical layout (`1` = generate a key, `0` = skip it), and edit the corresponding legend strings. Keep all six fields and all matrix positions, including disabled ones. Both halves use physical left-to-right order. Empty legend strings leave the top surface unengraved.

Select the new profile with `LAYOUT_PROFILE = "my_layout"` in the script (after the profile definitions), or use the CLI:

```bash
python Sculpt_keycaps_v4.py --list-layouts
python Sculpt_keycaps_v4.py --layout my_layout --mode both --output my_layout.stl
```

#### Creating a variant of an existing layout

To reuse an existing physical layout while customizing its legends, copy both configurations after the dictionary definitions and before running the generator:

```python
from copy import deepcopy

LAYOUT_PROFILES["sofle_germany"] = deepcopy(LAYOUT_PROFILES["sofle"])
LEGEND_PROFILES["sofle_germany"] = deepcopy(LEGEND_PROFILES["sofle"])

# Example: customize individual positions (zero-based indices).
LEGEND_PROFILES["sofle_germany"]["left"][3][1] = "Y"
LEGEND_PROFILES["sofle_germany"]["right"][1][1] = "Z"
```

These two edits are illustrative, not a complete German layout. Deep copies allow later edits without modifying the original profile. Select the new name with `--layout sofle_germany` or `LAYOUT_PROFILE`.

The generator validates matching profile names, all six fields, matrix dimensions, binary mask values, and string legend values. Missing or extra profiles are configuration errors; no fallback legends are substituted. `--list-layouts` lists the available profiles and their active key counts.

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


# Sculpt v4.4 – Parametric Keycap Generator by Ergohaven

<img width="2146" height="945" alt="Sculpt render" src="https://github.com/user-attachments/assets/3502d56c-482f-4ded-8752-ab155e7663f7" />

## Overview

Sculpt is a parametric ergonomic keycap generator for CadQuery and CQ-Editor, built for multi-axis, concave keycap design on ergonomic keyboards. It gives direct control over key height, sweep, pitch, yaw, local face tilt, and thumb cluster geometry, while keeping the workflow simple and editable from a single Python file.

The script generates not only the keycaps themselves, but also integrated printable support geometry designed to preserve surface quality and make the models easier to manufacture.

Sculpt can export both STL files for printing and STEP files for further CAD editing.

## Features

- Fully parametric sculpted keycap generation
- Per-key control of pitch, yaw, face tilt, and height
- Dedicated thumb cluster tuning
- Cherry MX-compatible stem geometry, with physically tested fit on selected low-profile switches (including Gateron KS-33B LP 3.0)
- Integrated printable support geometry
- Optional recessed top legends with one or two lines, Unicode text, and Nerd Font icons
- Independent physical layout masks and legend profiles for the six-row main matrix and thumb cluster
- Multiple compatible legend profiles per physical layout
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
   - `LAYOUT_PROFILE = "original" | "custom" | "sofle" | "lily58" | "k03" | "experimental" | "print_test" | "sm62"`
   - `LEGEND_PROFILE = None` (automatic selection), or a compatible name such as `"sofle_test"`
   - `TOP_LEGEND_ENABLED = True | False`
4. Run the script.
5. Export the result as STL or STEP.

### CLI

```bash
python Sculpt_keycaps_v4.py --mode single --quality production --output test_keycap.step
python Sculpt_keycaps_v4.py --mode left --quality production --output left_hand.step
python Sculpt_keycaps_v4.py --mode both --quality draft --output sculpt_full.step
```

Generate both halves with or without top engraving:

```bash
python Sculpt_keycaps_v4.py --mode both --quality draft --legends --output sculpt_full.stl
python Sculpt_keycaps_v4.py --mode both --quality draft --no-legends --output sculpt_blank.stl
```

To use an alternative set of legends without changing the physical layout:

```bash
python Sculpt_keycaps_v4.py --layout sofle --legend-profile sofle_test --mode both --output sofle_test.stl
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

These parameters control the keycap mounting stem geometry and fit. The default uses the same MX-style cross interface for standard-height and selected low-profile switches.

#### Tested stem dimensions

| Parameter | Default (mm) |
| --- | ---: |
| `STEM_WING_BREADTH` | 4.20 |
| `STEM_WING_THICKNESS` | 1.20 |
| `STEM_OUTER_DIAMETER` | 5.40 |

These are nominal CAD dimensions, not measurements of the cured printed parts. Compared with the previous values (4.10, 1.14 and 5.49 mm), the cross cutout is slightly larger and the outer stem diameter is smaller.

#### Switch compatibility

The default dimensions were validated by physical printing on an Anycubic M3 Plus resin printer. Manual installation was successful on the following tested switches:

| Switch family | Fit test |
| --- | --- |
| Gateron MX-compatible | Passed |
| Outemu MX-compatible | Passed |
| Kailh MX-compatible | Passed |
| Gateron KS-33B LP 3.0 Red | Passed |
| Gateron KS-33B LP 3.0 Brown | Passed |
| Kailh low-profile (exact model unidentified) | Passed |

The maintainer reported that the manual insertion feel was comparable to that of standard MX keycaps. These results suggest that the adjusted dimensions compensate for the shrinkage and dimensional deviations of the tested printing process; they do not establish a universal shrinkage factor.

For reference, the [original Cherry MX keycap drawing](https://deskthority.net/wiki/File:Cherry_MX_1%C3%971_keycap_specification_(1983).pdf) specifies a 4.10 mm cross span (+0.05 mm), 1.17 ± 0.02 mm slot width and 5.60 ± 0.05 mm external stem diameter. The [Gateron KS-33B LP 3.0 mechanical drawing](https://www.gateron.com/u_file/2506/10/file/GATERONKS-33LowProfile30GreyHeronSwitch-KS-33BHB10B050NW-G13.pdf#page=8) specifies a 5.70 ± 0.05 mm inner collar diameter. With the Sculpt 5.40 mm stem, the nominal diametral clearance is 0.30 mm (0.15 mm radially), before print deviations.

No separate low-profile stem profile is required for these tested switches. Compatibility with other low-profile models, full-travel clearance and long-term retention have not been comprehensively verified. Recheck the fit after changing the resin, printer, orientation, exposure or post-processing.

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

### Main matrix row order

`ROW_NAMES = ("FN", "A", "B", "C", "D", "E")` defines the six rows in top-to-bottom order. `LAYOUT_ROWS = len(ROW_NAMES)` and `LAYOUT_COLUMNS = 8` determine the main matrix shape, 6 × 8 per hand. The first row (index 0) in `KEY_HEIGHT`, `KEY_ANGLES`, `KEY_FACE_TILT`, and each main mask or legend matrix is FN. Its existing geometry is preserved and it shares `LAYOUT_DIMPLE_DEPTH` and the standard main-row minimum-height rule.

The FN row has no separate configuration vectors. Enable or disable its keys by editing the first row of the physical profile's `left` and `right` masks. The thumb cluster remains separate.

### Layout profiles and coordinate IDs

`LAYOUT_PROFILES` contains four binary masks per profile: `left` and `right` (6 × 8, rows FN, A, B, C, D, E) and `thumb_left` and `thumb_right` (5). All masks and legends are in physical left-to-right order. Geometry for the main matrix and Fn is defined for the left hand and mirrored; thumb geometry is inner-to-outer.

- `original`: 58 keys (default).
- `custom`: all 106 positions enabled initially; edit its masks freely.
- `sofle`: 58 keys; three E-row keys and two thumb-cluster keys per hand.
- `lily58`: 58 keys; seven D-row keys, three E-row keys, and one thumb-cluster key per hand. Lower and Raise legends are on the inner D-row keys.
- `k03`: 60 keys; seven D-row keys, two E-row keys, and three thumb-cluster keys per hand. Lower and Raise legends are on the thumb cluster.
- `experimental`: 10 keys; only the five thumb-cluster keys per hand are enabled in the supplied test mask.
- `print_test`: five left-hand keys (LA2, LC4, LC6, LD7, LT3) for physical print tests.
- `sm62`: Space Mission 62; 62 keys, 27 main-matrix keys and four thumb-cluster keys per hand. The FN and E rows are disabled. Physical fit has not yet been verified.

FN positions are controlled exclusively by the first row of each main mask; the former `--fn-row` CLI option and `INCLUDE_FN_ROW` setting remain removed. When migrating a v4.3 custom profile, move each former FN vector into the first row of the corresponding main matrix and remove the separate vector.

Coordinate IDs are stable across profiles: `LA1`–`LA8`, `RFN1`–`RFN8`, `LE1`–`LE8`, `LT1`–`LT5`, etc. `E` is the bottom matrix row; `T` is the thumb cluster. In v4.3, the additional outer column is LA1–LE1/LFN1 on the left and RA8–RE8/RFN8 on the right. Previous left main/Fn IDs increase by one; right IDs and thumb IDs are unchanged. Existing key heights, angles and physical positions remain unchanged. `HOMING_KEYS = {"LC6", "RC3", "LT3", "RT3"}` retains the tactile marks at their original physical locations.

New outer-column geometry is linearly extrapolated from the two previous outermost positions:

| Row | Height (mm) | Pitch (°) | Left yaw (°) | Face tilt (°) |
| --- | ---: | ---: | ---: | ---: |
| FN | 17.1 | 12 | 4 | 6 |
| A | 15.0 | 9 | 4.5 | 4 |
| B | 12.9 | 6 | 5 | 2 |
| C | 12.3 | -3 | 5 | 0 |
| D | 14.0 | -9 | 4 | -4 |
| E | 17.0 | -8 | 4 | -4 |

The right outer column mirrors the yaw values. The outer positions are enabled where required by `sm62` and in `custom`, where every position is enabled.

Support angles are calculated from active keys only, using the same algorithm for every profile. Each main row, including FN, has its own support group. The thumb cluster remains a separate group. Very shallow supports omit bottom notches if the standard pair cannot fit. Both-hand export adds one pitch of separation between halves when both shared inner positions are enabled, avoiding coincident key centers; positions within each half are unchanged.

```bash
python Sculpt_keycaps_v4.py --list-layouts
python Sculpt_keycaps_v4.py --help
python Sculpt_keycaps_v4.py --layout custom --mode both --quality draft --no-legends --output custom.stl
```

CAD generation has been checked by the maintainer in earlier v4 revisions. The existing positions retain their geometry parameters. The extrapolated outer-column geometry and the Space Mission 62 layout require physical fit and print validation.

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
BACKSPACE = "\udb82\udf5c"  # Equivalent to "\U000F0B5C"
DELETE = "\udb83\ude7f"     # Equivalent to "\U000F0E7F"
INSERT = "Ins"
TOP_LEGEND_TEST = f"{BACKSPACE}\nF12"
```

Use `\n` to separate up to two lines. Define reusable icon constants before the matrices. In f-strings, write literal braces as `{{` and `}}`.

### Legend profiles

`LAYOUT_PROFILES` controls which physical key positions are active. `LEGEND_PROFILES` controls the top legends. Every physical profile must have a default, same-name legend profile; any number of additional legend profiles may share its mask. All legend profiles contain four required fields:

| Field | Shape | Meaning |
| --- | --- | --- |
| `left`, `right` | 6 × 8 | Main rows FN, A, B, C, D, E |
| `thumb_left`, `thumb_right` | 5 entries each | Thumb cluster |

All entries are strings in physical left-to-right order, including disabled positions. Do not mirror legend matrices manually. An empty string means no top engraving, not a disabled key. A nonempty legend on a disabled position is allowed and is used only when that position becomes active.

An additional optional field, `"parent_profile"`, declares which physical layout a legend profile is compatible with. If omitted, the legend profile's own name must match a physical layout. This is a compatibility link, not inheritance of matrix contents. Names alone (including shared prefixes) do not establish compatibility.

Select the physical profile and optionally override the legends in CQ-Editor:

```python
LAYOUT_PROFILE = "sofle"
LEGEND_PROFILE = None              # Automatically use "sofle"
# LEGEND_PROFILE = "sofle_test" # Explicit alternative
```

Or use the CLI:

```bash
python Sculpt_keycaps_v4.py --layout sofle --mode both --output sofle.stl
python Sculpt_keycaps_v4.py --layout sofle --legend-profile sofle_test --mode both --output sofle_test.stl
python Sculpt_keycaps_v4.py --layout lily58 --mode both --no-legends --output lily58_blank.stl
```

`--layout` overrides `LAYOUT_PROFILE`; `--legend-profile` overrides `LEGEND_PROFILE`. If neither the CLI nor the global setting assigns a legend profile, the generator automatically uses the selected physical layout's name. If an explicit legend selection is incompatible with the physical profile, generation stops with an error before creating CAD models. For instance, `--layout lily58 --legend-profile sofle_test` is invalid. The same validation applies with `--no-legends`.

The supplied `sofle_test` profile is an independent alternative for the `sofle` physical layout. It reuses the same physical mask without duplicating the physical profile. The default `sofle` legend profile places F1–F12 on the A row, starting with the backtick key; `sofle_test` places F1–F11 on the number/minus keys and F12 on the equals/plus key. Its four legend matrices and vectors are fully written out in the script and ready for direct editing.

These are engraved legends, not keyboard firmware mappings. Define the corresponding key actions in your keyboard firmware separately.

The `custom` legend profile supplies F1–F6 at LFN2–LFN7 and F7–F12 at RFN2–RFN7, with the first and eighth Fn positions on both hands blank. Other supplied profiles have empty Fn legends. Single-key mode validates the selected profiles but uses `TOP_LEGEND_TEST` instead of a profile matrix.

### Adding a layout or language variant

For a new physical layout, add a new mask and a same-name default legend profile. To change only the legends, add a legend profile with the appropriate `parent_profile` and reuse the existing mask.

#### Creating a new layout from scratch

Add the following code after both dictionary definitions and before running the generator. This complete example defines a 58-key layout with simple English legends, without copying another profile or importing anything:

```python
LAYOUT_PROFILES["my_layout"] = {
    "left": [
        [0, 0, 0, 0, 0, 0, 0, 0],  # FN
        [0, 1, 1, 1, 1, 1, 1, 0],  # A
        [0, 1, 1, 1, 1, 1, 1, 0],  # B
        [0, 1, 1, 1, 1, 1, 1, 0],  # C
        [0, 1, 1, 1, 1, 1, 1, 0],  # D
        [0, 0, 0, 1, 1, 0, 0, 0],  # E
    ],
    "right": [
        [0, 0, 0, 0, 0, 0, 0, 0],  # FN
        [0, 1, 1, 1, 1, 1, 1, 0],  # A
        [0, 1, 1, 1, 1, 1, 1, 0],  # B
        [0, 1, 1, 1, 1, 1, 1, 0],  # C
        [0, 1, 1, 1, 1, 1, 1, 0],  # D
        [0, 0, 0, 1, 1, 0, 0, 0],  # E
    ],
    "thumb_left":  [0, 1, 1, 1, 0],
    "thumb_right": [0, 1, 1, 1, 0],
}

LEGEND_PROFILES["my_layout"] = {
    "left": [
        ["", "", "", "", "", "", "", ""],  # FN
        ["", "` ~", "1 !", "2 @", "3 #", "4 $", "5 %", ""],  # A
        ["", "Esc", "Q",   "W",   "E",   "R",   "T",   ""],  # B
        ["", "Tab", "A",   "S",   "D",   "F",   "G",   ""],  # C
        ["", "Shift", "Z", "X",   "C",   "V",   "B",   ""],  # D
        ["", "",    "",    "Ctrl", "Cmd", "",  "",    ""],  # E
    ],
    "right": [
        ["", "", "", "", "", "", "", ""],  # FN
        ["", "6 ^", "7 &", "8 *", "9 (", "0 )", "- _", ""],  # A
        ["", "Y",   "U",   "I",   "O",   "P",   "Bksp", ""], # B
        ["", "H",   "J",   "K",   "L",   "; :", "'", ""],    # C
        ["", "N",   "M",   "Up",  ", <", ". >", "/ ?", ""],  # D
        ["", "",    "",    "Down", "Right", "", "", ""],    # E
    ],
    "thumb_left":  ["", "Alt", "Lower", "Space", ""],
    "thumb_right": ["", "Enter", "Raise", "Left", ""],
}
```

Edit the binary masks to match your physical layout (`1` = generate a key, `0` = skip it), and edit the corresponding legend strings. Keep all four fields and all matrix positions, including disabled ones. Both halves use physical left-to-right order. Empty legend strings leave the top surface unengraved.

Select the new profile with `LAYOUT_PROFILE = "my_layout"` in the script (after the profile definitions), or use the CLI:

```bash
python Sculpt_keycaps_v4.py --list-layouts
python Sculpt_keycaps_v4.py --layout my_layout --mode both --output my_layout.stl
```

#### Creating an independent legend variant for an existing layout

For extensive edits, define a complete, independent set of legend matrices in `LEGEND_PROFILES`, just like the supplied `sofle_test` block. Add the physical layout name as `parent_profile`. For example, the following is a standalone blank legend profile ready to fill in manually (fill in the empty strings with your own legends):

```python
LEGEND_PROFILES["sofle_germany"] = {
    "parent_profile": "sofle",
    "left": [
        ["", "", "", "", "", "", "", ""],  # FN
        ["", "", "", "", "", "", "", ""],  # A
        ["", "", "", "", "", "", "", ""],  # B
        ["", "", "", "", "", "", "", ""],  # C
        ["", "", "", "", "", "", "", ""],  # D
        ["", "", "", "", "", "", "", ""],  # E
    ],
    "right": [
        ["", "", "", "", "", "", "", ""],  # FN
        ["", "", "", "", "", "", "", ""],  # A
        ["", "", "", "", "", "", "", ""],  # B
        ["", "", "", "", "", "", "", ""],  # C
        ["", "", "", "", "", "", "", ""],  # D
        ["", "", "", "", "", "", "", ""],  # E
    ],
    "thumb_left":  ["", "", "", "", ""],
    "thumb_right": ["", "", "", "", ""],
}
```

No new entry in `LAYOUT_PROFILES` is needed. Alternatively, start with the complete existing `sofle_test` block by copying its literal matrices into a new entry.

#### Creating a legend variant with deepcopy

For a small number of changed legends, use a deep copy instead. Add the following after both dictionary definitions and before running the generator (as an alternative to the independent example above):

```python
from copy import deepcopy

LEGEND_PROFILES["sofle_germany"] = deepcopy(LEGEND_PROFILES["sofle"])
LEGEND_PROFILES["sofle_germany"]["parent_profile"] = "sofle"

# Example: customize individual positions (zero-based indices).
LEGEND_PROFILES["sofle_germany"]["left"][4][2] = "Y"
LEGEND_PROFILES["sofle_germany"]["right"][2][1] = "Z"
```

These two edits are illustrative, not a complete German layout. A deep copy prevents modifications of the original matrices at runtime, but it is recreated from the base legend profile on each script run. Independent literal matrices are preferable for extensive editing.

Select either variant with:

```bash
python Sculpt_keycaps_v4.py --layout sofle --legend-profile sofle_germany --mode both --output sofle_germany.stl
```

The generator validates the presence of a same-name default legend profile for every physical layout; optional parent references must point directly to an existing physical layout. It also checks all four required fields, matrix dimensions, binary mask values, string legend values, and selected layout/legend compatibility. Missing defaults, unknown parents, and incompatible selections are configuration errors; there are no fallback legends.

`--list-layouts` lists the available physical profiles, their active key counts, and compatible legend profiles (the first in each row is the automatic selection):

```text
PROFILE               LEFT RIGHT TOTAL  DEFAULT  COMPATIBLE LEGEND PROFILES
original                29    29    58  *        original
custom                  53    53   106           custom
sofle                   29    29    58           sofle, sofle_test
lily58                  29    29    58           lily58
k03                     30    30    60           k03
sm62                    31    31    62           sm62
experimental             5     5    10           experimental
print_test               5     0     5           print_test
```

Examples of individual legend entries:

```python
"Q Й"                      # Mixed alphabets
"1 !\nF1"                  # Two lines
f"{BACKSPACE}\nF12"        # Icon and text
f"{SPACE}\n{INSERT}"       # Space and Insert
f"{DELETE}"                # Delete icon
f"] }} Ъ\n{LOWER_LAYER}"   # Literal brace and layer icon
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

The generated models are designed to be placed on the print bed at a print-friendly angle. The default stem dimensions have been tested on an Anycubic M3 Plus. Final fit may still require small tolerance adjustments depending on your printer, material, slicer profile, print orientation, and stem calibration. See [Switch compatibility](#switch-compatibility) for the tested switch families.

## Acknowledgments

This project was inspired in part by [key-sweep](https://github.com/sammy-hughes/key-sweep) by Sammy Hughes.

## License

See [LICENSE](./LICENSE).

# =============================================================================
# Sculpt v4.4 - Parametric Keycap Generator by Ergohaven
# =============================================================================

__version__ = "4.4"

import math
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from typing import List, Optional, Tuple

import cadquery as cq
from OCP.BRepIntCurveSurface import BRepIntCurveSurface_Inter
from OCP.gp import gp_Lin

from OCP.BRepBuilderAPI import BRepBuilderAPI_GTransform, BRepBuilderAPI_Transform
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.gp import (
    gp_Ax2, gp_Dir, gp_GTrsf, gp_Mat, gp_Pnt, gp_Trsf, gp_Vec, gp_XYZ,
)
from OCP.BRepAdaptor import BRepAdaptor_CompCurve
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.GCPnts import GCPnts_UniformAbscissa
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.TColgp import TColgp_HArray1OfPnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_SOLID, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS


# Keycap tuning parameters.
KC_BASE_WIDTH = 15.8                     # Base footprint width in mm.
KC_FACE_WIDTH = 7.5                      # Top surface width in mm.
KC_BASE_RADIUS = 1.125                   # Base corner radius in mm.
KC_FACE_RADIUS = 3.5                     # Top surface corner radius in mm.
KC_CAVITY_SCALE = 0.85                   # Inner cavity XY scale factor.
KC_SUPPORT_TOP_THIN = 0.5                # Thin support thickness near the top in mm.
KC_SUPPORT_ANGLE = 25.0                  # Default support wedge angle in degrees.
KC_SLICES = 30                           # Loft slice count.
KC_DIMPLE_INSET = -0.75                  # Dimple inset offset in mm.
KC_DIMPLE_TRANSITION_FILLET = 0.5        # Dimple seam softening radius in mm.
KC_TOP_THICKNESS_MIN = 1.0               # Minimum top shell thickness in mm.


# =============================================================================
# Keycap mounting interface reference dimensions (mm)
#
# Switch                 Cross X/Y    H-arm width   V-arm width   Inner collar
# -----------------------------------------------------------------------------
# Cherry MX              ~4.00        1.25-1.30     1.05-1.10     None
# Gateron KS-9           4.00         1.28 +/-0.04  1.10 +/-0.04  Model-specific
# Gateron KS-33B LP 3.0  4.00         1.28 +/-0.04  1.10 +/-0.04  5.70 +/-0.05
# Kailh BOX PG1511F      4.00         1.10 +/-0.02  1.30 +/-0.02  ~6.00 (square)
#
# Keycap                 Cross span   Slot width    Outer stem diameter
# -----------------------------------------------------------------------------
# Cherry MX (1983)       4.10 +0.05   1.17 +/-0.02  5.60 +/-0.05
# Sculpt v4 (previous)   4.10         1.14          5.49
# Sculpt v4 (tested)     4.20         1.20          5.40
#
# KS-33B / Sculpt nominal diametral clearance: 0.30 mm.
# KS-33B / Sculpt nominal radial clearance:    0.15 mm.
# Minimum radial clearance at the specified KS-33B collar tolerance: 0.125 mm
# (assuming the printed stem matches its nominal CAD diameter).
#
# Sources:
# - Cherry MX 1x1 keycap specification (1983)
# - Gateron KS-9 G Pro 3.0 mechanical drawing
# - Gateron KS-33B mechanical drawing, M002 (2024-07-03)
# - Kailh PG1511F mechanical drawing
#
# Note: Kailh BOX collar dimensions are approximate.
# Actual fit depends on manufacturing tolerances, material and print accuracy.
# =============================================================================


# Stem tuning parameters.
STEM_BASE_HEIGHT = 3.6                   # Stem post height in mm.
STEM_BASE_SPACING = 11.0                 # Multi-post spacing in mm.
STEM_KEY_WIDTH = 18.0                    # Reference key width for stem placement.
STEM_BASE_LIFT = 0.0                     # Stem lift above the local base in mm.
# Previous nominal dimensions (retained for reference).
# STEM_WING_BREADTH = 4.1
# STEM_WING_THICKNESS = 1.14
# STEM_OUTER_DIAMETER = 5.49

# Default dimensions validated by resin printing on an Anycubic M3 Plus.
# Manual fit verified on MX-style Gateron, Outemu and Kailh switches,
# Gateron KS-33B LP 3.0 Red and Brown, and unidentified Kailh low-profile
# switches. Insertion feel was comparable to that of standard MX keycaps.
# These values appear to compensate for the tested printing process.
# Recheck fit after changing resin, printer, exposure or post-processing.
# This is a fit test, not a guarantee of full-travel or long-term compatibility.
STEM_WING_BREADTH = 4.2                  # Cross wing breadth in mm.
STEM_WING_THICKNESS = 1.2                # Cross wing thickness in mm.
STEM_OUTER_DIAMETER = 5.4                # Outer stem cylinder diameter in mm.


# Keycap tuning parameters.
LAYOUT_UNIT = 19.05                      # Key pitch in mm.
LAYOUT_DIMPLE_DEPTH = 1.2                # Top dimple depth in mm.
DEFAULT_FACE_TILT = 0.0                  # Extra local face tilt in degrees.
KEYCAP_BOOT_HEIGHT = 3.0                 # Keycap boot height in mm.
STEM_BOOT_HEIGHT = 3.2                   # Stem boot height in mm.
KEYCAP_SKIRT_BOTTOM_LIFT = 0.5           # Raise the actual keycap skirt bottom in mm.
STEM_BODY_CONTACT_OVERLAP = 0.15         # Small stem overlap into the shifted body cavity.
SYMBOL_DEPTH = -3.25                     # Inner wall legend depth in mm.
LAYOUT_COLUMNS = 8                       # Matrix column count.
ROW_NAMES = ("FN", "A", "B", "C", "D", "E")
LAYOUT_ROWS = len(ROW_NAMES)             # Matrix row count.


# Left-hand tilt matrix: rows are FN, A, B, C, D and E (bottom matrix row);
# cells within each row represent keys from left to right.
# Each (pitch, yaw) pair sets longitudinal and lateral tilt in degrees.
# KEY_FACE_TILT is added to pitch; use layout masks to disable keys.
# The right half is mirrored automatically.
KEY_ANGLES = [
    [(12.0, 4.0),  (12.0, 5.0), (12.0, 6.0), (12.0, 2.5), (12.0, -2.5), (12.0, -7.5), (12.0, -7.5), (12.0, -7.5)],  # FN
    [( 9.0, 4.5), ( 9.0, 5.5), ( 9.0, 6.5), ( 9.0, 2.5), ( 9.0, -2.5), ( 9.0, -7.5), ( 9.0, -7.5), ( 9.0, -7.5)],  # A
    [( 6.0, 5.0), ( 6.0, 6.0), ( 6.0, 7.0), ( 6.0, 2.5), ( 6.0, -2.5), ( 6.0, -7.5), ( 6.0, -7.5), ( 6.0, -7.5)],  # B
    [(-3.0, 5.0), (-3.0, 6.0), (-3.0, 7.0), (-3.0, 2.5), (-3.0, -2.5), (-3.0, -7.5), (-3.0, -7.5), (-3.0, -7.5)],  # C
    [(-9.0, 4.0), (-9.0, 5.5), (-9.0, 7.0), (-9.0, 2.5), (-9.0, -2.5), (-9.0, -7.5), (-9.0, -7.5), (-9.0, -7.5)],  # D
    [(-8.0, 4.0), (-8.0, 5.5), (-8.0, 7.0), (-8.0, 2.5), (-8.0, -2.5), (-8.0, -7.5), (-8.0, -7.5), (-8.0, -7.5)],  # E
]

KEY_FACE_TILT = [
    [6.0,       6.0,         6.0,         6.0,         6.0,          6.0,          6.0,          6.0    ],  # FN
    [ 4.0,  4.0,  4.0,  4.0,  4.0,  4.0,  4.0,  4.0],  # A
    [ 2.0,  2.0,  2.0,  2.0,  2.0,  2.0,  2.0,  2.0],  # B
    [ 0.0,  0.0,  0.0,  0.0,  0.0,  0.0,  0.0,  0.0],  # C
    [-4.0, -4.0, -4.0, -4.0, -4.0, -4.0, -4.0, -4.0],  # D
    [-4.0, -4.0, -4.0, -4.0, -4.0, -4.0, -4.0, -4.0],  # E
]

KEY_HEIGHT = [
    [17.1, 15.6, 14.1, 12.1, 12.3, 14.1, 15.6, 17.1],  # FN
    [15.0, 13.0, 11.0,  9.0,  9.0, 11.0, 13.0, 15.0],  # A
    [12.9, 10.4,  7.9,  5.9,  5.7,  7.9, 10.4, 12.9],  # B
    [12.3,  9.8,  7.3,  5.0,  5.0,  6.8,  9.3, 11.8],  # C
    [14.0, 12.0, 10.0,  8.0,  8.0,  9.5, 11.8, 14.1],  # D
    [17.0, 15.0, 13.0, 11.0, 11.0, 12.5, 14.8, 17.1],  # E
]

# Thumb geometry: inner to outer on both hands.
THUMB_HEIGHTS   = (     7.5,        9.0,       10.5,       12.0,       13.5    )
THUMB_SWEEP     = [ (8.0, 4.0), (8.0, 5.0), (8.0, 6.0), (8.0, 7.0), (8.0, 8.0) ]
THUMB_FACE_TILT = [     2.0,        2.0,        2.0,        2.0,        2.0    ]
THUMB_DIMPLE_DEPTH = 0.0

# All profile masks and legends use physical left-to-right order.
LAYOUT_PROFILE = "original"
LEGEND_PROFILE = None  # None: use the legend profile with the same name as LAYOUT_PROFILE.
LAYOUT_PROFILES = {
    # Compatible with EH:Phenom, EH:K:04 and EH:K:03 with some reservations
    'original': {
        'left': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 1, 1, 1, 1, 1, 1, 0],  # A
            [0, 1, 1, 1, 1, 1, 1, 0],  # B
            [0, 1, 1, 1, 1, 1, 1, 0],  # C
            [0, 1, 1, 1, 1, 1, 1, 0],  # D
            [0, 0, 0, 1, 1, 0, 0, 0],  # E
        ],
        'right': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 1, 1, 1, 1, 1, 1, 0],  # A
            [0, 1, 1, 1, 1, 1, 1, 0],  # B
            [0, 1, 1, 1, 1, 1, 1, 0],  # C
            [0, 1, 1, 1, 1, 1, 1, 0],  # D
            [0, 0, 0, 1, 1, 0, 0, 0],  # E
        ],
        'thumb_left':  [0, 1, 1, 1, 0],
        'thumb_right': [0, 1, 1, 1, 0],
    },
    # All keys
    'custom': {
        'left': [
            [1, 1, 1, 1, 1, 1, 1, 1],  # FN
            [1, 1, 1, 1, 1, 1, 1, 1],  # A
            [1, 1, 1, 1, 1, 1, 1, 1],  # B
            [1, 1, 1, 1, 1, 1, 1, 1],  # C
            [1, 1, 1, 1, 1, 1, 1, 1],  # D
            [1, 1, 1, 1, 1, 1, 1, 1],  # E
        ],
        'right': [
            [1, 1, 1, 1, 1, 1, 1, 1],  # FN
            [1, 1, 1, 1, 1, 1, 1, 1],  # A
            [1, 1, 1, 1, 1, 1, 1, 1],  # B
            [1, 1, 1, 1, 1, 1, 1, 1],  # C
            [1, 1, 1, 1, 1, 1, 1, 1],  # D
            [1, 1, 1, 1, 1, 1, 1, 1],  # E
        ],
        'thumb_left':  [1, 1, 1, 1, 1],
        'thumb_right': [1, 1, 1, 1, 1],
    },
    # Tested on Sofle V2 MX
    'sofle': {
        'left': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 1, 1, 1, 1, 1, 1, 0],  # A
            [0, 1, 1, 1, 1, 1, 1, 0],  # B
            [0, 1, 1, 1, 1, 1, 1, 0],  # C
            [0, 1, 1, 1, 1, 1, 1, 0],  # D
            [0, 0, 0, 1, 1, 1, 0, 0],  # E
        ],
        'right': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 1, 1, 1, 1, 1, 1, 0],  # A
            [0, 1, 1, 1, 1, 1, 1, 0],  # B
            [0, 1, 1, 1, 1, 1, 1, 0],  # C
            [0, 1, 1, 1, 1, 1, 1, 0],  # D
            [0, 0, 1, 1, 1, 0, 0, 0],  # E
        ],
        'thumb_left':  [0, 0, 1, 1, 0],
        'thumb_right': [0, 1, 1, 0, 0],
    },
    # Not tested on the Lily58, but judging by the dimensions and my experience with the Sofle, it should be a near-perfect fit.
    'lily58': {
        'left': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 1, 1, 1, 1, 1, 1, 0],  # A
            [0, 1, 1, 1, 1, 1, 1, 0],  # B
            [0, 1, 1, 1, 1, 1, 1, 0],  # C
            [0, 1, 1, 1, 1, 1, 1, 1],  # D
            [0, 0, 0, 1, 1, 1, 0, 0],  # E
        ],
        'right': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 1, 1, 1, 1, 1, 1, 0],  # A
            [0, 1, 1, 1, 1, 1, 1, 0],  # B
            [0, 1, 1, 1, 1, 1, 1, 0],  # C
            [1, 1, 1, 1, 1, 1, 1, 0],  # D
            [0, 0, 1, 1, 1, 0, 0, 0],  # E
        ],
        'thumb_left':  [0, 0, 0, 1, 0],
        'thumb_right': [0, 1, 0, 0, 0],
    },
    # Not tested on the EH:K:03, but judging by the dimensions and my experience with the Sofle, it should be a near-perfect fit.
    'k03': {
        'left': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 1, 1, 1, 1, 1, 1, 0],  # A
            [0, 1, 1, 1, 1, 1, 1, 0],  # B
            [0, 1, 1, 1, 1, 1, 1, 0],  # C
            [0, 1, 1, 1, 1, 1, 1, 1],  # D
            [0, 0, 0, 1, 1, 0, 0, 0],  # E
        ],
        'right': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 1, 1, 1, 1, 1, 1, 0],  # A
            [0, 1, 1, 1, 1, 1, 1, 0],  # B
            [0, 1, 1, 1, 1, 1, 1, 0],  # C
            [1, 1, 1, 1, 1, 1, 1, 0],  # D
            [0, 0, 0, 1, 1, 0, 0, 0],  # E
        ],
        'thumb_left':  [0, 1, 1, 1, 0],
        'thumb_right': [0, 1, 1, 1, 0],
    },
    # Not tested on the Space Mission 62
    'sm62': {
        'left': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 1, 1, 1, 1, 1, 1, 0],  # A
            [1, 1, 1, 1, 1, 1, 1, 0],  # B
            [1, 1, 1, 1, 1, 1, 1, 0],  # C
            [1, 1, 1, 1, 1, 1, 1, 0],  # D
            [0, 0, 0, 0, 0, 0, 0, 0],  # E
        ],
        'right': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 1, 1, 1, 1, 1, 1, 0],  # A
            [0, 1, 1, 1, 1, 1, 1, 1],  # B
            [0, 1, 1, 1, 1, 1, 1, 1],  # C
            [0, 1, 1, 1, 1, 1, 1, 1],  # D
            [0, 0, 0, 0, 0, 0, 0, 0],  # E
        ],
        'thumb_left':  [0, 1, 1, 1, 1],
        'thumb_right': [1, 1, 1, 1, 0],
    },
    # Experiment for EH:K:04, EH:Phenom and Sofle. Useful for those who press the thumb-cluster keys exclusively with their thumb.
    'experimental': {
        'left': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 0, 0, 0, 0, 0, 0, 0],  # A
            [0, 0, 0, 0, 0, 0, 0, 0],  # B
            [0, 0, 0, 0, 0, 0, 0, 0],  # C
            [0, 0, 0, 0, 0, 0, 0, 0],  # D
            [0, 0, 0, 0, 0, 0, 0, 0],  # E
        ],
        'right': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 0, 0, 0, 0, 0, 0, 0],  # A
            [0, 0, 0, 0, 0, 0, 0, 0],  # B
            [0, 0, 0, 0, 0, 0, 0, 0],  # C
            [0, 0, 0, 0, 0, 0, 0, 0],  # D
            [0, 0, 0, 0, 0, 0, 0, 0],  # E
        ],
        'thumb_left':  [1, 1, 1, 1, 1],
        'thumb_right': [1, 1, 1, 1, 1],
    },
    # For 3D print tests
    'print_test': {
        'left': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 1, 0, 0, 0, 0, 0, 0],  # A
            [0, 0, 0, 0, 0, 0, 0, 0],  # B
            [0, 0, 0, 1, 0, 1, 0, 0],  # C
            [0, 0, 0, 0, 0, 0, 1, 0],  # D
            [0, 0, 0, 0, 0, 0, 0, 0],  # E
        ],
        'right': [
            [0, 0, 0, 0, 0, 0, 0, 0],  # FN
            [0, 0, 0, 0, 0, 0, 0, 0],  # A
            [0, 0, 0, 0, 0, 0, 0, 0],  # B
            [0, 0, 0, 0, 0, 0, 0, 0],  # C
            [0, 0, 0, 0, 0, 0, 0, 0],  # D
            [0, 0, 0, 0, 0, 0, 0, 0],  # E
        ],
        'thumb_left':  [0, 0, 1, 0, 0],
        'thumb_right': [0, 0, 0, 0, 0],
    },
}
HOMING_KEYS = {"LC6", "RC3", "LT3", "RT3"}

# Top engraving. Right matrix is in physical left-to-right order.
# Thumb legends are in physical left-to-right order.
TOP_LEGEND_ENABLED = True  # Default; override with --legends / --no-legends
TOP_LEGEND_FONT = "JetBrainsMono Nerd Font Propo"
TOP_LEGEND_FONT_KIND = "bold"
# Set to an absolute path or a path relative to this script, e.g.
# "fonts/JetBrainsMonoNerdFont-Bold.ttf" (font must be supplied separately).
# Use None to resolve the exact family/style via Linux fontconfig (fc-match).
# Explicit paths take precedence.
# try this: fc-list | grep -i "JetBrainsMono" | grep -i "Nerd"
# TOP_LEGEND_FONT_PATH = "/usr/share/fonts/TTF/JetBrainsMonoNerdFontPropo-Bold.ttf"
TOP_LEGEND_FONT_PATH = None
TOP_LEGEND_SIZE = 3.8
TOP_LEGEND_DEPTH = 0.3
TOP_LEGEND_MAX_WIDTH = 10.0
TOP_LEGEND_MAX_HEIGHT = 8.0
TOP_LEGEND_LINE_GAP = 1.0
TOP_LEGEND_OFFSET_X = 0.0
TOP_LEGEND_OFFSET_Y = 0.0
TOP_LEGEND_MIN_REMAINING = 0.5
# TOP_LEGEND_TEST = "1 !\nF1"
# Nerd Font icons
# BACKSPACE = "\udb80\udf0d"
# DELETE = "\udb80\uddb4"
# BACKSPACE = "\udb80\udc6e"
# DELETE = "\udb83\ude7e"
BACKSPACE = "\udb82\udf5c"
DELETE = "\udb83\ude7f"
ENTER = "\udb80\udf11"
SPACE = "\udb84\udc50"
TAB = "\udb80\udf12"
CAPS = "\udb81\ude32"
CMD = "\udb81\ude33"
CTRL = "\udb81\ude34"
ALT = "\udb81\ude35"
SHIFT = "\udb81\ude36"
# LEFT = "\uf104"
# RIGHT = "\uf105"
# UP = "\uf106"
# DOWN = "\uf107"
# HOME = "\uf100"
# END = "\uf101"
# PGUP = "\uf102"
# PGDN = "\uf103"
LEFT = "\ueb6f"
RIGHT = "\ueb70"
UP = "\ueb71"
DOWN = "\ueb6e"
HOME = "Home"
END = "End"
PGUP = "PgUp"
PGDN = "PgDn"
INSERT = "Ins"
LOWER_LAYER = "\udb83\ude4c"
RAISE_LAYER = "\udb83\ude4d"
TUX = "\udb80\udf3d"
# CLUBS = "\udb86\udca2"
# DIAMONDS = "\udb86\udca6"
# HEARTS = "\udb86\udcaa"
# SPADES = "\udb86\udcae"
CLUBS = "\udb86\udca5"
DIAMONDS = "\udb86\udca9"
HEARTS = "\udb86\udcad"
SPADES = "\udb86\udcb1"
# Usage examples:
TOP_LEGEND_TEST = f"{SHIFT} {CAPS}"
# Legend matrices are in physical left-to-right order.
# Disabled positions may retain legends; only active keys are generated.
# Left half:  disabled column on the right.
# Right half: disabled column on the left.
# Do not mirror legend matrices automatically.
# Alternative legend profiles declare parent_profile (physical layout name);
# variants contain their own six matrices and do not inherit legends.
# Homing bumps: F, J, LowerLayer, RaiseLayer.
LEGEND_PROFILES = {
    "original": {
        "left": [
            ["", "",                "",        "",        "",        "",        "",        ""], # FN
            ["", "` ~ Ё\nF1",       "1 !\nF2", "2 @\nF3", "3 #\nF4", "4 $\nF5", "5 %\nF6", ""], # A
            ["", "Esc",             "Q Й",     "W Ц",     "E У",     "R К",     "T Е",     ""], # B
            ["", f"{TAB}",          "A Ф",     "S Ы",     "D В",     "F А",     "G П",     ""], # C
            ["", f"{SHIFT} {CAPS}", "Z Я",     "X Ч",     "C С",     "V М",     "B И",     ""], # D
            ["", "",                "",        f"{CTRL}", f"{CMD}",  "",        "",        ""], # E
        ],
        "right": [
            ["", "",             "",               "",                "",              "",          "",         ""], # FN
            ["", "6 ^\nF7",      "7 &\nF8",        "8 *\nF9",         "9 (\nF10",      "0 )\nF11",  "- _\nF12", ""], # A
            ["", f"Y Н\n{HOME}", f"U Г\n{PGDN}",   f"I Ш\n{PGUP}",    f"O Щ\n{END}",   "P З\nPrSc", "= +",      ""], # B
            ["", f"H Р\n{LEFT}", f"J О\n{DOWN}",   f"K Л\n{UP}",      f"L Д\n{RIGHT}", "; : Ж",     "\" \' Э",  ""], # C
            ["", "N Т",          "M Ь",            ", < Б",           ". > Ю",         "/ ? . ,",   "\\ |",     ""], # D
            ["", "",             "",               "[ { Х",           "] } Ъ",         "",          "",         ""], # E
        ],
        "thumb_left":  ["", f"{ALT}",   f"{LOWER_LAYER}", f"{SPACE}",     ""],
        "thumb_right": ["", f"{ENTER}", f"{RAISE_LAYER}", f"{BACKSPACE}", ""],
    },
    "custom": {
        "left": [
            ["", "F1",              "F2",      "F3",      "F4",      "F5",      "F6",      ""], # FN
            ["", "` ~ Ё\nF1",       "1 !\nF2", "2 @\nF3", "3 #\nF4", "4 $\nF5", "5 %\nF6", ""], # A
            ["", "Esc",             "Q Й",     "W Ц",     "E У",     "R К",     "T Е",     ""], # B
            ["", f"{TAB}",          "A Ф",     "S Ы",     "D В",     "F А",     "G П",     ""], # C
            ["", f"{SHIFT} {CAPS}", "Z Я",     "X Ч",     "C С",     "V М",     "B И",     ""], # D
            ["", "",                "",        f"{CTRL}", f"{CMD}",  "",        "",        ""], # E
        ],
        "right": [
            ["", "F7",           "F8",             "F9",              "F10",           "F11",       "F12",      ""], # FN
            ["", "6 ^\nF7",      "7 &\nF8",        "8 *\nF9",         "9 (\nF10",      "0 )\nF11",  "- _\nF12", ""], # A
            ["", f"Y Н\n{HOME}", f"U Г\n{PGDN}",   f"I Ш\n{PGUP}",    f"O Щ\n{END}",   "P З\nPrSc", "= +",      ""], # B
            ["", f"H Р\n{LEFT}", f"J О\n{DOWN}",   f"K Л\n{UP}",      f"L Д\n{RIGHT}", "; : Ж",     "\" \' Э",  ""], # C
            ["", "N Т",          "M Ь",            ", < Б",           ". > Ю",         "/ ? . ,",   "\\ |",     ""], # D
            ["", "",             "",               "[ { Х",           "] } Ъ",         "",          "",         ""], # E
        ],
        "thumb_left":  ["", f"{ALT}",   f"{LOWER_LAYER}", f"{SPACE}",     ""],
        "thumb_right": ["", f"{ENTER}", f"{RAISE_LAYER}", f"{BACKSPACE}", ""],
    },
    "sofle": {
        "left": [
            ["", "",                "",        "",        "",        "",        "",        ""], # FN
            ["", "` ~ Ё\nF1",       "1 !\nF2", "2 @\nF3", "3 #\nF4", "4 $\nF5", "5 %\nF6", ""], # A
            ["", "Esc",             "Q Й",     "W Ц",     "E У",     "R К",     "T Е",     ""], # B
            ["", f"{TAB}",          "A Ф",     "S Ы",     "D В",     "F А",     "G П",     ""], # C
            ["", f"{SHIFT} {CAPS}", "Z Я",     "X Ч",     "C С",     "V М",     "B И",     ""], # D
            ["", "",                 "",       f"{CTRL}", f"{CMD}",  f"{ALT}",  "",        ""], # E
        ],
        "right": [
            ["", "",             "",               "",                "",              "",          "",         ""], # FN
            ["", "6 ^\nF7",      "7 &\nF8",        "8 *\nF9",         "9 (\nF10",      "0 )\nF11",  "- _\nF12", ""], # A
            ["", f"Y Н\n{HOME}", f"U Г\n{PGDN}",   f"I Ш\n{PGUP}",    f"O Щ\n{END}",   "P З\nPrSc", "= +",      ""], # B
            ["", f"H Р\n{LEFT}", f"J О\n{DOWN}",   f"K Л\n{UP}",      f"L Д\n{RIGHT}", "; : Ж",     "\" \' Э",  ""], # C
            ["", "N Т",          "M Ь",            ", < Б",           ". > Ю",         "/ ? . ,",   "\\ |",     ""], # D
            ["", "",             f"{BACKSPACE}",   "[ { Х",           "] } Ъ",         "",          "",         ""], # E
        ],
        "thumb_left":  ["", "",         f"{LOWER_LAYER}", f"{SPACE}", ""],
        "thumb_right": ["", f"{ENTER}", f"{RAISE_LAYER}", "",         ""],
    },
    "sofle_test": {
        "parent_profile": "sofle",
        "left": [
            ["", "",                "",        "",        "",        "",        "",        ""], # FN
            ["", "` ~ Ё",           "1 !\nF1", "2 @\nF2", "3 #\nF3", "4 $\nF4", "5 %\nF5", ""], # A
            ["", "Esc",             "Q Й",     "W Ц",     "E У",     "R К",     "T Е",     ""], # B
            ["", f"{TAB}",          "A Ф",     "S Ы",     "D В",     "F А",     "G П",     ""], # C
            ["", f"{SHIFT} {CAPS}", "Z Я",     "X Ч",     "C С",     "V М",     "B И",     ""], # D
            ["", "",                 "",       f"{CTRL}", f"{CMD}",  f"{ALT}",  "",        ""], # E
        ],
        "right": [
            ["", "",             "",               "",                "",              "",          "",         ""], # FN
            ["", "6 ^\nF6",      "7 &\nF7",        "8 *\nF8",         "9 (\nF9",       "0 )\nF10",  "- _\nF11", ""], # A
            ["", f"Y Н\n{HOME}", f"U Г\n{PGDN}",   f"I Ш\n{PGUP}",    f"O Щ\n{END}",   "P З\nPrSc", "= +\nF12", ""], # B
            ["", f"H Р\n{LEFT}", f"J О\n{DOWN}",   f"K Л\n{UP}",      f"L Д\n{RIGHT}", "; : Ж",     "\" \' Э",  ""], # C
            ["", "N Т",          "M Ь",            ", < Б",           ". > Ю",         "/ ? . ,",   "\\ |",     ""], # D
            ["", "",             f"{BACKSPACE}",   "[ { Х",           "] } Ъ",         "",          "",         ""], # E
        ],
        "thumb_left":  ["", "",         f"{LOWER_LAYER}", f"{SPACE}", ""],
        "thumb_right": ["", f"{ENTER}", f"{RAISE_LAYER}", "",         ""],
    },
    "lily58": {
        "left": [
            ["", "",                "",        "",        "",        "",        "",        ""              ], # FN
            ["", "` ~ Ё\nF1",       "1 !\nF2", "2 @\nF3", "3 #\nF4", "4 $\nF5", "5 %\nF6", ""              ], # A
            ["", "Esc",             "Q Й",     "W Ц",     "E У",     "R К",     "T Е",     ""              ], # B
            ["", f"{TAB}",          "A Ф",     "S Ы",     "D В",     "F А",     "G П",     ""              ], # C
            ["", f"{SHIFT} {CAPS}", "Z Я",     "X Ч",     "C С",     "V М",     "B И",     f"{LOWER_LAYER}"], # D
            ["", "",                "",        f"{CTRL}", f"{CMD}",  f"{ALT}",  "",        ""              ], # E
        ],
        "right": [
            ["",               "",             "",               "",                "",              "",          "",         ""], # FN
            ["",               "6 ^\nF7",      "7 &\nF8",        "8 *\nF9",         "9 (\nF10",      "0 )\nF11",  "- _\nF12", ""], # A
            ["",               f"Y Н\n{HOME}", f"U Г\n{PGDN}",   f"I Ш\n{PGUP}",    f"O Щ\n{END}",   "P З\nPrSc", "= +",      ""], # B
            ["",               f"H Р\n{LEFT}", f"J О\n{DOWN}",   f"K Л\n{UP}",      f"L Д\n{RIGHT}", "; : Ж",     "\" \' Э",  ""], # C
            [f"{RAISE_LAYER}", "N Т",          "M Ь",            ", < Б",           ". > Ю",         "/ ? . ,",   "\\ |",     ""], # D
            ["",               "",             f"{BACKSPACE}",   "[ { Х",           "] } Ъ",         "",          "",         ""], # E
        ],
        "thumb_left":  ["", "",         "", f"{SPACE}", ""],
        "thumb_right": ["", f"{ENTER}", "", "",         ""],
    },
    "k03": {
        "left": [
            ["", "",                "",        "",        "",        "",        "",        ""        ], # FN
            ["", "` ~ Ё\nF1",       "1 !\nF2", "2 @\nF3", "3 #\nF4", "4 $\nF5", "5 %\nF6", ""        ], # A
            ["", "Esc",             "Q Й",     "W Ц",     "E У",     "R К",     "T Е",     ""        ], # B
            ["", f"{TAB}",          "A Ф",     "S Ы",     "D В",     "F А",     "G П",     ""        ], # C
            ["", f"{SHIFT} {CAPS}", "Z Я",     "X Ч",     "C С",     "V М",     "B И",     f"{CLUBS}"], # D
            ["", "",                "",        f"{CTRL}", f"{CMD}",  "",        "",        ""        ], # E
        ],
        "right": [
            ["",          "",             "",               "",                "",              "",          "",         ""], # FN
            ["",          "6 ^\nF7",      "7 &\nF8",        "8 *\nF9",         "9 (\nF10",      "0 )\nF11",  "- _\nF12", ""], # A
            ["",          f"Y Н\n{HOME}", f"U Г\n{PGDN}",   f"I Ш\n{PGUP}",    f"O Щ\n{END}",   "P З\nPrSc", "= +",      ""], # B
            ["",          f"H Р\n{LEFT}", f"J О\n{DOWN}",   f"K Л\n{UP}",      f"L Д\n{RIGHT}", "; : Ж",     "\" \' Э",  ""], # C
            [f"{SPADES}", "N Т",          "M Ь",            ", < Б",           ". > Ю",         "/ ? . ,",   "\\ |",     ""], # D
            ["",          "",             "",               "[ { Х",           "] } Ъ",         "",          "",         ""], # E
        ],
        "thumb_left":  ["", f"{ALT}",   f"{LOWER_LAYER}", f"{SPACE}",     ""],
        "thumb_right": ["", f"{ENTER}", f"{RAISE_LAYER}", f"{BACKSPACE}", ""],
    },
    "sm62": {
        "left": [
            ["",       "",                "",        "",        "",        "",        "",        ""], # FN
            ["",       "1 !\nF1",         "2 @\nF2", "3 #\nF3", "4 $\nF4", "5 %\nF5", "6 ^\nF6", ""], # A
            ["Esc",    "` ~ Ё",           "Q Й",     "W Ц",     "E У",     "R К",     "T Е",     ""], # B
            [f"{TAB}", f"{SHIFT} {CAPS}", "A Ф",     "S Ы",     "D В",     "F А",     "G П",     ""], # C
            [f"{CMD}", f"{CTRL}",         "Z Я",     "X Ч",     "C С",     "V М",     "B И",     ""], # D
            ["",       "",                "",        "",        "",        "",        "",        ""], # E
        ],
        "right": [
            ["", "",        "",        "",        "",         "",          "",         ""            ], # FN
            ["", "7 &\nF7", "8 *\nF8", "9 (\nF9", "0 )\nF10", "- _\nF11",  "= +\nF12", ""            ], # A
            ["", "Y Н",     "U Г",     "I Ш",     "O Щ",      "P З\nPrSc", "[ { Х",    "] } Ъ"       ], # B
            ["", "H Р",     "J О",     "K Л",     "L Д",      "; : Ж",     "\" \' Э",  f"{BACKSPACE}"], # C
            ["", "N Т",     "M Ь",     ", < Б",   ". > Ю",    "/ ? . ,",   "\\ |",     f"{ENTER}"    ], # D
            ["", "",        "",        "",        "",         "",          "",         ""            ], # E
        ],
        "thumb_left":  ["",                f"{ALT}",          f"{RAISE_LAYER}", f"{LOWER_LAYER}",  f"{SPACE}"],
        "thumb_right": [f"{LEFT}\n{HOME}", f"{DOWN}\n{PGDN}", f"{UP}\n{PGUP}",  f"{RIGHT}\n{END}", ""        ],
    },
    "experimental": {
        "left": [
            ["", "",                "",        "",        "",        "",        "",        ""], # FN
            ["", "` ~ Ё\nF1",       "1 !\nF2", "2 @\nF3", "3 #\nF4", "4 $\nF5", "5 %\nF6", ""], # A
            ["", "Esc",             "Q Й",     "W Ц",     "E У",     "R К",     "T Е",     ""], # B
            ["", f"{TAB}",          "A Ф",     "S Ы",     "D В",     "F А",     "G П",     ""], # C
            ["", f"{SHIFT} {CAPS}", "Z Я",     "X Ч",     "C С",     "V М",     "B И",     ""], # D
            ["", "",                "",        "",        "",        "",        "",        ""], # E
        ],
        "right": [
            ["", "",             "",               "",                "",              "",          "",         ""], # FN
            ["", "6 ^\nF7",      "7 &\nF8",        "8 *\nF9",         "9 (\nF10",      "0 )\nF11",  "- _\nF12", ""], # A
            ["", f"Y Н\n{HOME}", f"U Г\n{PGDN}",   f"I Ш\n{PGUP}",    f"O Щ\n{END}",   "P З\nPrSc", "= +",      ""], # B
            ["", f"H Р\n{LEFT}", f"J О\n{DOWN}",   f"K Л\n{UP}",      f"L Д\n{RIGHT}", "; : Ж",     "\" \' Э",  ""], # C
            ["", "N Т",          "M Ь",            ", < Б",           ". > Ю",         "/ ? . ,",   "\\ |",     ""], # D
            ["", "",             "",               "",                "",              "",          "",         ""], # E
        ],
        "thumb_left":  [f"{CTRL}",  f"{CMD}",         f"{ALT}",       f"{LOWER_LAYER}", f"{SPACE}"],
        "thumb_right": [f"{ENTER}", f"{RAISE_LAYER}", f"{BACKSPACE}", "[ { Х",          "] } Ъ"   ],
    },
    "print_test": {
        "left": [
            ["", "",    "", "",    "", "",    "",    ""],  # FN
            ["", "LA2", "", "",    "", "",    "",    ""], # A
            ["", "",    "", "",    "", "",    "",    ""], # B
            ["", "",    "", "LC4", "", "LC6", "",    ""], # C
            ["", "",    "", "",    "", "",    "LD7", ""], # D
            ["", "",    "", "",    "", "",    "",    ""], # E
        ],
        "right": [
            ["", "", "", "", "", "", "", ""], # FN
            ["", "", "", "", "", "", "", ""], # A
            ["", "", "", "", "", "", "", ""], # B
            ["", "", "", "", "", "", "", ""], # C
            ["", "", "", "", "", "", "", ""], # D
            ["", "", "", "", "", "", "", ""], # E
        ],
        "thumb_left":  ["", "", "LT3", "", ""],
        "thumb_right": ["", "", "",    "", ""],
    },
}

# Build mode: single / left / right / both.
MODE = "left"

# =============================================================================


def _trace(_name: str):
    def deco(fn):
        return fn
    return deco


@contextmanager
def _trace_block(_name: str):
    yield


def _finalize_runtime_notes() -> None:
    return None


@dataclass(frozen=True)
class KeycapConfig:

    base_width: float = KC_BASE_WIDTH
    face_width: float = KC_FACE_WIDTH
    base_r: float = KC_BASE_RADIUS
    face_r: float = KC_FACE_RADIUS
    cavity: float = KC_CAVITY_SCALE
    support_top_thin: float = KC_SUPPORT_TOP_THIN
    support_angle: float = KC_SUPPORT_ANGLE
    slices: int = KC_SLICES
    dimple_inset: float = KC_DIMPLE_INSET
    dimple_transition_fillet: float = KC_DIMPLE_TRANSITION_FILLET
    top_thickness_min: float = KC_TOP_THICKNESS_MIN


@dataclass(frozen=True)
class StemConfig:

    base_height: float = STEM_BASE_HEIGHT
    base_spacing: float = STEM_BASE_SPACING
    key_width: float = STEM_KEY_WIDTH
    base_lift: float = STEM_BASE_LIFT
    wing_breadth: float = STEM_WING_BREADTH
    wing_thickness: float = STEM_WING_THICKNESS
    outer_diameter: float = STEM_OUTER_DIAMETER


@dataclass(frozen=True)
class LayoutConfig:

    unit: float = LAYOUT_UNIT
    dimple_depth: float = LAYOUT_DIMPLE_DEPTH
    face_tilt: float = DEFAULT_FACE_TILT
    boot_keycap: float = KEYCAP_BOOT_HEIGHT
    boot_stem: float = STEM_BOOT_HEIGHT


    max_height: float = 7.0
    min_height: float = 4.0
    thumb_heights: Tuple[float, ...] = THUMB_HEIGHTS
    symbol_depth: float = SYMBOL_DEPTH
    columns: int = LAYOUT_COLUMNS
    rows: int = LAYOUT_ROWS

    @property
    def thumb_height(self) -> float:
        return self.thumb_heights[0]


LEGEND_BASE_WIDTH = 5.0
LEGEND_DEPTH = 0.5
LEGEND_FIT_WIDTH = 10.0
LEGEND_FONT = "Arial"
LEGEND_CAVITY_SCALE = 0.95


@dataclass(frozen=True)
class LegendConfig:

    base_width: float = LEGEND_BASE_WIDTH
    depth: float = LEGEND_DEPTH
    fit_width: float = LEGEND_FIT_WIDTH
    font: str = LEGEND_FONT
    legend_cavity: float = LEGEND_CAVITY_SCALE


KC = KeycapConfig()
SC = StemConfig()
LC = LayoutConfig()
LG = LegendConfig()


QUALITY = "production"
_QUALITY_PRESETS = {
    "draft":      {"slices": 8},
    "production": {"slices": 30},
}


STEM_BODY_FILLET_RADIUS = 1.0
STEM_JUNCTION_REPORT = {}
SUPPORT_NOTCH_WIDTH = 2.0
SUPPORT_NOTCH_HEIGHT = 2.0
SUPPORT_NOTCH_INNER_MARGIN = 0.5
SUPPORT_TARGET_TILT = 25.0
SUPPORT_ROW_SPREAD_LIMIT = 5.0
SUPPORT_ROW_PRINT_SIGNS: Tuple[int, ...] = (1, 1, 1, 1, -1, -1)  # FN, A, B, C, D, E
SUPPORT_THUMB_PRINT_SIGN = 1
SUPPORT_ANGLE_REPORT = {}


def _support_face_normal(pitch, yaw, face_tilt, roll=0.0):
    values = tuple(float(v) for v in (pitch, yaw, face_tilt, roll))
    if not all(math.isfinite(v) for v in values):
        raise ValueError("Support calculation needs finite face angles")
    p, y, z = map(math.radians, (values[0] + values[2], values[1], values[3]))
    return (math.cos(z)*math.sin(y)*math.cos(p) + math.sin(z)*math.sin(p),
            math.sin(z)*math.sin(y)*math.cos(p) - math.cos(z)*math.sin(p),
            math.cos(y)*math.cos(p))


def _required_support_angle(pitch, yaw, face_tilt, print_sign, roll=0.0):
    if print_sign not in (-1, 1):
        raise ValueError("Support print sign must be +1 or -1")
    target = float(SUPPORT_TARGET_TILT)
    if not math.isfinite(target) or not 0.0 < target < 80.0:
        raise ValueError("Support target tilt must be between 0 and 80 degrees")
    nx, ny, nz = _support_face_normal(pitch, yaw, face_tilt, roll)
    if nz <= 1e-8:
        raise ValueError("Support calculation requires an upward-facing top reference plane")
    radius = math.hypot(ny, nz)
    target_cosine = math.cos(math.radians(target))
    if radius + 1e-12 < target_cosine:
        minimum = math.degrees(math.asin(min(1.0, abs(nx))))
        raise ValueError(f"Cannot reach {target:g} degrees with a longitudinal support: minimum lateral inclination is {minimum:.3f} degrees")
    delta = math.acos(max(-1.0, min(1.0, target_cosine/radius)))
    phase = math.atan2(ny, nz)
    for side in (print_sign, -print_sign):
        signed_angle = math.degrees(phase + side*delta)
        if abs(signed_angle) < 80.0:
            return 0.0 if abs(signed_angle) < 1e-8 else signed_angle
    raise ValueError("Target inclination requires a support angle outside the supported +/-80-degree range")


def _support_group(angles, tilts, active, print_sign):
    if not (len(angles) == len(tilts) == len(active)):
        raise ValueError("Support group angle, tilt and mask counts must match")
    limit = float(SUPPORT_ROW_SPREAD_LIMIT)
    if not math.isfinite(limit) or limit < 0.0:
        raise ValueError("Support row spread limit must be finite and nonnegative")
    required = {}
    for i, (pair, tilt, enabled) in enumerate(zip(angles, tilts, active)):
        if enabled:
            required[i] = _required_support_angle(pair[0], pair[1], tilt, print_sign)
    plans: List[Optional[dict]] = [None]*len(angles)
    if not required:
        return plans
    spread = max(required.values()) - min(required.values())
    use_mean = spread <= limit + 1e-9
    mean = sum(required.values())/len(required)
    for i, requested in required.items():
        chosen = mean if use_mean else requested
        chosen = 0.0 if abs(chosen) < 1e-8 else chosen
        direction = (1 if chosen > 0.0 else -1) if chosen else print_sign
        nx, ny, nz = _support_face_normal(angles[i][0], angles[i][1], tilts[i])
        beta = math.radians(chosen)
        actual = math.degrees(math.acos(max(-1.0, min(1.0, ny*math.sin(beta) + nz*math.cos(beta)))))
        plans[i] = dict(angle=abs(chosen), direction=direction,
                        signed_angle=chosen, required_signed_angle=requested,
                        spread=spread, mode="row_mean" if use_mean else "individual",
                        target_tilt=SUPPORT_TARGET_TILT, final_tilt=actual)
    return plans


def _apply_dimple_to_wire(wire: cq.Wire, dimple_depth: float) -> cq.Wire:


    try:
        adaptor = BRepAdaptor_CompCurve(wire.wrapped)
        n_pts = 64
        discretizer = GCPnts_UniformAbscissa(adaptor, n_pts)
        if not discretizer.IsDone() or discretizer.NbPoints() < 4:
            return wire

        bbox = wire.BoundingBox()
        cx = (bbox.xmin + bbox.xmax) / 2.0
        cy = (bbox.ymin + bbox.ymax) / 2.0
        max_dist = math.sqrt((bbox.xmax - cx) ** 2 + (bbox.ymax - cy) ** 2)
        if max_dist < 0.001:
            return wire

        n = discretizer.NbPoints()
        pts = TColgp_HArray1OfPnt(1, n)
        for i in range(1, n + 1):
            pnt = adaptor.Value(discretizer.Parameter(i))
            x, y, z = pnt.X(), pnt.Y(), pnt.Z()
            dist = math.sqrt((x - cx) ** 2 + (y - cy) ** 2)
            ratio = dist / max_dist
            dz = -dimple_depth * (1.0 - ratio * ratio)
            pts.SetValue(i, gp_Pnt(x, y, z + dz))

        interp = GeomAPI_Interpolate(pts, True, 1e-6)
        interp.Perform()
        if not interp.IsDone():
            return wire

        edge = BRepBuilderAPI_MakeEdge(interp.Curve()).Edge()
        return cq.Wire(BRepBuilderAPI_MakeWire(edge).Wire())
    except Exception:
        return wire


def _sign(x: float) -> float:

    return (1.0 if x > 0 else (-1.0 if x < 0 else 0.0))


def translate_solid(solid: cq.Solid, dx: float, dy: float, dz: float) -> cq.Solid:

    if dx == 0.0 and dy == 0.0 and dz == 0.0:
        return solid
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(dx, dy, dz))
    return cq.Solid(BRepBuilderAPI_Transform(solid.wrapped, t, True).Shape())


def scale_solid(solid: cq.Solid, factor: float) -> cq.Solid:

    t = gp_Trsf()
    t.SetScale(gp_Pnt(0, 0, 0), factor)
    return cq.Solid(BRepBuilderAPI_Transform(solid.wrapped, t, True).Shape())


def scale_solid_about(solid: cq.Solid, factor: float,
                      origin: Tuple[float, float, float]) -> cq.Solid:

    ox, oy, oz = origin
    t = gp_Trsf()
    t.SetScale(gp_Pnt(ox, oy, oz), factor)
    return cq.Solid(BRepBuilderAPI_Transform(solid.wrapped, t, True).Shape())


def rotate_solid(solid: cq.Solid, rx: float, ry: float, rz: float,
                 cx: float = 0.0, cy: float = 0.0, cz: float = 0.0) -> cq.Solid:


    if abs(rx) < 1e-6 and abs(ry) < 1e-6 and abs(rz) < 1e-6:
        return solid

    t_to_origin = gp_Trsf()
    t_to_origin.SetTranslation(gp_Vec(-cx, -cy, -cz))
    t_back = gp_Trsf()
    t_back.SetTranslation(gp_Vec(cx, cy, cz))
    rot = gp_Trsf()
    if abs(rz) > 1e-6:
        rz_t = gp_Trsf()
        rz_t.SetRotation(gp_Ax2(gp_Pnt(), gp_Dir(0, 0, 1)).Axis(), math.radians(rz))
        rot.Multiply(rz_t)
    if abs(ry) > 1e-6:
        ry_t = gp_Trsf()
        ry_t.SetRotation(gp_Ax2(gp_Pnt(), gp_Dir(0, 1, 0)).Axis(), math.radians(ry))
        rot.Multiply(ry_t)
    if abs(rx) > 1e-6:
        rx_t = gp_Trsf()
        rx_t.SetRotation(gp_Ax2(gp_Pnt(), gp_Dir(1, 0, 0)).Axis(), math.radians(rx))
        rot.Multiply(rx_t)
    combined = gp_Trsf()
    combined.Multiply(t_back)
    combined.Multiply(rot)
    combined.Multiply(t_to_origin)
    return cq.Solid(BRepBuilderAPI_Transform(solid.wrapped, combined, True).Shape())


def _compose_trsf(rx: float, ry: float, rz: float,
                  tx: float, ty: float, tz: float) -> gp_Trsf:

    trsf_rx = gp_Trsf()
    trsf_ry = gp_Trsf()
    trsf_rz = gp_Trsf()
    if abs(rx) > 1e-4:
        trsf_rx.SetRotation(gp_Ax2(gp_Pnt(), gp_Dir(1, 0, 0)).Axis(), math.radians(rx))
    if abs(ry) > 1e-4:
        trsf_ry.SetRotation(gp_Ax2(gp_Pnt(), gp_Dir(0, 1, 0)).Axis(), math.radians(ry))
    if abs(rz) > 1e-4:
        trsf_rz.SetRotation(gp_Ax2(gp_Pnt(), gp_Dir(0, 0, 1)).Axis(), math.radians(rz))
    combined = gp_Trsf()
    combined.Multiply(trsf_rz)
    combined.Multiply(trsf_ry)
    combined.Multiply(trsf_rx)
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(tx, ty, tz))
    combined.Multiply(t)
    return combined


def position_wire(wire: cq.Wire,
                  pos: Tuple[float, float, float],
                  rot: Tuple[float, float, float]) -> cq.Wire:

    trsf = _compose_trsf(rot[0], rot[1], rot[2], pos[0], pos[1], pos[2])
    return cq.Wire(BRepBuilderAPI_Transform(wire.wrapped, trsf, True).Shape())


def _transform_solid_with_trsf(solid: cq.Solid, trsf: gp_Trsf) -> cq.Solid:

    return cq.Solid(BRepBuilderAPI_Transform(solid.wrapped, trsf, True).Shape())


def _step(n: int, i: int) -> float:

    half = (n - 1) * 0.5
    return (i - half) / half if half != 0 else 0.0


def _sin_extend(a: float) -> float:

    if abs(a) > 90:
        return round(a / 90.0) + math.sin(math.radians(a % 90))
    return math.sin(math.radians(a))


def _asin_extend(r: float) -> float:

    if abs(r) > 1:
        return 90.0 * round(r) + math.degrees(math.asin(r % 1))
    return math.degrees(math.asin(r))


def _bias_ratio(a: float, s: float) -> float:

    if a == 0 or s == 0:
        return 1.0
    if abs(a) > abs(s):
        return abs(s / a) * _sign(s)
    return abs(a / s) * _sign(s)


def _bias_degrees(r: float, a: float, s: float) -> float:

    mag = abs(s * _bias_ratio(a, s))
    return mag * _sign(r) if abs(r * a) > abs(s) else mag * _sign(s)


def _ratio_range(a: float, s: float) -> float:

    return abs(a) + abs(s)


def _ratio_degrees(r: float, a: float, s: float) -> float:

    return _asin_extend(r) * (_ratio_range(a, s) / 90.0) + _bias_degrees(r, a, s)


def _ratio_sin(r: float, e: float = 1.0, a: float = 0.0, s: float = 0.0) -> float:


    rd = _ratio_degrees(r, a, s)
    se = _sin_extend(rd)
    return abs(se) ** e * _sign(r)


def _step_smooth_2(n: int, i: int) -> Tuple[int, int, int]:

    if i == 0:
        return (0, 0, 0)
    if i == n - 1:
        return (n - 1, n - 1, n - 1)
    return (i - 1, i, i + 1)


def _step_angle(n: int, a: float, s: float, i: int) -> float:

    return -_ratio_sin(_step(n, i), 1.0, a, s)


def _step_height(n: int, a: float, s: float, i: int) -> float:

    return abs(_ratio_sin(_step(n, i), 1.0, a, s))


def _step_angle_smoothed(n: int, a: float, s: float, i: int) -> float:

    p = _step_smooth_2(n, i)
    return (_step_angle(n, a, s, p[0]) * 0.33
            + _step_angle(n, a, s, p[1]) * 0.33
            + _step_angle(n, a, s, p[2]) * 0.33)


def _step_height_smoothed(n: int, a: float, s: float, i: int) -> float:

    p = _step_smooth_2(n, i)
    return (_step_height(n, a, s, p[0]) * 0.25
            + _step_height(n, a, s, p[1]) * 0.5
            + _step_height(n, a, s, p[2]) * 0.25)


def single_axis_sweep(height: Tuple[float, float], sweep_angle: float,
                      sweep_shift: float, slices: int) -> List[Tuple[float, float]]:

    result: List[Tuple[float, float]] = []
    for i in range(slices):
        ang = _step_angle_smoothed(slices, sweep_angle, sweep_shift, i) * sweep_angle
        h = (_step_height_smoothed(slices, sweep_angle, sweep_shift, i)
             * (height[0] - height[1]) + height[1])
        result.append((ang, h))
    return result


def dual_axis_sweep(height: Tuple[float, float],
                    sweep_angle: Tuple[float, float],
                    sweep_shift: Tuple[float, float],
                    slices: Tuple[int, int]) -> list:


    axis_a = single_axis_sweep(height, sweep_angle[0], sweep_shift[0], slices[0])
    axis_b = single_axis_sweep(height, sweep_angle[1], sweep_shift[1], slices[1])
    design = []
    for a_ang, a_h in axis_a:
        col = []
        for b_ang, b_h in axis_b:
            ax = a_ang * 0.9 + abs(b_ang) * 0.1 * _sign(a_ang)
            ay = b_ang * 0.9 + abs(a_ang) * 0.1 * _sign(b_ang)
            ch = height[1] + (a_h + b_h - height[1] * 2)
            col.append(((ax, ay), ch))
        design.append(col)
    return design


def sweep_design(lc: LayoutConfig = LC) -> list:

    return dual_axis_sweep(
        height=(lc.max_height, lc.min_height),
        sweep_angle=(30.0, 30.0),
        sweep_shift=(0.0, -22.5),
        slices=(lc.columns, lc.rows),
    )


def _with_bottom_inset_bevel(bevel_slices: int, rate: float):

    def fn(i: int) -> float:
        if bevel_slices > 0 and i < bevel_slices:
            return 1.0 - (bevel_slices - i) / bevel_slices * rate
        return 1.0
    return fn


def _with_bottom_outset_bevel(bevel_slices: int, rate: float):

    def fn(i: int) -> float:
        if bevel_slices > 0 and i < bevel_slices:
            return 1.0 + (bevel_slices - i) / bevel_slices * rate
        return 1.0
    return fn


def _with_round_off(num_slices: int, angle: float):

    def fn(i: int) -> float:
        denom = max(num_slices - 1, 1)
        c = math.cos(math.radians(i / denom * angle))
        return max((1.0 + c * c) * 0.5, 0.001)
    return fn


def _with_round_off_2nd(num_slices: int, angle: float):

    ro = _with_round_off(num_slices, angle)
    def fn(i: int) -> float:
        inner_angle = angle - angle * ro(i)
        ro2 = _with_round_off(num_slices, inner_angle)
        return max(ro2(i), 0.001)
    return fn


@lru_cache(maxsize=None)
def compute_angle_index(num_slices: int) -> List[Tuple[float, float]]:


    sa = 90.0 / num_slices
    result: List[Tuple[float, float]] = []
    for i in range(num_slices + 1):
        t = i / num_slices if num_slices > 0 else 0.0
        pm = pow(t, 0.0625) if t > 0 else 0.0
        arg = sa * i * pm
        result.append((math.sin(math.radians(arg)), math.cos(math.radians(arg))))
    return result


def adjust_offsets(i: int, offsets: Tuple[float, float, float],
                   ai: List[Tuple[float, float]]) -> Tuple[float, float, float]:

    s, c = ai[i]
    return (offsets[0] - offsets[0] * c,
            offsets[1] - offsets[1] * c,
            offsets[2] * s)


def adjust_angles(i: int, angles: Tuple[float, float, float],
                  ai: List[Tuple[float, float]]) -> Tuple[float, float, float]:

    s, c = ai[i]
    return (angles[0] * s, angles[1] * s, angles[2] - angles[2] * c)


def _face_tilt_blend(i: int, n: int, start_ratio: float = 0.55) -> float:

    if n <= 0:
        return 1.0
    t = i / n
    if t <= start_ratio:
        return 0.0
    u = (t - start_ratio) / (1.0 - start_ratio)
    return u * u * (3.0 - 2.0 * u)


def _point_to_local_frame(point: Tuple[float, float, float],
                          origin: Tuple[float, float, float],
                          rot: Tuple[float, float, float]) -> Tuple[float, float, float]:

    x = point[0] - origin[0]
    y = point[1] - origin[1]
    z = point[2] - origin[2]

    rz = math.radians(-rot[2])
    cz, sz = math.cos(rz), math.sin(rz)
    x, y = x * cz - y * sz, x * sz + y * cz

    ry = math.radians(-rot[1])
    cy, sy = math.cos(ry), math.sin(ry)
    x, z = x * cy + z * sy, -x * sy + z * cy

    rx = math.radians(-rot[0])
    cx, sx = math.cos(rx), math.sin(rx)
    y, z = y * cx - z * sx, y * sx + z * cx

    return x, y, z


def _di_slice(i: int, a: float, b: float, num_slices: int) -> float:

    c = math.cos(math.radians(90.0 / num_slices * i))
    return (b + c * (a - b)) if a > b else (b - c * (b - a))


def r_slice(i: int, r: Tuple[float, float], n: int) -> float:

    return _di_slice(i, r[0], r[1], n)


def w_slice(i: int, w: Tuple[float, float], n: int) -> float:

    return _di_slice(i, w[0], w[1], n)


@lru_cache(maxsize=None)
def surface_scales(n: int) -> List[float]:

    rounding = _with_round_off_2nd(n, 75.0)
    bevel = _with_bottom_inset_bevel(round(n * 0.125), 0.005)
    return [bevel(i) * rounding(i) for i in range(n + 1)]


@lru_cache(maxsize=None)
def cavity_scales(n: int, cavity: float) -> List[float]:

    rounding = _with_round_off_2nd(n, 90.0)
    bev_a = _with_bottom_outset_bevel(round(n * 0.65), 0.005 * cavity)
    bev_b = _with_bottom_inset_bevel(round(n * 0.125), 0.005 * cavity)
    return [bev_a(i) * bev_b(i) * pow(rounding(i), 1.5) for i in range(n + 1)]


def make_rounded_rect_wire(w: float, h: float, r: float) -> cq.Wire:


    tw = w + 2.0 * r
    th = h + 2.0 * r
    cr = min(r, tw / 2.0, th / 2.0)
    if cr < 0.001:
        cr = 0.001
    sketch = cq.Sketch().rect(tw, th).vertices().fillet(cr)
    return sketch._faces.Wires()[0]


def make_profile_wire(i: int, kc: KeycapConfig, n: int,
                      unit: float, sf: float) -> cq.Wire:


    ri = r_slice(i, (kc.base_r, kc.face_r), n) * sf
    wi = w_slice(i, (kc.base_width, kc.face_width), n) * sf
    if ri < 0.001:
        ri = 0.001
    if wi < 0.01:
        wi = 0.01

    if abs(unit - 1.0) < 0.01:
        return make_rounded_rect_wire(wi, wi, ri)


    d1 = kc.base_width + kc.base_r * 2.0
    x_off = d1 * (unit - 1.0) / 2.0 * sf
    tw = wi + 2.0 * ri + 2.0 * x_off
    th = wi + 2.0 * ri
    cr = min(ri, tw / 2.0 - 0.001, th / 2.0 - 0.001)
    if cr < 0.001:
        cr = 0.001
    sketch = cq.Sketch().rect(tw, th).vertices().fillet(cr)
    return sketch._faces.Wires()[0]


@_trace("build_loft")
def build_loft(kc: KeycapConfig, n: int,
               face_offset: Tuple[float, float, float],
               face_angle: Tuple[float, float, float],
               unit: float, scales: List[float],
               z_base: float = 0.0,
               dimple_depth: float = 0.0,
               face_tilt: float = 0.0) -> cq.Solid:


    ai = compute_angle_index(n)
    wires: List[cq.Wire] = []
    for i in range(n + 1):
        sf = max(scales[i], 0.001)
        wire = make_profile_wire(i, kc, n, unit, sf)

        if i == n and dimple_depth > 0:
            wire = _apply_dimple_to_wire(wire, dimple_depth)
        off = adjust_offsets(i, face_offset, ai)
        ang = adjust_angles(i, face_angle, ai)
        if abs(face_tilt) > 1e-6:
            ang = (ang[0] + face_tilt * _face_tilt_blend(i, n), ang[1], ang[2])
        pos = (off[0], off[1], off[2] + z_base)
        wires.append(position_wire(wire, pos, ang))

    try:
        return cq.Solid.makeLoft(wires, ruled=False)
    except Exception:
        return cq.Solid.makeLoft(wires, ruled=True)


@_trace("keycap_body")
def keycap_body(kc: KeycapConfig, n: int,
                face_offset: Tuple[float, float, float],
                face_angle: Tuple[float, float, float],
                unit: float = 1.0,
                z_base: float = 0.0,
                dimple_depth: float = 0.0,
                face_tilt: float = 0.0,
                cavity_solid: Optional[cq.Solid] = None,
                inner_label_solids: Optional[List[cq.Solid]] = None) -> cq.Solid:


    with _trace_block("keycap_body.surface_loft"):
        surf = build_loft(kc, n, face_offset, face_angle, unit,
                          surface_scales(n), z_base, face_tilt=face_tilt)
    if dimple_depth > 0:
        try:
            with _trace_block("keycap_body.dimple_build"):
                dimple = make_dimple(kc, n, face_offset, face_angle,
                                     dimple_depth, unit, z_base, face_tilt=face_tilt)
            if dimple is not None:
                with _trace_block("keycap_body.dimple_cut"):
                    surf_cut = (cq.Workplane("XY").add(surf)
                                .cut(cq.Workplane("XY").add(dimple))
                                .solids().vals())
                if surf_cut:
                    with _trace_block("keycap_body.dimple_soften"):
                        surf = _soften_dimple_transition(
                            surf_cut[0], kc.dimple_transition_fillet,
                            kc, n, face_offset, face_angle, unit, z_base,
                            face_tilt=face_tilt, footprint_scale=1.0)
        except Exception:
            pass

    cav_scaled = cavity_solid
    if cav_scaled is None:
        with _trace_block("keycap_body.cavity_build_on_demand"):
            cav_scaled = build_cavity_solid(kc, n, face_offset, face_angle,
                                            unit, z_base, dimple_depth=dimple_depth,
                                            face_tilt=face_tilt)
    if cav_scaled is None:
        with _trace_block("keycap_body.cavity_fallback_loft"):
            cav = build_loft(kc, n, face_offset, face_angle, unit,
                             cavity_scales(n, kc.cavity), z_base,
                             face_tilt=face_tilt)
            cav_scaled = scale_solid_about(cav, kc.cavity, (0.0, 0.0, z_base))

    if inner_label_solids:
        with _trace_block("keycap_body.label_trim"):
            try:
                with _trace_block("keycap_body.label_compound"):
                    if len(inner_label_solids) == 1:
                        label_tool = inner_label_solids[0]
                    else:
                        label_tool = cq.Compound.makeCompound(inner_label_solids)

                with _trace_block("keycap_body.label_intersect_batch"):
                    text_in_cav = (cq.Workplane("XY").add(cav_scaled)
                                   .intersect(cq.Workplane("XY").add(label_tool))
                                   .solids().vals())

                if text_in_cav:
                    with _trace_block("keycap_body.label_cut_batch"):
                        if len(text_in_cav) == 1:
                            cut_tool = text_in_cav[0]
                        else:
                            cut_tool = cq.Compound.makeCompound(text_in_cav)

                        cav_trimmed = (cq.Workplane("XY").add(cav_scaled)
                                       .cut(cq.Workplane("XY").add(cut_tool))
                                       .solids().vals())
                        if cav_trimmed:
                            cav_scaled = cav_trimmed[0]
            except Exception as _e:
                print(f"[keycap_body] emboss solid failed: {_e}")

    try:
        with _trace_block("keycap_body.final_cut"):
            wp = cq.Workplane("XY").add(surf).cut(cq.Workplane("XY").add(cav_scaled))
            solids = wp.solids().vals()
            return solids[0] if solids else surf
    except Exception:
        return surf


@_trace("build_cavity_solid")
def build_cavity_solid(kc: KeycapConfig, n: int,
                       face_offset: Tuple[float, float, float],
                       face_angle: Tuple[float, float, float],
                       unit: float, z_base: float,
                       dimple_depth: float = 0.0,
                       face_tilt: float = 0.0) -> Optional[cq.Solid]:

    try:
        with _trace_block("build_cavity_solid.loft"):
            cav = build_loft(kc, n, face_offset, face_angle, unit,
                             cavity_scales(n, kc.cavity), z_base,
                             face_tilt=face_tilt)
            cav_scaled = scale_solid_about(cav, kc.cavity, (0.0, 0.0, z_base))
        if dimple_depth > 0:
            with _trace_block("build_cavity_solid.dimple_build"):
                dimple = make_dimple(kc, n, face_offset, face_angle,
                                     dimple_depth, unit, z_base, face_tilt=face_tilt)
            if dimple is not None:
                with _trace_block("build_cavity_solid.dimple_cut"):
                    dimple_scaled = scale_solid_about(dimple, kc.cavity, (0.0, 0.0, z_base))
                    cav_cut = (cq.Workplane("XY").add(cav_scaled)
                               .cut(cq.Workplane("XY").add(dimple_scaled))
                               .solids().vals())
                if cav_cut:
                    with _trace_block("build_cavity_solid.dimple_soften"):
                        cav_scaled = _soften_dimple_transition(
                            cav_cut[0], kc.dimple_transition_fillet * kc.cavity,
                            kc, n, face_offset, face_angle, unit, z_base,
                            face_tilt=face_tilt, footprint_scale=kc.cavity)
        with _trace_block("build_cavity_solid.min_top_thickness"):
            cav_scaled = _apply_min_top_thickness(cav_scaled, kc, n, face_offset)
        return cav_scaled
    except Exception:
        return None


@_trace("make_dimple")
def make_dimple(kc: KeycapConfig, n: int,
                face_offset: Tuple[float, float, float],
                face_angle: Tuple[float, float, float],
                dimple_depth: float,
                unit: float = 1.0,
                z_base: float = 0.0,
                face_tilt: float = 0.0) -> Optional[cq.Solid]:


    dimple_size = (kc.face_width + kc.face_r * 2.0) * 1.125
    sphere_d = dimple_size - kc.dimple_inset * 2.0
    sphere_r = sphere_d / 2.0
    if sphere_r < 0.1 or dimple_size < 0.01:
        return None

    z_sc = dimple_depth / (dimple_size * 0.5)
    z_tr = dimple_size * 0.5 * (dimple_depth / dimple_size)
    semi_c = sphere_r * abs(z_sc)

    n_lat = 48
    eps = 0.012
    wires: List[cq.Wire] = []
    for i in range(n_lat + 1):
        t = i / n_lat
        theta = (-math.pi / 2 + eps) + (math.pi - 2 * eps) * t
        r = sphere_r * math.cos(theta)
        z = semi_c * math.sin(theta) + z_tr
        wires.append(cq.Wire.makeCircle(r, cq.Vector(0, 0, z), cq.Vector(0, 0, 1)))

    try:
        ellipsoid = cq.Solid.makeLoft(wires, ruled=False)
    except Exception:
        try:
            ellipsoid = cq.Solid.makeLoft(wires, ruled=True)
        except Exception:
            return None

    ai = compute_angle_index(n)
    off = adjust_offsets(n, face_offset, ai)
    ang = adjust_angles(n, face_angle, ai)
    if abs(face_tilt) > 1e-6:
        ang = (ang[0] + face_tilt, ang[1], ang[2])
    pos = (off[0], off[1], off[2] + z_base)
    trsf = _compose_trsf(ang[0], ang[1], ang[2], pos[0], pos[1], pos[2])
    return cq.Solid(BRepBuilderAPI_Transform(ellipsoid.wrapped, trsf, True).Shape())


@_trace("_soften_dimple_transition")
def _soften_dimple_transition(solid: cq.Solid, radius: float,
                              kc: KeycapConfig,
                              n: int,
                              face_offset: Tuple[float, float, float],
                              face_angle: Tuple[float, float, float],
                              unit: float,
                              z_base: float,
                              face_tilt: float = 0.0,
                              footprint_scale: float = 1.0) -> cq.Solid:

    if radius <= 0:
        return solid
    try:
        ai = compute_angle_index(n)
        off = adjust_offsets(n, face_offset, ai)
        ang = adjust_angles(n, face_angle, ai)
        if abs(face_tilt) > 1e-6:
            ang = (ang[0] + face_tilt, ang[1], ang[2])

        top_origin = (off[0], off[1], off[2] + z_base)
        face_trsf = _compose_trsf(ang[0], ang[1], ang[2], top_origin[0], top_origin[1], top_origin[2])
        local_solid = _transform_solid_with_trsf(solid, face_trsf.Inverted())

        bb = local_solid.BoundingBox()
        top_band = max(radius * 4.0, 0.8)
        margin = max(radius * 1.5, 0.35)
        max_full_x = (bb.xmax - bb.xmin) - margin
        max_full_y = (bb.ymax - bb.ymin) - margin
        if max_full_x <= 0.1 or max_full_y <= 0.1:
            return solid

        mk = BRepFilletAPI_MakeFillet(local_solid.wrapped)
        added = 0
        for e in local_solid.Edges():
            ebb = e.BoundingBox()
            ex = ebb.xmax - ebb.xmin
            ey = ebb.ymax - ebb.ymin
            if ebb.zmax < bb.zmax - top_band:
                continue
            if ex < 0.8 and ey < 0.8:
                continue
            if ex >= max_full_x or ey >= max_full_y:
                continue
            try:
                mk.Add(radius, e.wrapped)
                added += 1
            except Exception:
                pass

        if added > 0:
            mk.Build()
            if mk.IsDone():
                return _transform_solid_with_trsf(cq.Solid(mk.Shape()), face_trsf)
    except Exception:
        pass
    return solid


def _apply_min_top_thickness(cav_scaled: cq.Solid,
                             kc: KeycapConfig,
                             n: int,
                             face_offset: Tuple[float, float, float]) -> cq.Solid:


    try:
        ai = compute_angle_index(n)
        top_z_rel = max(0.0, adjust_offsets(n, face_offset, ai)[2])
        nominal_top_thickness = top_z_rel * (1.0 - kc.cavity)
        extra_drop = max(0.0, kc.top_thickness_min - nominal_top_thickness)
        if extra_drop > 1e-6:
            return translate_solid(cav_scaled, 0.0, 0.0, -extra_drop)
    except Exception:
        pass
    return cav_scaled


def _stem_post_single(sc: StemConfig, height: float,
                      lift: float, x_off: float = 0.0) -> cq.Workplane:


    d = sc.outer_diameter
    r = d / 2.0

    post = (cq.Workplane("XY")
            .transformed(offset=(x_off, 0, lift))
            .circle(r).extrude(height))

    cross_h = (cq.Workplane("XY")
               .transformed(offset=(x_off, 0, lift))
               .rect(sc.wing_breadth, sc.wing_thickness).extrude(height))
    cross_v = (cq.Workplane("XY")
               .transformed(offset=(x_off, 0, lift))
               .rect(sc.wing_thickness, sc.wing_breadth).extrude(height))

    cone = (cq.Workplane("XY")
            .transformed(offset=(x_off, 0, lift))
            .circle(sc.wing_breadth / 2.0)
            .workplane(offset=0.5)
            .circle(sc.wing_thickness / 2.0)
            .loft())
    return post.cut(cross_h).cut(cross_v).cut(cone)


def make_stem_post(sc: StemConfig, height: float,
                   spacing: float = 0.0, lift: float = 0.0) -> cq.Workplane:

    if spacing == 0:
        return _stem_post_single(sc, height, lift)
    result = cq.Workplane("XY")
    for i in (-1, 0, 1):
        result = result.union(_stem_post_single(sc, height, lift, i * spacing))
    return result


def _root_base_geometry(sc: StemConfig, height: float, x_off: float = 0.0) -> cq.Workplane:

    scale_factor = 3 + height / sc.outer_diameter
    r_off = sc.wing_thickness * 2.0
    delta = -sc.wing_thickness
    eff = sc.wing_breadth + 2.0 * (r_off + delta)
    if eff < 0.5:
        eff = 0.5
    return (cq.Workplane("XY")
            .transformed(offset=(x_off, 0, 0))
            .rect(eff, eff)
            .workplane(offset=height)
            .rect(eff * scale_factor, eff * scale_factor)
            .loft())


def _root_transition(sc: StemConfig, x_off: float = 0.0) -> cq.Workplane:

    d = sc.outer_diameter
    return (cq.Workplane("XY")
            .transformed(offset=(x_off, 0, -sc.wing_thickness))
            .circle(d / 2.0)
            .workplane(offset=sc.wing_thickness * 2)
            .circle(d / 2.0 * 1.325)
            .loft())


def _vent_slot(sc: StemConfig, x_off: float, y_off: float,
               height: float) -> cq.Workplane:

    return (cq.Workplane("XY")
            .transformed(offset=(x_off, y_off, 0))
            .slot2D(sc.wing_thickness * 4, sc.wing_thickness * 2, 0)
            .extrude(height))


def make_root_geometry(sc: StemConfig, height: float,
                       spacing: float = 0.0) -> cq.Workplane:

    if height < 0.1:
        return cq.Workplane("XY")

    d = sc.outer_diameter
    t = sc.wing_thickness
    vent_y = sc.outer_diameter

    if spacing == 0:
        well = _root_base_geometry(sc, height)
        well_shift = _root_base_geometry(sc, height).translate((0, 0, t))
        cyl = cq.Workplane("XY").circle(d / 2.0).extrude(t)
        result = well.cut(well_shift).cut(cyl)
        try:
            result = result.union(_root_transition(sc))
        except Exception:
            pass

        for j in (-1, 1):
            try:
                result = result.cut(_vent_slot(sc, 0, vent_y * j, height))
            except Exception:
                pass
        return result
    else:

        wells = cq.Workplane("XY")
        for i in (-1, 1):
            wells = wells.union(_root_base_geometry(sc, height, spacing * i))
        wells_shift = cq.Workplane("XY")
        for i in (-1, 1):
            bg = _root_base_geometry(sc, height, spacing * i).translate((0, 0, t))
            wells_shift = wells_shift.union(bg)
        cyls = cq.Workplane("XY")
        for i in (-1, 0, 1):
            c = (cq.Workplane("XY")
                 .transformed(offset=(spacing * i, 0, 0))
                 .circle(d / 2.0).extrude(t))
            cyls = cyls.union(c)
        result = wells.cut(wells_shift).cut(cyls)
        for i in (-1, 0, 1):
            try:
                result = result.union(_root_transition(sc, spacing * i))
            except Exception:
                pass

        for i in (-1, 0, 1):
            for j in (-1, 1):
                try:
                    result = result.cut(_vent_slot(sc, spacing * i, vent_y * j, height))
                except Exception:
                    pass
        return result


def make_root_geometry_solid(sc: StemConfig, height: float,
                             spacing: float = 0.0) -> cq.Workplane:


    if height < 0.1:
        return cq.Workplane("XY")

    if spacing == 0:
        result = _root_base_geometry(sc, height)
        try:
            result = result.union(_root_transition(sc))
        except Exception:
            pass
        return result
    else:
        result = cq.Workplane("XY")
        for i in (-1, 1):
            result = result.union(_root_base_geometry(sc, height, spacing * i))
        for i in (-1, 0, 1):
            try:
                result = result.union(_root_transition(sc, spacing * i))
            except Exception:
                pass
        return result


@_trace("make_stem")
def make_stem(sc: StemConfig, height: float,
              spacing: float = 0.0, lift: float = 0.0) -> cq.Workplane:


    stem_h = min(height - lift, 4.0)
    if stem_h < 0.1:
        return cq.Workplane("XY")
    post = make_stem_post(sc, stem_h, spacing, lift)
    result = post

    ext_h = height - lift - stem_h
    if ext_h > 0.1:
        d = sc.outer_diameter
        r = d / 2.0
        if spacing == 0:
            ext = (cq.Workplane("XY")
                   .transformed(offset=(0, 0, lift + stem_h))
                   .circle(r).extrude(ext_h))
        else:
            ext = cq.Workplane("XY")
            for i in (-1, 0, 1):
                cyl = (cq.Workplane("XY")
                       .transformed(offset=(i * spacing, 0, lift + stem_h))
                       .circle(r).extrude(ext_h))
                ext = ext.union(cyl)
        try:
            result = result.union(ext)
        except Exception:
            pass
    return result


@_trace("make_stem_boot")
def make_stem_boot(sc: StemConfig, lift: float,
                   support_top_thin: float = 0.8,
                   extra_depth: float = 0.0) -> Optional[cq.Workplane]:


    if lift <= 0:
        return None
    t = sc.wing_thickness
    stem_d = sc.outer_diameter
    stem_r = stem_d / 2.0
    foot_r = stem_r + t
    foot_h = min(t, lift * 0.1)


    foot = (cq.Workplane("XY")
            .circle(foot_r).circle(max(foot_r - t, 0.5))
            .extrude(foot_h))


    n_seg = 4
    tine_h = lift * 0.9
    bar_t = max(t * 0.4, 0.3)
    slot_t = math.pi * stem_r / n_seg
    inner_r = max(stem_r - bar_t, sc.wing_breadth / 2.0)

    tines = (cq.Workplane("XY")
             .circle(stem_r).circle(inner_r)
             .extrude(tine_h))

    for i in range(n_seg):
        a = i * 360.0 / n_seg + 360.0 / (n_seg * 2)
        slot = (cq.Workplane("XY")
                .box(slot_t, stem_d * 2, tine_h, centered=(True, True, False)))
        slot = slot.rotate((0, 0, 0), (0, 0, 1), a)
        tines = tines.cut(slot)


    ubt = bar_t * support_top_thin
    uth = lift * 0.1
    inner_r_u = max(stem_r - ubt, sc.wing_breadth / 2.0)
    upper_tines = (cq.Workplane("XY")
                   .transformed(offset=(0, 0, tine_h))
                   .circle(stem_r).circle(inner_r_u)
                   .extrude(uth))
    for i in range(n_seg):
        a = i * 360.0 / n_seg + 360.0 / (n_seg * 2)
        slot = (cq.Workplane("XY")
                .transformed(offset=(0, 0, tine_h))
                .box(slot_t, stem_d * 2, uth, centered=(True, True, False)))
        slot = slot.rotate((0, 0, 0), (0, 0, 1), a)
        upper_tines = upper_tines.cut(slot)

    try:
        result = foot.union(tines).union(upper_tines)
    except Exception:
        result = foot


    if extra_depth > 0.1:
        try:
            tines_ext = (cq.Workplane("XY")
                         .transformed(offset=(0, 0, -extra_depth))
                         .circle(stem_r).circle(inner_r)
                         .extrude(extra_depth))
            for i in range(n_seg):
                a = i * 360.0 / n_seg + 360.0 / (n_seg * 2)
                slot_e = (cq.Workplane("XY")
                          .transformed(offset=(0, 0, -extra_depth))
                          .box(slot_t, stem_d * 2, extra_depth,
                               centered=(True, True, False)))
                slot_e = slot_e.rotate((0, 0, 0), (0, 0, 1), a)
                tines_ext = tines_ext.cut(slot_e)
            result = result.union(tines_ext)
        except Exception:
            pass

    return result


@_trace("make_keycap_boot")
def make_keycap_boot(kc: KeycapConfig, unit: float = 1.0,
                     lift: float = 2.0, support_top_thin: float = 0.8,
                     top_extension: float = 0.0) -> Optional[cq.Solid]:


    if lift <= 0:
        return None

    w = kc.base_width
    r = kc.base_r
    cav = kc.cavity
    foot_h = lift * 0.125
    tine_size = w * 0.1
    sx, sy = w * unit, w
    tw, th = sx + 2.0 * r, sy + 2.0 * r
    cr = min(r, tw / 2.0 - 0.01, th / 2.0 - 0.01)
    if cr < 0.001:
        cr = 0.001


    with _trace_block("make_keycap_boot.foot_outer"):
        outer = (cq.Workplane("XY").sketch()
                 .rect(tw, th).vertices().fillet(cr)
                 .finalize().extrude(foot_h))
    inset = r * 4.0
    iw, ih = tw - 2.0 * inset, th - 2.0 * inset
    if iw > 0.1 and ih > 0.1:
        icr = min(cr, iw / 2.0 - 0.01, ih / 2.0 - 0.01)
        if icr < 0.001:
            icr = 0.001
        with _trace_block("make_keycap_boot.foot_inner"):
            inner = (cq.Workplane("XY").sketch()
                     .rect(iw, ih).vertices().fillet(icr)
                     .finalize().extrude(foot_h))
        try:
            with _trace_block("make_keycap_boot.foot_cut"):
                foot = outer.cut(inner)
        except Exception:
            foot = outer
    else:
        foot = outer


    gap    = 0.075
    uth    = (lift - lift * 0.88) * 2.0
    tine_h = lift - uth
    upper_h = uth + max(0.0, top_extension)
    clip_h = lift + max(0.0, top_extension)

    fin_w   = max(w * 0.038, 0.22)
    u_fin_w = max(fin_w * 0.5, 0.12)
    n_fins  = 5

    hx = tw / 2.0
    hy = th / 2.0


    clip_ow  = tw - 2.0 * gap
    clip_oh  = th - 2.0 * gap
    clip_ocr = min(cr, clip_ow / 2.0 - 0.001, clip_oh / 2.0 - 0.001)
    if clip_ocr < 0.001:
        clip_ocr = 0.001


    inner_w  = sx * cav + 2.0 * r * cav + 2.0 * gap
    inner_h  = sy * cav + 2.0 * r * cav + 2.0 * gap
    icr      = min(cr * cav, inner_w / 2.0 - 0.001, inner_h / 2.0 - 0.001)
    if icr < 0.001:
        icr = 0.001

    with _trace_block("make_keycap_boot.clip_prep"):
        clip_outer_h = (cq.Workplane("XY").sketch()
                        .rect(clip_ow, clip_oh).vertices().fillet(clip_ocr)
                        .finalize().extrude(tine_h))
        clip_inner_h = (cq.Workplane("XY").sketch()
                        .rect(inner_w, inner_h).vertices().fillet(icr)
                        .finalize().extrude(tine_h))
        clip_outer_u = (cq.Workplane("XY").sketch()
                        .rect(clip_ow, clip_oh).vertices().fillet(clip_ocr)
                        .finalize().extrude(clip_h))
        clip_inner_u = (cq.Workplane("XY").sketch()
                        .rect(inner_w, inner_h).vertices().fillet(icr)
                        .finalize().extrude(clip_h))

    def _clip_group(blk, is_upper=False):
        co = clip_outer_u if is_upper else clip_outer_h
        ci = clip_inner_u if is_upper else clip_inner_h
        try:
            blk = blk.intersect(co)
        except Exception:
            pass
        try:
            blk = blk.cut(ci)
        except Exception:
            pass
        return blk

    lower_side_fins = cq.Workplane("XY")
    lower_corner_fins = cq.Workplane("XY")
    upper_side_fins = cq.Workplane("XY")
    upper_corner_fins = cq.Workplane("XY")

    corner_diag = max(w * 0.07, 0.50)
    avail_x = clip_ow - 2.0 * corner_diag
    avail_y = clip_oh - 2.0 * corner_diag
    step_x  = avail_x / (n_fins + 1)
    step_y  = avail_y / (n_fins + 1)

    fin_depth_y = clip_oh * 0.20
    fin_depth_x = clip_ow * 0.20


    with _trace_block("make_keycap_boot.lower_side_fins"):
        for side in ('+Y', '-Y', '+X', '-X'):
            for i in range(n_fins):
                if side in ('+Y', '-Y'):
                    xpos   = -avail_x / 2.0 + step_x * (i + 1)
                    yedge  = (hy - gap) if side == '+Y' else -(hy - gap)
                    fy_ctr = yedge - (fin_depth_y / 2.0) * (1.0 if yedge > 0 else -1.0)
                    blk = (cq.Workplane("XY")
                           .box(fin_w, fin_depth_y, tine_h, centered=(True, True, False))
                           .translate((xpos, fy_ctr, 0)))
                else:
                    ypos   = -avail_y / 2.0 + step_y * (i + 1)
                    xedge  = (hx - gap) if side == '+X' else -(hx - gap)
                    fx_ctr = xedge - (fin_depth_x / 2.0) * (1.0 if xedge > 0 else -1.0)
                    blk = (cq.Workplane("XY")
                           .box(fin_depth_x, fin_w, tine_h, centered=(True, True, False))
                           .translate((fx_ctr, ypos, 0)))
                lower_side_fins = lower_side_fins.union(blk)
        lower_side_fins = _clip_group(lower_side_fins)


    corner_fin_len = corner_diag * 1.35
    with _trace_block("make_keycap_boot.lower_corner_fins"):
        for sx_s in (-1.0, 1.0):
            for sy_s in (-1.0, 1.0):
                cx  = sx_s * (clip_ow / 2.0 - corner_diag * 0.5)
                cy  = sy_s * (clip_oh / 2.0 - corner_diag * 0.5)

                ang = 45.0 if sx_s * sy_s > 0 else -45.0
                blk = (cq.Workplane("XY")
                       .box(corner_fin_len, fin_w, tine_h, centered=(True, True, False))
                       .translate((cx, cy, 0))
                       .rotate((cx, cy, 0), (cx, cy, 1), ang))
                lower_corner_fins = lower_corner_fins.union(blk)
        lower_corner_fins = _clip_group(lower_corner_fins)


    with _trace_block("make_keycap_boot.upper_side_fins"):
        for side in ('+Y', '-Y', '+X', '-X'):
            for i in range(n_fins):
                if side in ('+Y', '-Y'):
                    xpos   = -avail_x / 2.0 + step_x * (i + 1)
                    yedge  = (hy - gap) if side == '+Y' else -(hy - gap)
                    fy_ctr = yedge - (fin_depth_y * 0.85 / 2.0) * (1.0 if yedge > 0 else -1.0)
                    ublk = (cq.Workplane("XY")
                            .box(u_fin_w, fin_depth_y * 0.85, upper_h,
                                 centered=(True, True, False))
                            .translate((xpos, fy_ctr, tine_h)))
                else:
                    ypos   = -avail_y / 2.0 + step_y * (i + 1)
                    xedge  = (hx - gap) if side == '+X' else -(hx - gap)
                    fx_ctr = xedge - (fin_depth_x * 0.85 / 2.0) * (1.0 if xedge > 0 else -1.0)
                    ublk = (cq.Workplane("XY")
                            .box(fin_depth_x * 0.85, u_fin_w, upper_h,
                                 centered=(True, True, False))
                            .translate((fx_ctr, ypos, tine_h)))
                upper_side_fins = upper_side_fins.union(ublk)
        upper_side_fins = _clip_group(upper_side_fins, is_upper=True)


    with _trace_block("make_keycap_boot.upper_corner_fins"):
        for sx_s in (-1.0, 1.0):
            for sy_s in (-1.0, 1.0):
                cx  = sx_s * (clip_ow / 2.0 - corner_diag * 0.5)
                cy  = sy_s * (clip_oh / 2.0 - corner_diag * 0.5)
                ang = 45.0 if sx_s * sy_s > 0 else -45.0
                ublk = (cq.Workplane("XY")
                        .box(corner_fin_len * 0.85, u_fin_w, upper_h,
                             centered=(True, True, False))
                        .translate((cx, cy, tine_h))
                        .rotate((cx, cy, tine_h), (cx, cy, tine_h + 1), ang))
                upper_corner_fins = upper_corner_fins.union(ublk)
        upper_corner_fins = _clip_group(upper_corner_fins, is_upper=True)

    try:
        with _trace_block("make_keycap_boot.foot_tines_union"):
            tines = cq.Workplane("XY")
            tines = tines.union(lower_side_fins)
            tines = tines.union(lower_corner_fins)
            tines = tines.union(upper_side_fins)
            tines = tines.union(upper_corner_fins)
            result = foot.union(tines)
    except Exception:
        result = foot


    _w_offset = 1.5
    _t_offset = 3.5
    _net = _w_offset - _t_offset
    boot_cut_w = tw + 2.0 * _net
    boot_cut_h = th + 2.0 * _net
    if boot_cut_w > 1.0 and boot_cut_h > 1.0:
        _bcr = min(cr, boot_cut_w / 2.0 - 0.01, boot_cut_h / 2.0 - 0.01)
        if _bcr < 0.001:
            _bcr = 0.001
        with _trace_block("make_keycap_boot.boot_cut_shape"):
            boot_cut = (cq.Workplane("XY").sketch()
                        .rect(boot_cut_w, boot_cut_h).vertices().fillet(_bcr)
                        .finalize().extrude(clip_h))
        try:
            with _trace_block("make_keycap_boot.boot_cut_apply"):
                result = result.cut(boot_cut)
        except Exception:
            pass

    solids = result.solids().vals()
    return solids[0] if solids else None


def make_legend(symbol: str, lg: LegendConfig = LG) -> Optional[cq.Workplane]:


    if not symbol or lg.depth == 0:
        return None
    actual = len(symbol) * lg.base_width
    eff = min(lg.fit_width, actual)
    sr = eff / lg.depth if lg.depth != 0 else 1.0
    sf = lg.fit_width / actual if actual > lg.fit_width else 1.0
    try:
        txt = cq.Workplane("XY").text(
            symbol, lg.base_width * sf, -abs(lg.depth),
            halign="center", valign="center", font=lg.font)
        limiter = cq.Workplane("XY").sphere(abs(lg.depth) * sr)
        try:
            return txt.intersect(limiter)
        except Exception:
            return txt
    except Exception:
        return None


def _make_inner_label_solid(symbol: str, kb_h: float,
                            cav_scaled: Optional[cq.Solid] = None,
                            kc: 'KeycapConfig' = None,
                            n: int = 30,
                            face_offset: Tuple[float,float,float] = (0,0,7),
                            face_angle: Tuple[float,float,float] = (0,0,0)) -> List[cq.Solid]:


    try:
        font_size   = 3.0
        relief_mm   = 0.8
        extrude_h   = 3.0
        bold_symbol_fonts = {
            "\\": ("DejaVu Sans:style=Bold", 1.00),
            ":": ("DejaVu Sans:style=Bold", 1.00),
            '"': ("DejaVu Sans:style=Bold", 1.00),
            "[": ("DejaVu Sans:style=Bold", 1.03),
            "]": ("DejaVu Sans:style=Bold", 1.03),
        }


        if cav_scaled is not None:
            cav_bb   = cav_scaled.BoundingBox()
            cav_zmin = cav_bb.zmin
            cav_zmax = cav_bb.zmax
        else:
            cav_zmin = kb_h
            cav_zmax = kb_h + face_offset[2]

        cav_h = max(cav_zmax - cav_zmin, 0.5)


        fixed_offset = 3.0
        z_label = cav_zmin + min(fixed_offset, cav_h * 0.45)
        margin  = max(0.4, cav_h * 0.08)
        z_label = max(cav_zmin + margin, min(cav_zmax - margin, z_label))


        cav_ymax = None
        if cav_scaled is not None:
            z_c = max(cav_zmin + 0.2, min(cav_zmax - 0.2, z_label))
            try:
                slab = (cq.Workplane("XY")
                        .box(20, 100, 2.0, centered=(True, True, False))
                        .translate((0, 0, z_c - 1.0)))
                ci = (cq.Workplane("XY").add(cav_scaled)
                      .intersect(slab).solids().vals())
                if ci:
                    cav_ymax = ci[0].BoundingBox().ymax
            except Exception:
                pass
        if cav_ymax is None:
            if cav_scaled is not None:
                cav_ymax = cav_scaled.BoundingBox().ymax
            else:
                cav_ymax = 7.0


        pitch_angle = abs(face_angle[0])
        if kc is not None:
            base_y = (kc.base_width / 2.0 + kc.base_r) * kc.cavity
            face_y = (kc.face_width / 2.0 + kc.face_r) * kc.cavity
            slope  = (face_y - base_y) / cav_h
            wall_angle = max(3.0, min(abs(math.degrees(math.atan(slope))) + pitch_angle * 0.6, 65.0))
        else:
            wall_angle = 10.0


        symbol_font, font_scale = bold_symbol_fonts.get(symbol, ("Arial", 1.0))
        eff_font = max(min(font_size, cav_h * 0.55), 1.2) * font_scale

        try:
            txt = (cq.Workplane("XZ")
                   .text(symbol, eff_font, extrude_h,
                         halign="center", valign="center",
                         font=symbol_font))
        except Exception:
            txt = (cq.Workplane("XZ")
                   .text(symbol, eff_font, extrude_h,
                         halign="center", valign="center",
                         font="Arial"))


        # Fit longer coordinate IDs to the available inner wall width.
        bb = txt.val().BoundingBox() if len(txt.solids().vals()) == 1 else cq.Compound.makeCompound(txt.solids().vals()).BoundingBox()
        if bb.xlen > LEGEND_FIT_WIDTH:
            eff_font *= LEGEND_FIT_WIDTH / bb.xlen
            txt = cq.Workplane("XZ").text(symbol, eff_font, extrude_h,
                                          halign="center", valign="center", font=symbol_font)
        t_mirror = gp_GTrsf()
        t_mirror.SetVectorialPart(gp_Mat(1, 0, 0, 0, -1, 0, 0, 0, 1))
        mirrored: List[cq.Solid] = []
        for s in txt.solids().vals():
            mirrored.append(
                cq.Solid(BRepBuilderAPI_GTransform(s.wrapped, t_mirror, True).Shape()))
        if not mirrored:
            return []


        target_ymin = cav_ymax - relief_mm

        placed = []
        for s in mirrored:
            s_rot    = rotate_solid(s, wall_angle, 0.0, 0.0)
            s_placed = translate_solid(s_rot, 0.0, 0.0, z_label)
            placed.append(s_placed)


        common_ymin = min(s.BoundingBox().ymin for s in placed) if placed else target_ymin
        dy     = target_ymin - common_ymin
        result = [translate_solid(s, 0.0, dy, 0.0) for s in placed]
        return result

    except Exception:
        return []


def _make_homing_bump(kc: KeycapConfig, n: int,
                      face_offset: Tuple[float, float, float],
                      face_angle: Tuple[float, float, float],
                      z_base: float,
                      bump_w: float = 3.0,
                      bump_h: float = 0.5,
                      bump_depth: float = 0.16,
                      bump_y_offset: float = -2.0,
                      bump_fillet: float = 0.15,
                      dimple_depth: float = 0.0,
                      bump_embed: float = 0.05,
                      face_tilt: float = 0.0) -> Optional[cq.Solid]:


    try:

        ai = compute_angle_index(n)
        off = adjust_offsets(n, face_offset, ai)
        ang = adjust_angles(n, face_angle, ai)
        if abs(face_tilt) > 1e-6:
            ang = (ang[0] + face_tilt, ang[1], ang[2])
        top_z = off[2] + z_base
        top_x = off[0]
        top_y = off[1]


        local_drop = 0.0
        if dimple_depth > 0:
            dimple_size = (kc.face_width + kc.face_r * 2.0) * 1.125
            sphere_d = dimple_size - kc.dimple_inset * 2.0
            sphere_r = sphere_d / 2.0
            if sphere_r > 0.1 and dimple_size > 0.01:
                z_sc = dimple_depth / (dimple_size * 0.5)
                z_tr = dimple_size * 0.5 * (dimple_depth / dimple_size)
                semi_c = sphere_r * abs(z_sc)
                rr = bump_y_offset * bump_y_offset
                if semi_c > 1e-6 and rr < sphere_r * sphere_r:
                    z_lower = z_tr - semi_c * math.sqrt(max(0.0, 1.0 - rr / (sphere_r * sphere_r)))
                    local_drop = max(0.0, -z_lower)


        r = min(bump_fillet, bump_w / 2.0 - 0.01, bump_h / 2.0 - 0.01)
        if r < 0.01:
            r = 0.01
        bump = (cq.Workplane("XY")
                .sketch().rect(bump_w, bump_h).vertices().fillet(r)
                .finalize().extrude(bump_depth))

        bump_solid = bump.val()
        bump_solid = translate_solid(
            bump_solid,
            0.0,
            bump_y_offset,
            -(local_drop + bump_embed if dimple_depth > 0 else bump_embed)
        )


        trsf = _compose_trsf(ang[0], ang[1], ang[2], top_x, top_y, top_z)
        return cq.Solid(BRepBuilderAPI_Transform(bump_solid.wrapped, trsf, True).Shape())
    except Exception:
        return None


def _cut_wide_support_notches(wedge: cq.Workplane,
                              inner_width: float, inner_depth: float,
                              half_depth: float, support_height: float,
                              side: float) -> cq.Workplane:
    width = SUPPORT_NOTCH_WIDTH
    height = SUPPORT_NOTCH_HEIGHT
    margin = SUPPORT_NOTCH_INNER_MARGIN
    if width <= 0.0 or height <= 0.0:
        raise ValueError("Support notch dimensions must be positive")
    center_x = inner_width * 0.5 - width * 0.5 - margin
    # Shallow wedges (e.g. high-pitch Fn keys) cannot fit full-height notches.
    # Preserve the existing dimensions wherever possible; omit only when
    # there is insufficient material for a safe pair of cuts.
    if center_x <= width * 0.5 or support_height <= height:
        _runtime_note("[support] Bottom notches omitted: insufficient wedge dimensions")
        return wedge

    depth = 2.0 * (half_depth - inner_depth * 0.5 + 0.1)
    if depth <= 0.0:
        raise ValueError("Invalid wide-support wall thickness")

    angle = -side * math.degrees(math.atan2(support_height, 2.0 * half_depth))
    depth = depth / math.cos(math.radians(angle)) + 2.0 * height
    epsilon = 0.001
    for sign in (-1.0, 1.0):
        tool = (cq.Workplane("XY")
                .box(width, depth, height + epsilon,
                     centered=(True, True, False))
                .translate((0, 0, -epsilon))
                .rotate((0, 0, 0), (1, 0, 0), angle)
                .translate((sign * center_x, side * half_depth,
                            -support_height)))
        wedge = wedge.cut(tool)
    return wedge


def _standard_stem_seat(body, stems, cavity, sc, lift, radius=1., label=''):
    if cavity is None:
        raise ValueError("Original cavity required to protect the outer shell")
    if len(stems)!=1:
        raise ValueError('Standard junction currently requires a single stem')
    r=sc.outer_diameter/2
    ray=BRepIntCurveSurface_Inter()
    def floor(x,y):

        ray.Init(body.wrapped, gp_Lin(gp_Pnt(x,y,-100),gp_Dir(0,0,1)), 1e-7)
        zs=[]
        while ray.More():
            z=ray.Pnt().Z()
            if z>lift+.01:
                zs.append(z)
            ray.Next()
        if not zs:raise ValueError('Missing inner roof above stem junction')
        return min(zs)
    a=b=0.

    for iteration in range(3):
        slope=math.hypot(a,b)
        rp=r+radius*(math.sqrt(1+slope*slope)+slope)+.04
        points=[]
        for fraction in (0., .3333333333, .6666666667, 1.):
            rr=r+(rp-r)*fraction
            for i in range(48):
                t=2*math.pi*i/48;x=rr*math.cos(t);y=rr*math.sin(t)
                points.append((x,y,floor(x,y)))
        a=sum(x*z for x,y,z in points)/sum(x*x for x,y,z in points)
        b=sum(y*z for x,y,z in points)/sum(y*y for x,y,z in points)

    delta=.1
    for iteration in range(6):
        candidates=[(a+ix*delta,b+iy*delta) for ix in range(-2,3) for iy in range(-2,3)]
        a,b=max(candidates,key=lambda ab:min(z-ab[0]*x-ab[1]*y for x,y,z in points))
        delta/=3.
    slope=math.hypot(a,b)
    rp=r+radius*(math.sqrt(1+slope*slope)+slope)+.04
    samples=[]
    for fraction in (0.,.25,.5,.75,1.):
        rr=r+(rp-r)*fraction
        for i in range(64):
            t=2*math.pi*i/64;x=rr*math.cos(t);y=rr*math.sin(t)
            samples.append(floor(x,y)-a*x-b*y)
    h=min(samples)-.005

    normal=cq.Vector(-a,-b,1).normalized()
    plane=cq.Plane(origin=(0,0,h),xDir=(1,0,a),normal=normal)
    above=cq.Workplane(plane).rect(40,40).extrude(40).val()
    low=lift-2.0
    if h-r*slope-radius*(math.sqrt(1+slope*slope)+slope) <= lift+.6:
        raise ValueError('Not enough stem height for standard R1 junction')
    blank=cq.Workplane('XY').circle(rp).extrude(40).translate((0,0,low)).val().intersect(above)
    post=cq.Workplane('XY').circle(r).extrude(40).translate((0,0,low)).val()
    mock=blank.fuse(post).clean()
    edges=[e for e in mock.Edges() if e.geomType()!='LINE' and e.BoundingBox().zmin>low+.01 and e.BoundingBox().zmax<low+39 and all(abs(math.hypot(p.x,p.y)-r)<1e-5 for p in [e.positionAt(t) for t in (0,.2,.4,.6,.8,1)])]
    if not edges:raise ValueError('No standard planar junction edge')
    rounded=mock.fillet(radius,edges)

    core=cq.Workplane('XY').circle(r).extrude(80).translate((0,0,low-1)).val()


    guard=cq.Workplane('XY').circle(r-1e-5).extrude(80).translate((0,0,low-1)).val()
    errors=[]
    for seam_angle in (90.0, 37.0, 173.0):
        try:
            tool=core.rotate((0,0,0),(0,0,1),seam_angle)
            collar=rounded.cut(tool).intersect(cavity)
            if not collar.isValid() or not collar.Solids():
                raise ValueError('Invalid external stem collar')
            intrusion=collar.intersect(guard)
            if not intrusion.isValid() or intrusion.Volume()>1e-7:
                raise ValueError('External collar intrudes into protected stem core')
            joined=body.fuse(*stems,collar).clean()
            if not joined.isValid() or len(joined.Solids())!=1:
                raise ValueError('Invalid standard junction')
            break
        except Exception as exc:
            errors.append(str(exc))
    else:
        raise ValueError('Cannot construct a core-safe stem collar: '+ '; '.join(errors))
    return joined.Solids()[0],dict(radius=radius,pad_radius=rp,plane_height=h,plane_slope=(a,b),max_sample_pad_depth=max(samples)-h,added_volume=collar.Volume(),core_clearance_verified=True,core_cut_seam_deg=seam_angle)


def _join_stem_to_body(body, stems, sc, spacing, lift, label="", cavity=None):
    joined = body.fuse(*stems).clean()
    if not joined.isValid() or len(joined.Solids()) != 1:
        raise ValueError("Stem and cap must fuse into one valid solid")
    radius = STEM_BODY_FILLET_RADIUS
    if not math.isfinite(radius) or radius < 0:
        raise ValueError("STEM_BODY_FILLET_RADIUS must be finite and nonnegative")
    if radius == 0:
        return joined.Solids()[0]
    centers = [0.0] if spacing == 0 else [-spacing, 0.0, spacing]
    outer_radius = sc.outer_diameter * 0.5
    edges = []
    for edge in joined.Edges():
        if edge.geomType() == "LINE" or edge.BoundingBox().zmin <= lift + 1e-4:
            continue
        samples = [edge.positionAt(t) for t in (0., .2, .4, .6, .8, 1.)]
        if any(all(abs(math.hypot(p.x - x, p.y) - outer_radius) < 1e-4
                   for p in samples) for x in centers):
            edges.append(edge)
    if not edges:
        raise ValueError("No outer stem-to-cap junction edges found for fillet")
    try:
        rounded = joined.fillet(radius, edges)
        if not rounded.isValid() or len(rounded.Solids()) != 1:
            raise ValueError("Invalid fillet solid")
        if rounded.Volume() <= joined.Volume():
            raise ValueError("Expected additive concave stem blend")
        STEM_JUNCTION_REPORT[label] = {"mode": "direct", "radius": radius}
        return rounded.Solids()[0]
    except Exception:

        rounded, info = _standard_stem_seat(body, stems, cavity, sc, lift, radius, label)
        info["mode"] = "local_seat"
        STEM_JUNCTION_REPORT[label] = info
        print(f"[stem junction] {label or 'key'}: standard local seat, R{radius:g} mm")
        return rounded


def _normalize_top_legend(text: str) -> str:
    """Accept UTF-16 surrogate pairs as well as native Unicode code points."""
    try:
        return text.encode("utf-16-le", errors="surrogatepass").decode("utf-16-le")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Invalid Unicode surrogate in top legend: {text!r}") from exc


@lru_cache(maxsize=32)
def _resolve_top_legend_font(family, kind, explicit_path):
    from pathlib import Path
    import subprocess
    if explicit_path:
        path = Path(explicit_path).expanduser()
        if not path.is_absolute():
            path = Path(globals().get("__file__", ".")).resolve().parent / path
    else:
        style = {"regular": "Regular", "bold": "Bold", "italic": "Italic"}.get(kind.lower(), kind)
        try:
            result = subprocess.run(
                ["fc-match", "-f", "%{family}\\n%{style}\\n%{file}\\n", f"{family}:style={style}"],
                capture_output=True, text=True, check=True, timeout=10)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("Cannot resolve font via fc-match; set TOP_LEGEND_FONT_PATH") from exc
        fields = result.stdout.splitlines()
        if len(fields) != 3:
            raise ValueError(f"Unexpected fc-match output for {family!r}")
        families, styles, filename = fields
        if family.casefold() not in {v.strip().casefold() for v in families.split(",")} or style.casefold() not in {v.strip().casefold() for v in styles.split(",")}:
            raise ValueError(f"Requested font {family!r} ({style}) not found; fc-match returned {families} ({styles}). Set TOP_LEGEND_FONT_PATH.")
        path = Path(filename)
    if not path.is_file():
        raise FileNotFoundError(path)
    print(f"[top legend] font: {path}")
    return path


@_trace("build_keycap")
def _engrave_top(body, cavity, legend, kc, n, face_offset, face_angle,
                 z_base, dimple_depth, face_tilt, homing_bump=False):
    """Cut glyph prisms limited by a translated copy of the dimple tool.
    Depth is measured along local face Z, not along the surface normal.
    """
    if not TOP_LEGEND_ENABLED or not legend.strip():
        return body
    legend = _normalize_top_legend(legend)
    lines = legend.split("\n")
    if len(lines) > 2:
        raise ValueError(f"Top legend supports at most two lines: {legend!r}")
    if TOP_LEGEND_DEPTH <= 0 or TOP_LEGEND_SIZE <= 0 or TOP_LEGEND_LINE_GAP < 0:
        raise ValueError("Invalid top legend dimensions")
    kwargs = dict(font=TOP_LEGEND_FONT, kind=TOP_LEGEND_FONT_KIND,
                  halign="center", valign="center", combine=False, clean=True)
    path = _resolve_top_legend_font(TOP_LEGEND_FONT, TOP_LEGEND_FONT_KIND, TOP_LEGEND_FONT_PATH)
    kwargs["fontPath"] = str(path)
    # Optional cmap validation, especially useful for Nerd Font PUA glyphs.
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        TTFont = None
    if TTFont:
        with TTFont(str(path)) as font:
            cmap = font.getBestCmap() or {}
            missing = [c for c in legend if not c.isspace() and ord(c) not in cmap]
            if missing:
                raise ValueError(f"Missing glyphs in {path.name}: {missing!r}")
    rows = []
    for line in lines:
        if not line.strip():
            rows.append(([], 0., TOP_LEGEND_SIZE * .75))
            continue
        solids = cq.Workplane("XY").text(line, TOP_LEGEND_SIZE, 1., **kwargs).solids().vals()
        if not solids:
            raise ValueError(f"No glyph geometry for {line!r}")
        bb = cq.Compound.makeCompound(solids).BoundingBox()
        centered = [translate_solid(g, -(bb.xmin+bb.xmax)/2, -(bb.ymin+bb.ymax)/2, -bb.zmin) for g in solids]
        rows.append((centered, bb.xlen, bb.ylen))
    gap = TOP_LEGEND_LINE_GAP * (len(rows)-1)
    max_h = min(TOP_LEGEND_MAX_HEIGHT, 5.0) if homing_bump else TOP_LEGEND_MAX_HEIGHT
    scale = min(1., TOP_LEGEND_MAX_WIDTH/max(r[1] for r in rows), (max_h-gap)/sum(r[2] for r in rows))
    if scale <= 0:
        raise ValueError("Top legend does not fit")
    total = sum(r[2]*scale for r in rows)+gap
    y = total/2 + TOP_LEGEND_OFFSET_Y + (2.0 if homing_bump else 0.)
    ai = compute_angle_index(n)
    off = adjust_offsets(n, face_offset, ai)
    ang = adjust_angles(n, face_angle, ai)
    trsf = _compose_trsf(ang[0]+face_tilt, ang[1], ang[2], off[0], off[1], off[2]+z_base)
    local = _transform_solid_with_trsf(body, trsf.Inverted())
    # Glyph prisms span the complete upper surface; the dimple limits their depth.
    prisms = []
    for glyphs, _, h in rows:
        cy = y-h*scale/2
        for glyph in glyphs:
            g = scale_solid(glyph, scale)
            gt = gp_GTrsf()
            gt.SetVectorialPart(gp_Mat(1,0,0, 0,1,0, 0,0,40/scale))
            g = cq.Solid(BRepBuilderAPI_GTransform(g.wrapped, gt, True).Shape())
            prisms.append(translate_solid(g, TOP_LEGEND_OFFSET_X, cy, -20.))
        y -= h*scale + TOP_LEGEND_LINE_GAP
    text = cq.Compound.makeCompound(prisms)
    if dimple_depth > 0:
        dimple = make_dimple(kc, n, face_offset, face_angle, dimple_depth, 1., z_base, face_tilt)
        if dimple is None:
            raise RuntimeError("Cannot construct top engraving dimple")
        dimple = _transform_solid_with_trsf(dimple, trsf.Inverted())
        def limit(depth):
            return text.intersect(translate_solid(dimple, 0, 0, -depth))
    else:
        def limit(depth):
            slab = cq.Workplane("XY").box(100,100,20,centered=(True,True,False)).translate((0,0,-depth)).val()
            return text.intersect(slab)
    cutter = limit(TOP_LEGEND_DEPTH)
    if cavity is None:
        raise RuntimeError("Cannot verify engraving clearance without cavity")
    local_cavity = _transform_solid_with_trsf(cavity, trsf.Inverted())
    if limit(TOP_LEGEND_DEPTH + TOP_LEGEND_MIN_REMAINING).intersect(local_cavity).Volume() > 1e-6:
        raise ValueError(f"Insufficient wall clearance for top legend {legend!r}")
    result = local.cut(cutter)
    solids = result.Solids()
    if len(solids) != 1 or not solids[0].isValid() or local.Volume()-result.Volume() < 1e-6:
        raise RuntimeError(f"Invalid or empty engraving: {legend!r}")
    return _transform_solid_with_trsf(solids[0], trsf)


def build_keycap(
    kc: KeycapConfig = KC,
    sc: StemConfig = SC,
    face_offset: Tuple[float, float, float] = (0, 0, 5),
    face_angle: Tuple[float, float, float] = (0, 0, 0),
    dimple_depth: float = 1.2,
    n: int = 30,
    unit: float = 1.0,
    boot: Tuple[float, float] = (2.0, 3.2),
    face_tilt: float = 0.0,
    inner_label: str = "",
    homing_bump: bool = False,
    support_angle: Optional[float] = None,
    support_direction: Optional[int] = None,
    top_legend: str = "",
) -> List[cq.Solid]:


    kb_h, sb_h = boot
    skirt_lift = max(0.0, min(KEYCAP_SKIRT_BOTTOM_LIFT, max(face_offset[2] - 0.1, 0.0)))
    skirt_z_base = kb_h + skirt_lift
    skirt_face_offset = (face_offset[0], face_offset[1], face_offset[2] - skirt_lift)
    parts: List[cq.Solid] = []


    with _trace_block("build_keycap.stem_boot_build"):
        sb = make_stem_boot(sc, lift=sb_h, support_top_thin=kc.support_top_thin)
    _sb_solids_below = []
    if sb is not None:
        with _trace_block("build_keycap.stem_boot_unpack"):
            for s in sb.solids().vals():
                parts.append(s)


    with _trace_block("build_keycap.keycap_boot_build"):
        kb = make_keycap_boot(kc, unit, kb_h, kc.support_top_thin,
                              top_extension=skirt_lift)
    if kb is not None:
        parts.append(kb)


    with _trace_block("build_keycap.cavity_build_once"):
        cav_sol = build_cavity_solid(kc, n, skirt_face_offset, face_angle, unit, skirt_z_base,
                                     dimple_depth=dimple_depth, face_tilt=face_tilt)
        stem_contact_delta = (
            skirt_lift * (1.0 - kc.cavity) + STEM_BODY_CONTACT_OVERLAP
        ) / max(kc.cavity, 0.001)
        stem_clip_face_offset = (
            face_offset[0],
            face_offset[1],
            face_offset[2] + stem_contact_delta,
        )
        stem_clip_sol = build_cavity_solid(kc, n, stem_clip_face_offset, face_angle, unit, kb_h,
                                           dimple_depth=dimple_depth, face_tilt=face_tilt)


    if inner_label:
        with _trace_block("build_keycap.inner_label_build"):
            lbl_solid = _make_inner_label_solid(inner_label, skirt_z_base, cav_scaled=cav_sol,
                                                 kc=kc, n=n, face_offset=skirt_face_offset,
                                                 face_angle=face_angle)
    else:
        lbl_solid = []
    with _trace_block("build_keycap.body_build"):
        body = keycap_body(kc, n, skirt_face_offset, face_angle, unit, skirt_z_base, dimple_depth,
                           face_tilt=face_tilt,
                           cavity_solid=cav_sol,
                           inner_label_solids=lbl_solid)


    body = _engrave_top(body, cav_sol, top_legend, kc, n, skirt_face_offset,
                        face_angle, skirt_z_base, dimple_depth, face_tilt, homing_bump)

    if homing_bump:
        with _trace_block("build_keycap.homing_bump_build"):
            hb = _make_homing_bump(kc, n, skirt_face_offset, face_angle, skirt_z_base,
                                   dimple_depth=dimple_depth, face_tilt=face_tilt)
        if hb is not None:
            try:
                with _trace_block("build_keycap.homing_bump_union"):
                    body_wp = cq.Workplane("XY").add(body).union(cq.Workplane("XY").add(hb))
                    body_solids = body_wp.solids().vals()
                    if body_solids:
                        body = body_solids[0]
            except Exception:

                parts.append(hb)

    body_index = len(parts)
    parts.append(body)


    spacing = sc.base_spacing if unit >= 2.0 else 0.0
    stem_extra_h = face_offset[2] + kc.base_width
    with _trace_block("build_keycap.stem_build"):
        stem_wp = make_stem(sc, height=stem_extra_h, spacing=spacing, lift=sb_h)
    if stem_clip_sol is not None:
        try:
            with _trace_block("build_keycap.stem_clip"):
                stem_clipped = (cq.Workplane("XY").add(stem_wp)
                                .intersect(cq.Workplane("XY").add(stem_clip_sol)))
                for s in stem_clipped.solids().vals():
                    parts.append(s)
        except Exception:
            for s in stem_wp.solids().vals():
                parts.append(s)
    else:
        for s in stem_wp.solids().vals():
            parts.append(s)


    with _trace_block("build_keycap.stem_body_fillet"):
        functional_body = _join_stem_to_body(
            body, parts[body_index + 1:], sc, spacing, sb_h, inner_label, cav_sol)
        parts[body_index:] = [functional_body]

    th_w = kc.base_width + kc.base_r * 2.0
    tw_w = th_w * max(unit, 1.0)
    hx_w = tw_w / 2.0
    hy_w = th_w / 2.0

    pitch = face_angle[0]
    yaw   = face_angle[1]


    if support_angle is None:
        print_sign = -1 if pitch < -5.0 else 1
        signed_angle = _required_support_angle(pitch, yaw, face_tilt, print_sign, face_angle[2])
        a_p = abs(signed_angle)
        sp = (1 if signed_angle > 0.0 else -1) if signed_angle else print_sign
    else:
        a_p = float(support_angle)
        sp = -1 if pitch < -5.0 else 1
    if support_direction is not None:
        if support_direction not in (-1, 1):
            raise ValueError("support_direction must be +1 or -1")
        sp = float(support_direction)
    if not math.isfinite(a_p) or not 0.0 <= a_p < 80.0:
        raise ValueError("support_angle must be finite, nonnegative and below 80 degrees")
    if a_p < 1e-8:
        return parts
    h_p = th_w * math.tan(math.radians(a_p))


    with _trace_block("build_keycap.wedge_core"):
        if sp > 0:
            wedge = (cq.Workplane("YZ")
                     .moveTo(hy_w, -h_p)
                     .lineTo(-hy_w, 0.0)
                     .lineTo(hy_w, 0.0)
                     .close()
                     .extrude(hx_w, both=True))
        else:
            wedge = (cq.Workplane("YZ")
                     .moveTo(-hy_w, -h_p)
                     .lineTo(hy_w, 0.0)
                     .lineTo(-hy_w, 0.0)
                     .close()
                     .extrude(hx_w, both=True))


    wedge_offset = 1.5
    _wcr = min(kc.base_r, tw_w / 2.0 - 0.01, th_w / 2.0 - 0.01)
    if _wcr < 0.001:
        _wcr = 0.001
    _wmh = max(tw_w, th_w)
    _tw_exp = tw_w + 2.0 * wedge_offset
    _th_exp = th_w + 2.0 * wedge_offset
    _wcr_exp = min(_wcr + wedge_offset * 0.5, _tw_exp / 2.0 - 0.01, _th_exp / 2.0 - 0.01)
    if _wcr_exp < 0.001:
        _wcr_exp = 0.001
    with _trace_block("build_keycap.wedge_clip_shape"):
        wedge_clip = (cq.Workplane("XY")
                      .transformed(offset=(0, 0, -_wmh))
                      .sketch().rect(_tw_exp, _th_exp).vertices().fillet(_wcr_exp)
                      .finalize().extrude(_wmh))


    wedge_unclipped = wedge
    with _trace_block("build_keycap.wedge_clip_apply"):
        try:
            wedge_for_stem = wedge_unclipped.intersect(wedge_clip)
        except Exception:
            wedge_for_stem = wedge_unclipped

        try:
            wedge = wedge.intersect(wedge_clip)
        except Exception:
            pass


    thin_offset = 3.5
    cut_w = _tw_exp - 2.0 * thin_offset
    cut_h = _th_exp - 2.0 * thin_offset
    _cut_cr = min(_wcr_exp, cut_w / 2.0 - 0.01, cut_h / 2.0 - 0.01)
    if _cut_cr < 0.001:
        _cut_cr = 0.001
    if cut_w > 1.0 and cut_h > 1.0:
        stem_cut = (cq.Workplane("XY")
                    .transformed(offset=(0, 0, -_wmh))
                    .sketch().rect(cut_w, cut_h).vertices().fillet(_cut_cr)
                    .finalize().extrude(_wmh * 2))
        try:
            with _trace_block("build_keycap.wedge_stem_cut"):
                wedge = wedge.cut(stem_cut)
        except Exception:
            pass

    if cut_w > 1.0 and cut_h > 1.0:
        with _trace_block("build_keycap.wide_support_notches"):
            wedge = _cut_wide_support_notches(
                wedge, cut_w, cut_h, hy_w, h_p, sp)

    with _trace_block("build_keycap.wedge_unpack"):
        for s in wedge.solids().vals():
            parts.append(s)


    t_sb = sc.wing_thickness
    stem_d_sb = sc.outer_diameter
    stem_r_sb = stem_d_sb / 2.0
    bar_t_sb = max(t_sb * 0.4, 0.3)
    inner_r_ext = max(stem_r_sb - bar_t_sb, sc.wing_breadth / 2.0)

    ext_bottom = -(h_p + 0.5)
    ext_h = abs(ext_bottom)

    n_seg_ext = 4
    slot_t_ext = math.pi * stem_r_sb / n_seg_ext


    overlap = 0.5
    ext_h_full = ext_h + overlap

    def _build_one_tines_ext(ox: float) -> Optional[cq.Workplane]:
        te = (cq.Workplane("XY")
              .transformed(offset=(ox, 0, ext_bottom))
              .circle(stem_r_sb).circle(inner_r_ext)
              .extrude(ext_h_full))
        for i in range(n_seg_ext):
            a = i * 360.0 / n_seg_ext + 360.0 / (n_seg_ext * 2)
            slot = (cq.Workplane("XY")
                    .transformed(offset=(ox, 0, ext_bottom))
                    .box(slot_t_ext, stem_d_sb * 2, ext_h_full,
                         centered=(True, True, False)))
            slot = slot.rotate((ox, 0, ext_bottom), (ox, 0, ext_bottom + 1), a)
            try:
                te = te.cut(slot)
            except Exception:
                pass
        return te

    if ext_h > 0.1:
        with _trace_block("build_keycap.tines_extension"):
            xs = [0.0] if spacing == 0 else [-spacing, 0.0, spacing]
            for ox in xs:
                te = _build_one_tines_ext(ox)
                if te is None:
                    continue


                try:
                    clip_neg = (cq.Workplane("XY")
                                .transformed(offset=(ox, 0, -200))
                                .box(60, 60, 200, centered=(True, True, False)))
                    clip_pos = (cq.Workplane("XY")
                                .transformed(offset=(ox, 0, 0))
                                .box(60, 60, overlap + 0.01, centered=(True, True, False)))
                    te_lower = te.intersect(clip_neg).intersect(wedge_for_stem)
                    te_upper = te.intersect(clip_pos)
                    for wp in (te_lower, te_upper):
                        for s in wp.solids().vals():
                            parts.append(s)
                except Exception:
                    for s in te.solids().vals():
                        parts.append(s)


    foot_r_sb_fe = stem_r_sb + t_sb
    foot_inner_r_fe = max(foot_r_sb_fe - t_sb, 0.5)
    foot_ext_h = abs(ext_bottom)

    if foot_ext_h > 0.1:
        with _trace_block("build_keycap.foot_extension"):
            if spacing == 0:
                foot_ext = (cq.Workplane("XY")
                            .transformed(offset=(0, 0, ext_bottom))
                            .circle(foot_r_sb_fe).circle(foot_inner_r_fe)
                            .extrude(foot_ext_h))
            else:
                foot_ext = cq.Workplane("XY")
                for xi in (-1, 0, 1):
                    _f = (cq.Workplane("XY")
                          .transformed(offset=(xi * spacing, 0, ext_bottom))
                          .circle(foot_r_sb_fe).circle(foot_inner_r_fe)
                          .extrude(foot_ext_h))
                    foot_ext = foot_ext.union(_f)
            try:
                foot_ext_clipped = foot_ext.intersect(wedge_for_stem)
                for s in foot_ext_clipped.solids().vals():
                    parts.append(s)
            except Exception:
                pass

    return parts


def build_keycap_compound(
    kc: KeycapConfig = KC, sc: StemConfig = SC,
    face_offset: Tuple[float, float, float] = (0, 0, 5),
    face_angle: Tuple[float, float, float] = (0, 0, 0),
    dimple_depth: float = 1.2, n: int = 30,
    unit: float = 1.0, boot: Tuple[float, float] = (2.0, 3.2),
    face_tilt: float = 0.0,
) -> cq.Compound:

    solids = build_keycap(kc, sc, face_offset, face_angle, dimple_depth,
                          n, unit, boot, face_tilt=face_tilt)
    return cq.Compound.makeCompound(solids)


def _validate_k4_matrix(matrix, lc, name):
    if len(matrix) != lc.rows or any(len(row) != lc.columns for row in matrix):
        raise ValueError(f"{name} must be a {lc.rows} x {lc.columns} template")


def key_id(is_right, row, col):
    return f"{'R' if is_right else 'L'}{row}{col + 1}"


def _validate_mask(mask, length, name):
    if len(mask) != length or any(type(v) is not int or v not in (0, 1) for v in mask):
        raise ValueError(f"{name} must contain {length} binary integers")


def _validate_legend_vector(values, length, name):
    if not isinstance(values, (list, tuple)) or len(values) != length or any(not isinstance(v, str) for v in values):
        raise ValueError(f"{name}: expected {length} legend strings")


def _validate_profiles():
    fields = {"left", "right", "thumb_left", "thumb_right"}
    missing = set(LAYOUT_PROFILES) - set(LEGEND_PROFILES)
    if missing:
        raise ValueError(f"Missing default legend profiles: {sorted(missing)}")
    for name, legends in LEGEND_PROFILES.items():
        if not isinstance(legends, dict) or set(legends) - {"parent_profile"} != fields:
            raise ValueError(f"Invalid legend profile fields: {name}")
        parent = legends.get("parent_profile", name)
        if not isinstance(parent, str) or parent not in LAYOUT_PROFILES:
            raise ValueError(f"Legend profile {name!r}: unknown parent_profile {parent!r}")
        if name in LAYOUT_PROFILES and parent != name:
            raise ValueError(f"Default legend profile {name!r} must belong to layout {name!r}")
        for side in ("left", "right"):
            rows = legends[side]
            if not isinstance(rows, (list, tuple)) or len(rows) != LAYOUT_ROWS:
                raise ValueError(f"{name}/{side}: expected {LAYOUT_ROWS} legend rows")
            for row_name, row in zip(ROW_NAMES, rows):
                _validate_legend_vector(row, LAYOUT_COLUMNS, f"{name}/{side}/{row_name}")
            key = "thumb_" + side
            _validate_legend_vector(legends[key], 5, f"{name}/{key}")
    for name, profile in LAYOUT_PROFILES.items():
        if set(profile) != fields:
            raise ValueError(f"Invalid profile fields: {name}")
        for side in ("left", "right"):
            if len(profile[side]) != LAYOUT_ROWS:
                raise ValueError(f"{name}/{side}: expected {LAYOUT_ROWS} rows")
            for row_name, row in zip(ROW_NAMES, profile[side]):
                _validate_mask(row, LAYOUT_COLUMNS, f"{name}/{side}/{row_name}")
            key = "thumb_" + side
            _validate_mask(profile[key], 5, f"{name}/{key}")
    ids = {key_id(right, row, i) for right in (False, True)
           for row in (*ROW_NAMES, "T")
           for i in range(5 if row == "T" else LAYOUT_COLUMNS)}
    if not HOMING_KEYS <= ids:
        raise ValueError(f"Unknown homing IDs: {HOMING_KEYS - ids}")


def _resolve_legend_profile(layout_name, legend_name=None):
    """Resolve the selected legend name; reject unknown or incompatible profiles."""
    if layout_name not in LAYOUT_PROFILES:
        raise ValueError(f"Unknown layout profile: {layout_name!r}")
    if legend_name is None:
        legend_name = LEGEND_PROFILE
    if legend_name is None:
        legend_name = layout_name
    if legend_name not in LEGEND_PROFILES:
        raise ValueError(f"Unknown legend profile: {legend_name!r}")
    parent = LEGEND_PROFILES[legend_name].get("parent_profile", legend_name)
    if parent != layout_name:
        raise ValueError(
            f"Legend profile {legend_name!r} is incompatible with layout {layout_name!r}; "
            f"it belongs to {parent!r}"
        )
    return legend_name


def _profile_masks(name):
    _validate_profiles()
    if name not in LAYOUT_PROFILES:
        raise ValueError(f"Unknown layout profile: {name}")
    return dict(LAYOUT_PROFILES[name])


def _profile_count(profile, side):
    return sum(map(sum, profile[side])) + sum(profile["thumb_"+side])


def _list_layouts():
    _validate_profiles()
    print(f"Sculpt v{__version__} - Available layout profiles\n")
    width = max(20, *(len(name) for name in LAYOUT_PROFILES))
    print(f"{'PROFILE':{width}} {'LEFT':>5} {'RIGHT':>5} {'TOTAL':>5}  {'DEFAULT':7}  COMPATIBLE LEGEND PROFILES")
    for name, profile in LAYOUT_PROFILES.items():
        left, right = (_profile_count(profile, side) for side in ("left", "right"))
        compatible = [name] + [
            variant for variant, legends in LEGEND_PROFILES.items()
            if variant != name and legends.get("parent_profile", variant) == name
        ]
        default = "*" if name == LAYOUT_PROFILE else ""
        print(f"{name:{width}} {left:5} {right:5} {left+right:5}  {default:7}  {', '.join(compatible)}")
    print("\n* Default layout profile")
    print("The first legend profile in each row is the automatic selection.")


def _validate_geometry(heights, angles, tilts, n, name):
    if not len(heights) == len(angles) == len(tilts) == n:
        raise ValueError(f"{name}: expected {n} positions")
    for h, a, t in zip(heights, angles, tilts):
        if h is None or not math.isfinite(h) or h <= 0:
            raise ValueError(f"{name}: heights must be finite and positive")
        if len(a) != 2 or not all(math.isfinite(v) for v in (*a, t)):
            raise ValueError(f"{name}: invalid angles")


@_trace("_build_hand_solids")
def _build_hand_solids(lc, kc, sc, is_right, profile, legend_profile, key_angles, key_height,
                       key_face_tilt, thumb_sweep, thumb_face_tilt):
    side = "right" if is_right else "left"
    boot = (lc.boot_keycap, lc.boot_stem)
    all_solids = []

    def physical(values, angular=False):
        if not is_right:
            return list(values)
        return [(p, -y) for p, y in reversed(values)] if angular else list(reversed(values))

    def group(row, heights, angles, tilts, mask, legends, sign, dimple, y, x0=0, clamp=False):
        plans = _support_group(angles, tilts, mask, sign)
        for i, plan in enumerate(plans):
            if plan is None:
                continue
            ident = key_id(is_right, row, i)
            SUPPORT_ANGLE_REPORT[ident] = dict(plan)
            h = max(heights[i], lc.boot_keycap + 2.0) if clamp else heights[i]
            pitch, yaw = angles[i]
            _runtime_note(f"[Ergohaven] Building {ident}: H={h:g}, pitch={pitch:g}, yaw={yaw:g}, face_tilt={tilts[i]:g}")
            parts = build_keycap(kc, sc, (0, 0, h), (pitch, yaw, 0), dimple,
                                 kc.slices, 1.0, boot, face_tilt=tilts[i],
                                 inner_label=ident, homing_bump=ident in HOMING_KEYS,
                                 top_legend=legends[i], support_angle=plan["angle"],
                                 support_direction=plan["direction"])
            all_solids.extend(translate_solid(s, (x0+i)*lc.unit, y, 0) for s in parts)

    legends = legend_profile[side]
    # Keep row A at Y=0, FN one pitch above and all existing rows in place.
    a_index = ROW_NAMES.index("A")
    for j, row in enumerate(ROW_NAMES):
        group(row, physical(key_height[j]), physical(key_angles[j], True),
              physical(key_face_tilt[j]), profile[side][j], legends[j],
              SUPPORT_ROW_PRINT_SIGNS[j], lc.dimple_depth, (a_index-j)*lc.unit, clamp=True)

    # Thumb geometry is inner-to-outer; physical positions are left-to-right.
    th = list(lc.thumb_heights) if is_right else list(reversed(lc.thumb_heights))
    ta = [(p, -y) for p, y in thumb_sweep] if is_right else list(reversed(thumb_sweep))
    tt = list(thumb_face_tilt) if is_right else list(reversed(thumb_face_tilt))
    group("T", th, ta, tt, profile["thumb_"+side],
          legend_profile["thumb_"+side],
          SUPPORT_THUMB_PRINT_SIGN, THUMB_DIMPLE_DEPTH, (a_index-lc.rows)*lc.unit,
          x0=0 if is_right else lc.columns-5)
    return all_solids


@_trace("build_layout")
def build_layout(
    sidemask: int = 3,
    kc: KeycapConfig = KC,
    sc: StemConfig = SC,
    lc: LayoutConfig = LC,
    key_angles: Optional[List[List[Tuple[float, float]]]] = None,
    key_height: Optional[List[List[Optional[float]]]] = None,
    key_face_tilt: Optional[List[List[float]]] = None,
    thumb_sweep: Optional[List[Tuple[float, float]]] = None,
    thumb_face_tilt: Optional[List[float]] = None,
    layout_profile: Optional[str] = None,
    legend_profile: Optional[str] = None,
) -> cq.Workplane:


    SUPPORT_ANGLE_REPORT.clear()
    if sidemask not in (1,2,3):
        raise ValueError("sidemask must be 1, 2, or 3")
    if not math.isfinite(lc.unit) or lc.unit<=0:
        raise ValueError("LayoutConfig.unit must be finite and positive")
    key_angles = KEY_ANGLES if key_angles is None else key_angles
    key_height = KEY_HEIGHT if key_height is None else key_height
    key_face_tilt = KEY_FACE_TILT if key_face_tilt is None else key_face_tilt
    thumb_sweep = THUMB_SWEEP if thumb_sweep is None else thumb_sweep
    thumb_face_tilt = THUMB_FACE_TILT if thumb_face_tilt is None else thumb_face_tilt
    for matrix,name in ((key_angles,"KEY_ANGLES"),(key_height,"KEY_HEIGHT"),
                         (key_face_tilt,"KEY_FACE_TILT")):
        _validate_k4_matrix(matrix, lc, name)
    if (lc.rows, lc.columns) != (LAYOUT_ROWS, LAYOUT_COLUMNS):
        raise ValueError(f"script requires a {LAYOUT_ROWS} x {LAYOUT_COLUMNS} main matrix")
    if len(SUPPORT_ROW_PRINT_SIGNS) != LAYOUT_ROWS:
        raise ValueError(f"SUPPORT_ROW_PRINT_SIGNS must contain {LAYOUT_ROWS} values")
    for j, row_name in enumerate(ROW_NAMES):
        _validate_geometry(key_height[j], key_angles[j], key_face_tilt[j], lc.columns, f"row {row_name}")
    _validate_geometry(lc.thumb_heights, thumb_sweep, thumb_face_tilt, 5, "Thumb")
    profile_name = LAYOUT_PROFILE if layout_profile is None else layout_profile
    profile = _profile_masks(profile_name)
    legend_name = _resolve_legend_profile(profile_name, legend_profile)
    legend_profile = LEGEND_PROFILES[legend_name]
    sides = [side for bit, side in ((1, "left"), (2, "right")) if sidemask & bit]
    if not sum(_profile_count(profile, side) for side in sides):
        raise ValueError("No active keys in selected generation mode")
    all_solids: List[cq.Solid] = []
    # The v3 both-hand offsets place the two inner columns at the same X.
    # Keep original coordinates unless both inner positions are active on a row.
    shared_inner = sidemask == 3 and (any(l[-1] and r[0] for l, r in zip(profile["left"], profile["right"]))
        or (profile["thumb_left"][-1] and profile["thumb_right"][0]))
    extra = lc.unit / 2 if shared_inner else 0.0

    if sidemask in (1, 3):
        left = _build_hand_solids(lc, kc, sc, False, profile, legend_profile,
                                  key_angles, key_height, key_face_tilt,
                                  thumb_sweep, thumb_face_tilt)
        # The extra outer column shifts old left indices by one; preserve their X.
        dx = -lc.unit * 4.5 if sidemask == 1 else -lc.unit * 6.5 - extra
        all_solids.extend(translate_solid(s, dx, 0, 0) for s in left)

    if sidemask in (2, 3):
        right = _build_hand_solids(lc, kc, sc, True, profile, legend_profile,
                                   key_angles, key_height, key_face_tilt,
                                   thumb_sweep, thumb_face_tilt)
        dx = -lc.unit * 2.5 if sidemask == 2 else lc.unit * 0.5 + extra
        all_solids.extend(translate_solid(s, dx, 0, 0) for s in right)


    if all_solids:
        min_z = min(s.BoundingBox().zmin for s in all_solids)
        if min_z < -0.001:
            all_solids = [translate_solid(s, 0, 0, -min_z) for s in all_solids]
    return cq.Workplane("XY").newObject([cq.Compound.makeCompound(all_solids)])
    return cq.Workplane("XY")


def build_test_keycap(kc: KeycapConfig = KC, sc: StemConfig = SC,
                      lc: LayoutConfig = LC) -> cq.Workplane:

    solids = build_keycap(
        kc, sc,
        face_offset=(0, 0, lc.max_height),
        face_angle=(0, 0, 0),
        dimple_depth=lc.dimple_depth,
        n=kc.slices,
        unit=1.0,
        boot=(lc.boot_keycap, lc.boot_stem),
        face_tilt=lc.face_tilt,
        top_legend=TOP_LEGEND_TEST,
    )
    min_z = min(s.BoundingBox().zmin for s in solids)
    if min_z < -0.001:
        solids = [translate_solid(s, 0, 0, -min_z) for s in solids]
    return cq.Workplane("XY").newObject([cq.Compound.makeCompound(solids)])


def export_step(wp: cq.Workplane, path: str) -> None:

    cq.exporters.export(wp, path)
    print(f"Exported: {path}")


def export_stl(wp: cq.Workplane, path: str) -> None:

    cq.exporters.export(wp, path, exportType="STL")
    print(f"Exported: {path}")


def _runtime_note(message: str) -> None:
    print(message, flush=True)
    editor_log = globals().get("log")
    if callable(editor_log):
        try:
            editor_log(message)
        except Exception:

            pass


def _is_cq_editor() -> bool:

    try:
        show_object
        return True
    except NameError:
        pass

    try:
        from ocp_vscode import show
        return True
    except ImportError:
        return False


def _show(result: cq.Workplane, name: str = "ergohaven") -> None:
    editor_show = globals().get("show_object")
    if callable(editor_show):
        editor_show(result, name=name, options={"alpha": 0.0})
        return
    try:
        from ocp_vscode import show
    except ImportError as exc:
        raise RuntimeError("No CAD viewer is available: show_object or ocp_vscode required") from exc
    show(result, names=[name])


if _is_cq_editor():
    import traceback as _tb
    import sys as _runtime_sys
    _runtime_note(
        f"[Ergohaven] Python {_runtime_sys.version.split()[0]} | "
        f"CadQuery {getattr(cq, '__version__', 'unknown')} | "
        f"OCP {getattr(_runtime_sys.modules.get('OCP'), '__version__', 'unknown')}"
    )
    _preset = _QUALITY_PRESETS.get(QUALITY, _QUALITY_PRESETS["production"])
    _kc = KeycapConfig(slices=_preset["slices"])
    _runtime_note(f"[Ergohaven] MODE={MODE!r}, QUALITY={QUALITY!r} (slices={_kc.slices}), LAYOUT_PROFILE={LAYOUT_PROFILE}")
    try:
        _validate_profiles()
        _legend_name = _resolve_legend_profile(LAYOUT_PROFILE)
        _runtime_note(f"[Ergohaven] LEGEND_PROFILE={_legend_name}")
        if MODE == "single":
            _result = build_test_keycap(_kc)
            _runtime_note(f"[Ergohaven] single keycap built OK")
            _show(_result, "test_keycap")
        elif MODE == "left":
            _runtime_note("[Ergohaven] building left hand layout...")
            _result = build_layout(1, kc=_kc, key_angles=KEY_ANGLES, key_height=KEY_HEIGHT, key_face_tilt=KEY_FACE_TILT, thumb_sweep=THUMB_SWEEP, thumb_face_tilt=THUMB_FACE_TILT)
            _runtime_note(f"[Ergohaven] left hand built OK, solids: {len(_result.solids().vals())}")
            _show(_result, "left_hand")
        elif MODE == "right":
            _runtime_note("[Ergohaven] building right hand layout...")
            _result = build_layout(2, kc=_kc, key_angles=KEY_ANGLES, key_height=KEY_HEIGHT, key_face_tilt=KEY_FACE_TILT, thumb_sweep=THUMB_SWEEP, thumb_face_tilt=THUMB_FACE_TILT)
            _runtime_note(f"[Ergohaven] right hand built OK, solids: {len(_result.solids().vals())}")
            _show(_result, "right_hand")
        elif MODE == "both":
            _runtime_note("[Ergohaven] building both hands layout...")
            _result = build_layout(3, kc=_kc, key_angles=KEY_ANGLES, key_height=KEY_HEIGHT, key_face_tilt=KEY_FACE_TILT, thumb_sweep=THUMB_SWEEP, thumb_face_tilt=THUMB_FACE_TILT)
            _runtime_note(f"[Ergohaven] both hands built OK, solids: {len(_result.solids().vals())}")
            _show(_result, "ergohaven")
        else:
            _runtime_note(f"[Ergohaven] Unknown MODE: {MODE!r}")
    except Exception as _e:
        _runtime_note(f"[Ergohaven] ERROR: {_e}")
        _runtime_note(_tb.format_exc())
        raise
    finally:
        _finalize_runtime_notes()

elif __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=f"Sculpt v{__version__} - Ergohaven Keycaps (CadQuery)")
    parser.add_argument("--mode", choices=["single", "left", "right", "both"],
                        default=MODE, help="Generation mode")
    parser.add_argument("--quality", choices=["draft", "production"],
                        default="production", help="Quality (draft=preview, production=export)")
    parser.add_argument("--layout", choices=tuple(LAYOUT_PROFILES), default=LAYOUT_PROFILE,
                        help=f"Physical layout profile (default: {LAYOUT_PROFILE})")
    parser.add_argument("--legend-profile", choices=tuple(LEGEND_PROFILES), default=LEGEND_PROFILE,
                        help=f"Compatible legend profile (default: {LEGEND_PROFILE or 'same name as layout'})")
    parser.add_argument("--list-layouts", action="store_true",
                        help="List physical profiles, key counts and compatible legend profiles")

    parser.add_argument("--output", default=None, help="Output file (STEP/STL)")
    parser.add_argument("--slices", type=int, default=None,
                        help="Slice count override")
    legend_options = parser.add_mutually_exclusive_group()
    legend_options.add_argument("--legends", dest="legends", action="store_true",
                                help="Enable top engraving")
    legend_options.add_argument("--no-legends", dest="legends", action="store_false",
                                help="Disable top engraving (keep inner labels and homing bumps)")
    parser.set_defaults(legends=TOP_LEGEND_ENABLED)
    args = parser.parse_args()
    if args.list_layouts:
        try:
            _list_layouts()
        except ValueError as exc:
            parser.error(str(exc))
        raise SystemExit(0)
    LAYOUT_PROFILE = args.layout
    LEGEND_PROFILE = args.legend_profile
    TOP_LEGEND_ENABLED = args.legends
    try:
        _validate_profiles()
        _resolve_legend_profile(LAYOUT_PROFILE)
    except ValueError as exc:
        parser.error(str(exc))


    preset = _QUALITY_PRESETS.get(args.quality, _QUALITY_PRESETS["production"])
    _slices = args.slices if args.slices is not None else preset["slices"]
    kc = KeycapConfig(slices=_slices)

    try:
        if args.mode == "single":
            result = build_test_keycap(kc)
            out = args.output or "test_keycap.step"
        elif args.mode == "left":
            result = build_layout(1, kc=kc, key_angles=KEY_ANGLES, key_height=KEY_HEIGHT, key_face_tilt=KEY_FACE_TILT, thumb_sweep=THUMB_SWEEP, thumb_face_tilt=THUMB_FACE_TILT)
            out = args.output or "left_hand.step"
        elif args.mode == "right":
            result = build_layout(2, kc=kc, key_angles=KEY_ANGLES, key_height=KEY_HEIGHT, key_face_tilt=KEY_FACE_TILT, thumb_sweep=THUMB_SWEEP, thumb_face_tilt=THUMB_FACE_TILT)
            out = args.output or "right_hand.step"
        else:
            result = build_layout(3, kc=kc, key_angles=KEY_ANGLES, key_height=KEY_HEIGHT, key_face_tilt=KEY_FACE_TILT, thumb_sweep=THUMB_SWEEP, thumb_face_tilt=THUMB_FACE_TILT)
            out = args.output or "ergohaven_full.step"

        if out.endswith(".stl"):
            export_stl(result, out)
        else:
            export_step(result, out)
        print("Done!")
    finally:
        _finalize_runtime_notes()

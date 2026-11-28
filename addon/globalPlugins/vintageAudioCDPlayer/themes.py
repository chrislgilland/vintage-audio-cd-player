"""Theme table for Vintage Audio CD Player.

Developed by Chris Gilland.
Pure Python: no wx, no NVDA imports, so this module can be tested
with plain python3.
"""

# name -> shell hex colour. Black is the default.
THEMES = {
    "Black": "#000000",
    "Baby Blue": "#6FBCE8",
    "Baby Pink": "#EFA8B8",
    "Baby Purple": "#AFA2D9",
    "Beige": "#C79A63",
    "Bright Fluorescent Neon Purple": "#B217E6",
    "Brown": "#4F3018",
    "Dark Burgundy": "#4A0012",
    "Fire Engine Red": "#CE2029",
    "Fluorescent Bright Neon Blue": "#1F51FF",
    "Fluorescent Bright Neon Green": "#39FF14",
    "Fluorescent Bright Neon Yellow": "#DFFF00",
    "Hot Pink": "#F50087",
    "Light Charcoal Gray": "#46525A",
    "Rainbow": "#FFFFFF",  # base only; shell is painted with ROYGBIV blotches
    "Snow White": "#FFFFFF",
    "Turquoise": "#33B3A6",
}

THEME_NAMES = list(THEMES.keys())
DEFAULT_THEME = "Black"

ROYGBIV = ["#FF0000", "#FF7F00", "#FFFF00", "#00FF00",
           "#0000FF", "#4B0082", "#9400D3"]


def dim_hex(value, factor=0.82):
    """Return the same colour, dimmed by the given factor (0-1)."""
    r, g, b = hex_to_rgb(value)
    return "#%02X%02X%02X" % (int(r * factor), int(g * factor), int(b * factor))


def hex_to_rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


# Rainbow shell palette: the ROYGBIV blotch colours, dimmed a little
# (approved by Chris Gilland, 2026-11-27: same shades, not quite as bright).
ROYGBIV_DIMMED = [dim_hex(c) for c in ROYGBIV]


def relative_luminance(value):
    def channel(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = hex_to_rgb(value)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(hex_a, hex_b):
    la, lb = relative_luminance(hex_a), relative_luminance(hex_b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def is_dark_shell(name):
    if name == "Rainbow":
        return False  # blotches vary; use dark buttons with strong outline
    return relative_luminance(THEMES[name]) < 0.35


def button_colors(name):
    """Return (background hex, text hex) for the buttons on a shell.

    The button background is whichever solid candidate contrasts most
    strongly with the shell itself, so buttons stay clearly noticeable
    on every theme (silver-gray on the default black shell, as
    specified; dark on light and neon shells; white where that wins,
    e.g. on saturated red and blue). The text colour is the opposite
    extreme, keeping button text contrast well above 4.5.
    Rainbow is blotchy, so it always uses near-black buttons with a
    strong outline: they stand out on every colour blotch.
    """
    if name == "Rainbow":
        return ("#111111", "#FFFFFF")
    if name == "Black":
        # Specified look for the default theme: silver-gray buttons
        # with dark text on the black shell (contrast 11.54).
        return ("#C0C0C0", "#000000")
    shell = THEMES[name]
    candidates = ["#C0C0C0", "#FFFFFF", "#111111", "#000000"]
    bg = max(candidates, key=lambda c: contrast_ratio(c, shell))
    fg = "#FFFFFF" if relative_luminance(bg) < 0.35 else "#000000"
    return (bg, fg)

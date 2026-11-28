"""Theme verification for Vintage Audio CD Player.
Run: python3 tests/verify_themes.py
Developed by Chris Gilland."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon",
                                "globalPlugins", "vintageAudioCDPlayer"))
from themes import THEMES, THEME_NAMES, DEFAULT_THEME, ROYGBIV, \
    button_colors, contrast_ratio

EXPECTED = ["Fire Engine Red", "Black", "Light Charcoal Gray",
            "Snow White", "Fluorescent Bright Neon Yellow",
            "Fluorescent Bright Neon Green",
            "Fluorescent Bright Neon Blue", "Turquoise", "Dark Burgundy",
            "Brown", "Beige", "Hot Pink", "Baby Pink", "Baby Blue",
            "Baby Purple", "Bright Fluorescent Neon Purple", "Rainbow"]


def main():
    assert len(THEME_NAMES) == 17, THEME_NAMES
    for name in EXPECTED:
        assert name in THEMES, "missing theme %s" % name
    assert DEFAULT_THEME == "Black"
    assert THEMES["Snow White"] == "#FFFFFF", THEMES["Snow White"]
    assert THEMES["Black"] == "#000000"
    assert len(ROYGBIV) == 7
    print("Theme table (%d themes):" % len(THEME_NAMES))
    for name in THEME_NAMES:
        bg, fg = button_colors(name)
        ratio = contrast_ratio(bg, fg)
        shell_ratio = contrast_ratio(bg, THEMES[name])
        print("  %-36s shell=%s  button bg=%s text=%s  text contrast=%.2f"
              "  button-vs-shell=%.2f"
              % (name, THEMES[name], bg, fg, ratio, shell_ratio))
        assert ratio >= 4.5, (name, ratio)
        if name == "Black":
            assert bg == "#C0C0C0"  # silver-gray buttons on black shell
        if name != "Rainbow":
            assert shell_ratio >= 3.0, (name, shell_ratio)
    print("All theme checks passed: 17 themes present, Snow White is "
          "#FFFFFF, Black is #000000, every button colour pair has "
          "contrast >= 4.5, and every button background contrasts "
          ">= 3.0 against its shell (Rainbow exempt: blotches vary, "
          "near-black buttons with outline are used).")


if __name__ == "__main__":
    main()

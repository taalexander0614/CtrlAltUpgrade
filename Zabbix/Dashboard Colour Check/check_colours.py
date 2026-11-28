#!/usr/bin/env python3
"""Check dashboard colours against every theme ground at once.

Some tools (Zabbix is one) store a single hex per widget setting and use it on
both the light and the dark theme. This script checks each colour you plan to
use against every background it will sit on, using the WCAG 2.1 contrast
formula, and says which pairs fail.

Edit the CONFIG block, then run:  python3 check_colours.py
Exit code is 1 if any pair fails, so it can run in CI.
No dependencies beyond the Python standard library.
"""
import sys

# ---- CONFIG -----------------------------------------------------------------
# Every background a widget can sit on (light card, page ground, dark card...).
GROUNDS = {
    "white card": "FFFFFF",
    "light page": "F4F5F7",
    "dark card": "1E2126",
}

# Colours drawn straight onto a ground: graph lines, bars, fills.
# WCAG 1.4.11 asks for 3:1 against what's next to them.
GRAPHICS = {
    "series 1": "2F8A3E",
    "series 2": "808890",
    "bar warning": "B07800",
    "bar danger": "D23F31",
}

# Cell fills that carry a text label (honeycomb cells, tinted tiles).
# Each fill is checked against the label colour, which needs 4.5:1.
LABEL_COLOUR = "1A1C20"   # the dark "ink" you force for labels
FILLS = {
    "good cell": "BDE3C4",
    "warning cell": "FFCB52",
    "bad cell": "FF8C7C",
}

GRAPHIC_MIN = 3.0
TEXT_MIN = 4.5
# -----------------------------------------------------------------------------


def luminance(hex_colour):
    """Relative luminance, as defined in WCAG 2.1."""
    def channel(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def main():
    failures = 0

    print(f"Graphics (need {GRAPHIC_MIN}:1 on every ground)")
    for name, colour in GRAPHICS.items():
        results = []
        for ground_name, ground in GROUNDS.items():
            ratio = contrast(colour, ground)
            ok = ratio >= GRAPHIC_MIN
            failures += not ok
            results.append(f"{ground_name} {ratio:.2f}{'' if ok else ' FAIL'}")
        print(f"  {name:<14} #{colour}  " + " | ".join(results))

    print(f"\nFills with a #{LABEL_COLOUR} label (need {TEXT_MIN}:1)")
    for name, colour in FILLS.items():
        ratio = contrast(colour, LABEL_COLOUR)
        ok = ratio >= TEXT_MIN
        failures += not ok
        print(f"  {name:<14} #{colour}  {ratio:.2f}{'' if ok else ' FAIL'}")

    print(f"\n{failures} failing pair(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

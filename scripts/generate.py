#!/usr/bin/env python3
"""Generate chip.json and wokwi-chip.svg from a shared pin configuration.

This script is the single source of truth for the TCA9548A chip definition.
Pin names, positions, and layout constants are defined once here and used to
produce both the Wokwi JSON descriptor and the SVG visual.

Usage:
    python scripts/generate.py          # writes chip.json + wokwi-chip.svg
    python scripts/generate.py --check  # exits non-zero if files are stale
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

# ---------------------------------------------------------------------------
# Shared configuration
# ---------------------------------------------------------------------------

CHIP_META = {
    "name": "TCA9548A I2C Multiplexer",
    "author": "Your Name",
    "version": "1.0.0",
    "keywords": ["I2C", "multiplexer", "switch", "8-channel"],
    "description": "8-Channel I2C Bus Multiplexer for controlling multiple I2C devices",
}

NUM_CHANNELS = 8

LEFT_X = 0
RIGHT_X = 160
CHIP_WIDTH = 160

# Vertical spacing constants (shared by both generators)
FIRST_PIN_Y = 14
LEFT_PIN_SPACING = 14
RIGHT_PIN_SPACING = 14

# SVG layout constants
SVG_BODY_X = 8
SVG_BODY_Y = 8
SVG_BODY_WIDTH = 144
SVG_NOTCH_R = 2
SVG_LEFT_LABEL_X = 15
SVG_RIGHT_LABEL_X = 130
SVG_FONT_SIZE = 7
SVG_LABEL_FILL = "#aaaaaa"
SVG_BODY_FILL = "#1a1a2e"
SVG_BODY_STROKE = "#0f3460"
SVG_TITLE_FILL = "#00d4ff"


@dataclass(frozen=True)
class Pin:
    name: str
    side: str  # "left" or "right"


# Left-side control pins (fixed list)
LEFT_PINS: list[Pin] = [
    Pin("GND", "left"),
    Pin("SDA", "left"),
    Pin("SCL", "left"),
    Pin("INT", "left"),
    Pin("A0", "left"),
    Pin("A1", "left"),
    Pin("A2", "left"),
    Pin("RESET", "left"),
    Pin("VCC", "left"),
]

# SVG label overrides (when the label text differs from the net name)
SVG_LABEL_OVERRIDES: dict[str, str] = {
    "RESET": "RST",
}


def _channel_pins() -> list[Pin]:
    """Generate SDA/SCL pin pairs for each channel."""
    pins: list[Pin] = []
    for ch in range(NUM_CHANNELS):
        pins.append(Pin(f"CH{ch}-SDA", "right"))
        pins.append(Pin(f"CH{ch}-SCL", "right"))
    return pins


RIGHT_PINS: list[Pin] = _channel_pins()
ALL_PINS: list[Pin] = LEFT_PINS + RIGHT_PINS


def _pin_y(pins: list[Pin], index: int) -> int:
    """Compute the y-coordinate for a pin at *index* within its side group."""
    return FIRST_PIN_Y + index * LEFT_PIN_SPACING


def _chip_height() -> int:
    max_left_y = _pin_y(LEFT_PINS, len(LEFT_PINS) - 1)
    max_right_y = _pin_y(RIGHT_PINS, len(RIGHT_PINS) - 1)
    return max(max_left_y, max_right_y) + FIRST_PIN_Y


# ---------------------------------------------------------------------------
# chip.json generator
# ---------------------------------------------------------------------------

def build_chip_json() -> str:
    nets = []
    for i, pin in enumerate(LEFT_PINS):
        nets.append({"name": pin.name, "x": LEFT_X, "y": _pin_y(LEFT_PINS, i), "side": pin.side})
    for i, pin in enumerate(RIGHT_PINS):
        nets.append({"name": pin.name, "x": RIGHT_X, "y": _pin_y(RIGHT_PINS, i), "side": pin.side})

    chip = {
        **CHIP_META,
        "net": nets,
        "width": CHIP_WIDTH,
        "height": _chip_height(),
    }
    return json.dumps(chip, indent=2) + "\n"


# ---------------------------------------------------------------------------
# wokwi-chip.svg generator
# ---------------------------------------------------------------------------

def _svg_label(pin: Pin) -> str:
    return SVG_LABEL_OVERRIDES.get(pin.name, pin.name)


def build_chip_svg() -> str:
    height = _chip_height()
    body_height = height - 2 * SVG_BODY_Y

    lines: list[str] = []
    lines.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {CHIP_WIDTH} {height}">')
    lines.append("  <!-- Chip body -->")
    lines.append(
        f'  <rect x="{SVG_BODY_X}" y="{SVG_BODY_Y}" '
        f'width="{SVG_BODY_WIDTH}" height="{body_height}" '
        f'fill="{SVG_BODY_FILL}" stroke="{SVG_BODY_STROKE}" '
        f'stroke-width="2" rx="4"/>'
    )
    lines.append("")

    lines.append("  <!-- Center notch (DIP indicator) -->")
    notch_cy = SVG_BODY_Y + SVG_NOTCH_R + 2
    lines.append(
        f'  <circle cx="{CHIP_WIDTH // 2}" cy="{notch_cy}" '
        f'r="{SVG_NOTCH_R}" fill="{SVG_BODY_STROKE}"/>'
    )
    lines.append("")

    # Title labels
    mid_y = height // 2
    lines.append("  <!-- Chip label -->")
    lines.append(
        f'  <text x="{CHIP_WIDTH // 2}" y="{mid_y - 6}" '
        f'font-size="18" font-weight="bold" fill="{SVG_TITLE_FILL}" '
        f'text-anchor="middle">TCA9548A</text>'
    )
    lines.append(
        f'  <text x="{CHIP_WIDTH // 2}" y="{mid_y + 12}" '
        f'font-size="9" fill="#888888" text-anchor="middle">I2C Multiplexer</text>'
    )
    lines.append("")

    # Left-side pin labels
    lines.append("  <!-- Left side pin labels -->")
    for i, pin in enumerate(LEFT_PINS):
        y = _pin_y(LEFT_PINS, i) + 6  # offset for text baseline
        label = _svg_label(pin)
        lines.append(
            f'  <text x="{SVG_LEFT_LABEL_X}" y="{y}" '
            f'font-size="{SVG_FONT_SIZE}" fill="{SVG_LABEL_FILL}">{label}</text>'
        )
    lines.append("")

    # Right-side pin labels
    lines.append("  <!-- Right side pin labels -->")
    for i, pin in enumerate(RIGHT_PINS):
        y = _pin_y(RIGHT_PINS, i) + 6
        label = _svg_label(pin)
        lines.append(
            f'  <text x="{SVG_RIGHT_LABEL_X}" y="{y}" '
            f'font-size="{SVG_FONT_SIZE}" fill="{SVG_LABEL_FILL}" '
            f'text-anchor="end">{label}</text>'
        )
    lines.append("")

    # Decorative separator
    separator_y = height - FIRST_PIN_Y * 2
    lines.append("  <!-- Decorative lines -->")
    lines.append(
        f'  <line x1="20" y1="{separator_y}" x2="140" y2="{separator_y}" '
        f'stroke="{SVG_BODY_STROKE}" stroke-width="0.5" stroke-dasharray="2,2"/>'
    )

    lines.append("</svg>")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    chip_json_path = repo_root / "chip.json"
    chip_svg_path = repo_root / "wokwi-chip.svg"

    new_json = build_chip_json()
    new_svg = build_chip_svg()

    if "--check" in sys.argv:
        stale = False
        for path, content in [(chip_json_path, new_json), (chip_svg_path, new_svg)]:
            if not path.exists() or path.read_text() != content:
                print(f"STALE: {path.name}")
                stale = True
        if stale:
            print("Run 'python scripts/generate.py' to regenerate.")
            return 1
        print("All generated files are up to date.")
        return 0

    chip_json_path.write_text(new_json)
    chip_svg_path.write_text(new_svg)
    print(f"Generated {chip_json_path.name} and {chip_svg_path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

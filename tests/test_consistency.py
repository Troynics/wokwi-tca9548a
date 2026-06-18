"""Cross-file consistency tests – ensures chip.json and wokwi-chip.svg stay in sync."""

import re
import xml.etree.ElementTree as ET

import pytest


class TestPinLabelConsistency:
    """Verify every pin defined in chip.json has a matching label in the SVG."""

    def _svg_text_labels(self, svg_root):
        texts = (
            svg_root.findall(".//{http://www.w3.org/2000/svg}text")
            or svg_root.findall(".//text")
        )
        labels = set()
        for t in texts:
            if t.text:
                labels.add(t.text.strip())
        return labels

    def _chip_pin_names(self, chip_json):
        return [p["name"] for p in chip_json["net"]]

    def test_all_chip_pins_have_svg_label(self, chip_json, svg_root):
        svg_labels = self._svg_text_labels(svg_root)
        pin_names = self._chip_pin_names(chip_json)
        # RESET is abbreviated to RST in the SVG; map known abbreviations
        abbreviations = {"RESET": "RST"}
        for name in pin_names:
            display_name = abbreviations.get(name, name)
            assert display_name in svg_labels, (
                f"Pin '{name}' (display: '{display_name}') defined in chip.json "
                f"has no matching label in SVG. SVG labels: {sorted(svg_labels)}"
            )

    def test_no_extra_pin_labels_in_svg(self, chip_json, svg_root):
        svg_labels = self._svg_text_labels(svg_root)
        pin_names = set(self._chip_pin_names(chip_json))
        abbreviations = {"RESET": "RST"}
        reverse_abbrevs = {v: k for k, v in abbreviations.items()}
        non_pin_labels = {"TCA9548A", "I2C Multiplexer"}
        for label in svg_labels:
            if label in non_pin_labels:
                continue
            canonical = reverse_abbrevs.get(label, label)
            assert canonical in pin_names, (
                f"SVG label '{label}' does not correspond to any pin in chip.json"
            )


class TestDimensionConsistency:
    """Ensure chip.json dimensions match the SVG viewBox."""

    def test_width_matches(self, chip_json, svg_root):
        vb = svg_root.attrib["viewBox"]
        svg_w = float(vb.split()[2])
        assert svg_w == chip_json["width"]

    def test_height_matches(self, chip_json, svg_root):
        vb = svg_root.attrib["viewBox"]
        svg_h = float(vb.split()[3])
        assert svg_h == chip_json["height"]


class TestPinSideConsistency:
    """Verify left-side pins are labelled near the left in the SVG and vice versa."""

    def _svg_text_positions(self, svg_root):
        texts = (
            svg_root.findall(".//{http://www.w3.org/2000/svg}text")
            or svg_root.findall(".//text")
        )
        positions = {}
        for t in texts:
            if t.text and "x" in t.attrib:
                positions[t.text.strip()] = float(t.attrib["x"])
        return positions

    def test_left_pins_have_low_x(self, chip_json, svg_root):
        positions = self._svg_text_positions(svg_root)
        midpoint = chip_json["width"] / 2
        abbreviations = {"RESET": "RST"}
        for pin in chip_json["net"]:
            if pin["side"] != "left":
                continue
            display = abbreviations.get(pin["name"], pin["name"])
            if display in positions:
                assert positions[display] < midpoint, (
                    f"Left-side pin '{pin['name']}' label is at x={positions[display]}, "
                    f"expected < {midpoint}"
                )

    def test_right_pins_have_high_x(self, chip_json, svg_root):
        positions = self._svg_text_positions(svg_root)
        midpoint = chip_json["width"] / 2
        for pin in chip_json["net"]:
            if pin["side"] != "right":
                continue
            if pin["name"] in positions:
                assert positions[pin["name"]] > midpoint, (
                    f"Right-side pin '{pin['name']}' label is at x={positions[pin['name']]}, "
                    f"expected > {midpoint}"
                )


class TestPinCountConsistency:
    """Verify pin counts are consistent across files."""

    def test_total_pin_count(self, chip_json, svg_root):
        json_count = len(chip_json["net"])
        texts = (
            svg_root.findall(".//{http://www.w3.org/2000/svg}text")
            or svg_root.findall(".//text")
        )
        non_pin_labels = {"TCA9548A", "I2C Multiplexer"}
        svg_pin_labels = [
            t.text.strip() for t in texts
            if t.text and t.text.strip() not in non_pin_labels
        ]
        assert len(svg_pin_labels) == json_count, (
            f"chip.json has {json_count} pins but SVG has {len(svg_pin_labels)} pin labels"
        )

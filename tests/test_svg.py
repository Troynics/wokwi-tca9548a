"""Tests for wokwi-chip.svg – validates structure, dimensions, and pin labels."""

import os
import re
import xml.etree.ElementTree as ET

import pytest

NS = {"svg": "http://www.w3.org/2000/svg"}


# ---------------------------------------------------------------------------
# File-level validation
# ---------------------------------------------------------------------------

class TestSvgFileIntegrity:
    def test_file_exists(self, svg_path):
        assert os.path.isfile(svg_path)

    def test_valid_xml(self, svg_path):
        ET.parse(svg_path)

    def test_root_is_svg(self, svg_root):
        assert svg_root.tag == "{http://www.w3.org/2000/svg}svg" or svg_root.tag == "svg"

    def test_has_viewbox(self, svg_root):
        assert "viewBox" in svg_root.attrib, "SVG must have a viewBox attribute"


# ---------------------------------------------------------------------------
# ViewBox and dimensions
# ---------------------------------------------------------------------------

class TestSvgDimensions:
    def _parse_viewbox(self, svg_root):
        vb = svg_root.attrib["viewBox"]
        parts = [float(x) for x in vb.split()]
        assert len(parts) == 4
        return parts  # min-x, min-y, width, height

    def test_viewbox_has_four_values(self, svg_root):
        self._parse_viewbox(svg_root)

    def test_viewbox_origin_is_zero(self, svg_root):
        min_x, min_y, _, _ = self._parse_viewbox(svg_root)
        assert min_x == 0 and min_y == 0

    def test_viewbox_width_positive(self, svg_root):
        _, _, w, _ = self._parse_viewbox(svg_root)
        assert w > 0

    def test_viewbox_height_positive(self, svg_root):
        _, _, _, h = self._parse_viewbox(svg_root)
        assert h > 0

    def test_viewbox_matches_chip_json_dimensions(self, svg_root, chip_json):
        _, _, w, h = self._parse_viewbox(svg_root)
        assert w == chip_json["width"], f"SVG width {w} != chip.json width {chip_json['width']}"
        assert h == chip_json["height"], f"SVG height {h} != chip.json height {chip_json['height']}"


# ---------------------------------------------------------------------------
# Chip body rectangle
# ---------------------------------------------------------------------------

class TestSvgChipBody:
    def _find_rects(self, svg_root):
        return svg_root.findall(".//{http://www.w3.org/2000/svg}rect") or svg_root.findall(".//rect")

    def test_has_body_rect(self, svg_root):
        rects = self._find_rects(svg_root)
        assert len(rects) >= 1, "SVG must contain at least one <rect> for the chip body"

    def test_body_rect_has_fill(self, svg_root):
        rects = self._find_rects(svg_root)
        body = rects[0]
        assert "fill" in body.attrib, "Chip body rect must have a fill color"

    def test_body_rect_has_dimensions(self, svg_root):
        rects = self._find_rects(svg_root)
        body = rects[0]
        assert "width" in body.attrib and "height" in body.attrib

    def test_body_rect_has_stroke(self, svg_root):
        rects = self._find_rects(svg_root)
        body = rects[0]
        assert "stroke" in body.attrib, "Chip body rect should have a stroke for visibility"


# ---------------------------------------------------------------------------
# Text elements (pin labels and chip name)
# ---------------------------------------------------------------------------

class TestSvgTextElements:
    def _find_texts(self, svg_root):
        return svg_root.findall(".//{http://www.w3.org/2000/svg}text") or svg_root.findall(".//text")

    def test_has_text_elements(self, svg_root):
        texts = self._find_texts(svg_root)
        assert len(texts) > 0, "SVG must contain <text> elements for labels"

    def test_has_chip_name_label(self, svg_root):
        texts = self._find_texts(svg_root)
        text_contents = [t.text for t in texts if t.text]
        assert any("TCA9548A" in t for t in text_contents), "SVG must contain chip name 'TCA9548A'"

    def test_has_subtitle_label(self, svg_root):
        texts = self._find_texts(svg_root)
        text_contents = [t.text.lower() for t in texts if t.text]
        assert any("multiplexer" in t for t in text_contents), "SVG should mention 'Multiplexer'"

    def test_text_elements_have_font_size(self, svg_root):
        texts = self._find_texts(svg_root)
        for t in texts:
            assert "font-size" in t.attrib, f"Text '{t.text}' is missing font-size attribute"

    def test_text_elements_have_fill(self, svg_root):
        texts = self._find_texts(svg_root)
        for t in texts:
            assert "fill" in t.attrib, f"Text '{t.text}' is missing fill attribute"

    def test_pin_labels_present(self, svg_root):
        texts = self._find_texts(svg_root)
        text_contents = {t.text.strip() for t in texts if t.text}
        expected_labels = ["GND", "SDA", "SCL", "INT", "A0", "A1", "A2", "VCC"]
        for label in expected_labels:
            assert label in text_contents, f"Missing pin label in SVG: {label}"

    def test_channel_labels_present(self, svg_root):
        texts = self._find_texts(svg_root)
        text_contents = {t.text.strip() for t in texts if t.text}
        for ch in range(5):
            for signal in ["SDA", "SCL"]:
                label = f"CH{ch}-{signal}"
                assert label in text_contents, f"Missing channel label in SVG: {label}"


# ---------------------------------------------------------------------------
# DIP notch indicator
# ---------------------------------------------------------------------------

class TestSvgNotch:
    def _find_circles(self, svg_root):
        return svg_root.findall(".//{http://www.w3.org/2000/svg}circle") or svg_root.findall(".//circle")

    def test_has_notch_indicator(self, svg_root):
        circles = self._find_circles(svg_root)
        assert len(circles) >= 1, "SVG should have a circle element for the DIP notch indicator"

    def test_notch_near_top(self, svg_root):
        circles = self._find_circles(svg_root)
        notch = circles[0]
        cy = float(notch.attrib.get("cy", 999))
        assert cy < 30, f"DIP notch should be near the top of the chip, got cy={cy}"


# ---------------------------------------------------------------------------
# SVG structure validation
# ---------------------------------------------------------------------------

class TestSvgStructure:
    def test_has_namespace(self, svg_root):
        tag = svg_root.tag
        assert "svg" in tag.lower()

    def test_no_script_elements(self, svg_root):
        scripts = svg_root.findall(".//{http://www.w3.org/2000/svg}script") or svg_root.findall(".//script")
        assert len(scripts) == 0, "SVG should not contain <script> elements"

    def test_no_external_references(self, svg_path):
        with open(svg_path, "r") as f:
            content = f.read()
        assert "xlink:href" not in content or "http" not in content.split("xlink:href")[1].split('"')[1] if "xlink:href" in content else True

    def test_has_comments(self, svg_path):
        with open(svg_path, "r") as f:
            content = f.read()
        assert "<!--" in content, "SVG should contain comments describing sections"

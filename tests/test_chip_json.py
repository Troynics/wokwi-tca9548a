"""Tests for chip.json – validates structure, metadata, and pin definitions."""

import json
import os

import pytest


# ---------------------------------------------------------------------------
# File-level validation
# ---------------------------------------------------------------------------

class TestChipJsonFileIntegrity:
    def test_file_exists(self, chip_json_path):
        assert os.path.isfile(chip_json_path)

    def test_valid_json(self, chip_json_path):
        with open(chip_json_path, "r") as f:
            data = json.load(f)
        assert isinstance(data, dict)

    def test_file_is_utf8(self, chip_json_path):
        with open(chip_json_path, "r", encoding="utf-8") as f:
            f.read()


# ---------------------------------------------------------------------------
# Required top-level fields
# ---------------------------------------------------------------------------

class TestChipJsonRequiredFields:
    REQUIRED_KEYS = ["name", "author", "version", "description", "net", "width", "height"]

    @pytest.mark.parametrize("key", REQUIRED_KEYS)
    def test_has_required_key(self, chip_json, key):
        assert key in chip_json, f"Missing required key: {key}"

    def test_name_is_nonempty_string(self, chip_json):
        assert isinstance(chip_json["name"], str) and chip_json["name"]

    def test_author_is_nonempty_string(self, chip_json):
        assert isinstance(chip_json["author"], str) and chip_json["author"]

    def test_version_format(self, chip_json):
        parts = chip_json["version"].split(".")
        assert len(parts) == 3, "version must be semver (MAJOR.MINOR.PATCH)"
        for part in parts:
            assert part.isdigit(), f"version segment '{part}' is not numeric"

    def test_description_is_nonempty_string(self, chip_json):
        assert isinstance(chip_json["description"], str) and chip_json["description"]

    def test_width_is_positive_int(self, chip_json):
        assert isinstance(chip_json["width"], int) and chip_json["width"] > 0

    def test_height_is_positive_int(self, chip_json):
        assert isinstance(chip_json["height"], int) and chip_json["height"] > 0


# ---------------------------------------------------------------------------
# Keywords (optional but present in this chip)
# ---------------------------------------------------------------------------

class TestChipJsonKeywords:
    def test_keywords_is_list(self, chip_json):
        assert isinstance(chip_json.get("keywords", []), list)

    def test_keywords_are_strings(self, chip_json):
        for kw in chip_json.get("keywords", []):
            assert isinstance(kw, str) and kw

    def test_contains_expected_keywords(self, chip_json):
        keywords = [k.lower() for k in chip_json.get("keywords", [])]
        assert "i2c" in keywords
        assert "multiplexer" in keywords


# ---------------------------------------------------------------------------
# Net / pin definitions
# ---------------------------------------------------------------------------

class TestChipJsonPins:
    def test_net_is_list(self, chip_json):
        assert isinstance(chip_json["net"], list)

    def test_net_is_nonempty(self, chip_json):
        assert len(chip_json["net"]) > 0

    def test_each_pin_has_required_fields(self, chip_json):
        for pin in chip_json["net"]:
            assert "name" in pin, f"Pin missing 'name': {pin}"
            assert "x" in pin, f"Pin missing 'x': {pin}"
            assert "y" in pin, f"Pin missing 'y': {pin}"
            assert "side" in pin, f"Pin missing 'side': {pin}"

    def test_pin_names_are_unique(self, chip_json):
        names = [p["name"] for p in chip_json["net"]]
        assert len(names) == len(set(names)), "Duplicate pin names found"

    def test_pin_sides_are_valid(self, chip_json):
        valid_sides = {"left", "right", "top", "bottom"}
        for pin in chip_json["net"]:
            assert pin["side"] in valid_sides, f"Invalid side '{pin['side']}' for pin {pin['name']}"

    def test_pin_coordinates_are_non_negative(self, chip_json):
        for pin in chip_json["net"]:
            assert pin["x"] >= 0, f"Negative x for pin {pin['name']}"
            assert pin["y"] >= 0, f"Negative y for pin {pin['name']}"

    def test_pin_coordinates_within_chip_bounds(self, chip_json):
        w, h = chip_json["width"], chip_json["height"]
        for pin in chip_json["net"]:
            assert 0 <= pin["x"] <= w, f"Pin {pin['name']} x={pin['x']} out of bounds (width={w})"
            assert 0 <= pin["y"] <= h, f"Pin {pin['name']} y={pin['y']} out of bounds (height={h})"


# ---------------------------------------------------------------------------
# TCA9548A-specific pin expectations
# ---------------------------------------------------------------------------

class TestTCA9548APins:
    EXPECTED_CONTROL_PINS = ["GND", "SDA", "SCL", "INT", "A0", "A1", "A2", "RESET", "VCC"]

    @pytest.mark.parametrize("pin_name", EXPECTED_CONTROL_PINS)
    def test_has_control_pin(self, chip_json, pin_name):
        names = [p["name"] for p in chip_json["net"]]
        assert pin_name in names, f"Missing expected control pin: {pin_name}"

    def test_control_pins_on_left_side(self, chip_json):
        control_pins = {p["name"]: p for p in chip_json["net"] if p["side"] == "left"}
        for name in self.EXPECTED_CONTROL_PINS:
            assert name in control_pins, f"Control pin {name} should be on the left side"

    def test_has_channel_pins(self, chip_json):
        channel_pins = [p for p in chip_json["net"] if p["name"].startswith("CH")]
        assert len(channel_pins) > 0, "No channel pins found"

    def test_channel_pins_on_right_side(self, chip_json):
        channel_pins = [p for p in chip_json["net"] if p["name"].startswith("CH")]
        for pin in channel_pins:
            assert pin["side"] == "right", f"Channel pin {pin['name']} should be on the right side"

    def test_each_channel_has_sda_and_scl(self, chip_json):
        channel_pins = [p["name"] for p in chip_json["net"] if p["name"].startswith("CH")]
        channels = set()
        for name in channel_pins:
            ch = name.split("-")[0]
            channels.add(ch)
        for ch in sorted(channels):
            assert f"{ch}-SDA" in channel_pins, f"Missing {ch}-SDA"
            assert f"{ch}-SCL" in channel_pins, f"Missing {ch}-SCL"

    def test_channels_are_sequential(self, chip_json):
        channel_pins = [p["name"] for p in chip_json["net"] if p["name"].startswith("CH")]
        channel_nums = sorted(set(int(n.split("-")[0][2:]) for n in channel_pins))
        expected = list(range(channel_nums[0], channel_nums[-1] + 1))
        assert channel_nums == expected, f"Channel numbers are not sequential: {channel_nums}"

    def test_address_pins_a0_a1_a2_present(self, chip_json):
        names = [p["name"] for p in chip_json["net"]]
        for addr_pin in ["A0", "A1", "A2"]:
            assert addr_pin in names

    def test_left_pins_sorted_by_y(self, chip_json):
        left_pins = [p for p in chip_json["net"] if p["side"] == "left"]
        y_values = [p["y"] for p in left_pins]
        assert y_values == sorted(y_values), "Left-side pins should be sorted by y-coordinate"

    def test_right_pins_sorted_by_y(self, chip_json):
        right_pins = [p for p in chip_json["net"] if p["side"] == "right"]
        y_values = [p["y"] for p in right_pins]
        assert y_values == sorted(y_values), "Right-side pins should be sorted by y-coordinate"

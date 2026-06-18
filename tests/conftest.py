import json
import os
import xml.etree.ElementTree as ET

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def chip_json_path():
    return os.path.join(REPO_ROOT, "chip.json")


@pytest.fixture
def chip_json(chip_json_path):
    with open(chip_json_path, "r") as f:
        return json.load(f)


@pytest.fixture
def svg_path():
    return os.path.join(REPO_ROOT, "wokwi-chip.svg")


@pytest.fixture
def svg_tree(svg_path):
    return ET.parse(svg_path)


@pytest.fixture
def svg_root(svg_tree):
    return svg_tree.getroot()

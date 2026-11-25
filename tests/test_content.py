"""Tests for the content JSON model and the block registry."""
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from studypack import blocks, theme  # noqa: E402

CONTENT_DIR = os.path.join(ROOT, "content")
EXAMPLES = ["ekonomi_susulan.json", "kimia_psas_ganjil.json"]


def load(name):
    with open(os.path.join(CONTENT_DIR, name), encoding="utf-8") as fh:
        return json.load(fh)


@pytest.mark.parametrize("name", EXAMPLES)
def test_example_exists_and_has_blocks(name):
    spec = load(name)
    assert spec["blocks"], "content must not be empty"
    assert spec["meta"]["theme"] in theme.THEMES


@pytest.mark.parametrize("name", EXAMPLES)
def test_every_block_type_is_registered(name):
    spec = load(name)
    for blk in spec["blocks"]:
        # page_break is a flow marker consumed by the renderer, not a
        # drawable block, so it has no entry in the block registry.
        assert blk["type"] == "page_break" or blk["type"] in blocks.REGISTRY, \
            "unknown block type %r in %s" % (blk["type"], name)


@pytest.mark.parametrize("name", EXAMPLES)
def test_no_one_off_blocks(name):
    """Circular-flow diagrams are content, not template blocks."""
    spec = load(name)
    kinds = {blk["type"] for blk in spec["blocks"]}
    assert "diagram" not in kinds


@pytest.mark.parametrize("name", EXAMPLES)
def test_tables_are_well_formed(name):
    spec = load(name)
    for blk in spec["blocks"]:
        if blk["type"] not in ("table", "filltable"):
            continue
        widths = blk["widths"]
        assert len(widths) >= 2
        for row in blk["rows"]:
            assert len(row) == len(widths), \
                "row width mismatch in %s: %r vs %r" % (name, row, widths)
        if blk.get("header"):
            assert len(blk["header"]) == len(widths)


@pytest.mark.parametrize("name", EXAMPLES)
def test_questions_have_number_and_text(name):
    spec = load(name)
    for blk in spec["blocks"]:
        if blk["type"] != "questions":
            continue
        for item in blk["items"]:
            assert item["n"].strip(), "question number missing"
            assert item["q"].strip(), "question text missing"


@pytest.mark.parametrize("name", EXAMPLES)
def test_markup_is_balanced(name):
    spec = load(name)
    for blk in spec["blocks"]:
        for field in ("text", "subtitle", "title"):
            value = blk.get(field)
            if not isinstance(value, str):
                continue
            for tag in ("b", "i"):
                assert value.count("<%s>" % tag) == value.count("</%s>" % tag), \
                    "unbalanced <%s> in %s" % (tag, value)
        # bullet lists and callout items hold plain strings; question items
        # hold dicts with their own markup fields.
        for item in blk.get("items", []):
            if isinstance(item, str):
                assert item.count("<b>") == item.count("</b>")
                assert item.count("<i>") == item.count("</i>")
            else:
                for field in ("q",):
                    value = item.get(field, "")
                    assert value.count("<b>") == value.count("</b>")
                    assert value.count("<i>") == value.count("</i>")
                for opt in item.get("opts", []):
                    assert opt.count("<b>") == opt.count("</b>")
                    assert opt.count("<i>") == opt.count("</i>")


def test_themes_have_distinct_primaries():
    assert theme.THEMES["amber"]["primary"] != theme.THEMES["teal"]["primary"]

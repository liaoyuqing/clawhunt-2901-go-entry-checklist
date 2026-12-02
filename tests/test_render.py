"""The rendered document must stay in sync with the config it is generated from."""

from __future__ import annotations

import re

import render_checklist


def test_markdown_has_one_row_per_item(config):
    markdown = render_checklist.render_markdown(config)
    rows = [l for l in markdown.splitlines() if re.match(r"\| [A-Z]{2,5}-\d{2} \|", l)]
    assert len(rows) == len(config["items"])


def test_every_group_becomes_a_section(config):
    markdown = render_checklist.render_markdown(config)
    for group in config["meta"]["groups"]:
        assert "（" + group["code"] + "，" in markdown


def test_release_rule_is_quoted_verbatim(config):
    markdown = render_checklist.render_markdown(config)
    rule = config["meta"]["release_rule"]
    assert rule["must_rule"] in markdown
    assert rule["formula"] in markdown
    assert rule["classification_rule"] in markdown


def test_evidence_path_appears_next_to_each_item(config):
    markdown = render_checklist.render_markdown(config)
    for item in config["items"]:
        line = next(l for l in markdown.splitlines() if l.startswith("| " + item["id"] + " |"))
        assert item["evidence"]["file"] in line


def test_html_is_well_formed_enough_to_print(config):
    markdown = render_checklist.render_markdown(config)
    doc = render_checklist.md_to_html(markdown, "标题")
    assert doc.startswith("<!doctype html>")
    assert "<style>" in doc
    assert doc.count("<table") == doc.count("</table>")
    assert doc.count("<tr>") == doc.count("</tr>")
    assert "@page" in doc


def test_inline_code_is_escaped(config):
    assert "<code>x</code>" in render_checklist.inline("`x`")
    assert "&lt;script&gt;" in render_checklist.inline("<script>")

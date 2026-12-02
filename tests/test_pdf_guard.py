"""The print step must refuse markup that could execute or reach the network."""

from __future__ import annotations

import build_pdf

import pytest


def _build(html: str) -> None:
    build_pdf.assert_inert(html)


def test_clean_document_is_accepted() -> None:
    _build("<html><head><style>body{color:#000}</style></head><body><p>检查表</p></body></html>")


def test_inline_script_is_refused() -> None:
    with pytest.raises(SystemExit):
        _build("<html><body><script>alert(1)</script></body></html>")


def test_event_handler_attribute_is_refused() -> None:
    with pytest.raises(SystemExit):
        _build('<html><body><p onload="x()">检查表</p></body></html>')


def test_remote_reference_is_refused() -> None:
    with pytest.raises(SystemExit):
        _build('<html><body><img src="https://example.test/a.png"></body></html>')


def test_embedded_object_is_refused() -> None:
    with pytest.raises(SystemExit):
        _build("<html><body><iframe src='x'></iframe></body></html>")

"""The HTTP probe channel must refuse to carry secrets and must stay opt in."""

from __future__ import annotations

import pytest

from transports import HttpTransport, UnsupportedChecker


def test_plain_http_is_refused() -> None:
    with pytest.raises(ValueError):
        HttpTransport("http://trial.example.test")


def test_credentials_in_url_are_refused() -> None:
    with pytest.raises(ValueError):
        HttpTransport("https://user:secret@trial.example.test")


def test_https_without_credentials_is_accepted() -> None:
    transport = HttpTransport("https://trial.example.test")
    assert transport.base_url == "https://trial.example.test"
    assert transport.name == "http"


def test_business_data_checkers_are_refused_by_the_probe() -> None:
    transport = HttpTransport("https://trial.example.test")
    with pytest.raises(UnsupportedChecker):
        transport.observe("ACC-03", "metric_compare", {"metric": "super_admin_count"})

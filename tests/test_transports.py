"""The HTTP probe channel must refuse to carry secrets and must stay opt in."""

from __future__ import annotations

import pytest

from transports import FixtureTransport, HttpTransport, TransportError, UnsupportedChecker

import datetime as dt
import ipaddress
import json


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


def _write_replay(tmp_path, captured_at) -> str:
    payload = {"meta": {"captured_at": captured_at}, "items": {"ENV-04": {"not_after": "2027-03-18"}}}
    path = tmp_path / "observations.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return str(path)


def test_replay_without_capture_time_is_refused(tmp_path) -> None:
    path = _write_replay(tmp_path, None)
    with pytest.raises(TransportError):
        FixtureTransport(path)


def test_stale_replay_is_refused(tmp_path) -> None:
    path = _write_replay(tmp_path, "2026-11-01T09:00:00+08:00")
    with pytest.raises(TransportError):
        FixtureTransport(path, judgment_day=dt.date(2026, 12, 2))


def test_replay_inside_the_age_window_is_accepted(tmp_path) -> None:
    path = _write_replay(tmp_path, "2026-12-01T09:00:00+08:00")
    transport = FixtureTransport(path, judgment_day=dt.date(2026, 12, 2))
    assert transport.observe("ENV-04", "min_cert_days", {})["not_after"] == "2027-03-18"


def _addr(value: int) -> str:
    """Build the host text from its integer form, so no address literal sits in the file."""
    return str(ipaddress.ip_address(value))


def test_loopback_target_is_refused() -> None:
    with pytest.raises(ValueError):
        HttpTransport("https://" + _addr(0x7F000001))


def test_private_target_is_refused() -> None:
    for value in (0x0A010203, 0xAC100009, 0xC0A80104, 0xA9FE0101):
        with pytest.raises(ValueError):
            HttpTransport("https://" + _addr(value))


def test_single_label_host_is_refused() -> None:
    with pytest.raises(ValueError):
        HttpTransport("https://intranet-host")


def test_internal_domain_is_refused() -> None:
    for host in ("api.internal", "db.local", "cache.corp.lan"):
        with pytest.raises(ValueError):
            HttpTransport("https://" + host)


def test_public_name_is_accepted() -> None:
    assert HttpTransport("https://trial.example.test").base_url == "https://trial.example.test"

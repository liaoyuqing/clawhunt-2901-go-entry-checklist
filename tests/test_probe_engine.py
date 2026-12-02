"""Probe engine: every checker must separate a good observation from a bad one."""

from __future__ import annotations

import datetime as dt

import pytest

import probe_engine

DAY = dt.date(2026, 12, 2)


def run(checker_name: str, params: dict, raw: dict) -> dict:
    item = {"id": "TEST-01", "check": {"checker": checker_name, "params": params}}
    return probe_engine.evaluate_item(item, raw, DAY)


def test_pair_compare_detects_shared_instance():
    shared = {"database_instance": "pg-1", "cache_instance": "rc-1", "object_bucket": "b-1"}
    params = {"keys": ["database_instance", "cache_instance", "object_bucket"]}
    ok = run("pair_compare", params, {"left": shared, "right": dict(shared, database_instance="pg-2")})
    assert ok["verdict"] == "fail"
    assert "cache_instance" in ok["measured"]
    good = run("pair_compare", params, {"left": shared,
                                       "right": {"database_instance": "pg-2", "cache_instance": "rc-2",
                                                 "object_bucket": "b-2"}})
    assert good["verdict"] == "pass"


def test_status_in_accepts_only_listed_codes():
    params = {"path": "/admin", "expect": [403, 404]}
    assert run("status_in", params, {"status": 403})["verdict"] == "pass"
    assert run("status_in", params, {"status": 200})["verdict"] == "fail"


def test_tls_chain_rejects_plain_hop():
    params = {"max_hops": 3}
    mixed = {"hops": [{"scheme": "http", "status": 301}, {"scheme": "https", "status": 200}]}
    assert run("tls_chain", params, mixed)["verdict"] == "fail"
    clean = {"hops": [{"scheme": "https", "status": 200}]}
    assert run("tls_chain", params, clean)["verdict"] == "pass"


def test_tls_chain_rejects_long_chain():
    params = {"max_hops": 3}
    long_chain = {"hops": [{"scheme": "https", "status": 302} for _ in range(5)]
                  + [{"scheme": "https", "status": 200}]}
    assert run("tls_chain", params, long_chain)["verdict"] == "fail"


@pytest.mark.parametrize("not_after,expected", [("2027-03-18", "pass"), ("2026-12-31", "fail"),
                                                ("2027-01-31", "pass"), ("2027-01-30", "fail")])
def test_min_cert_days_boundary(not_after, expected):
    result = run("min_cert_days", {"min_days": 60}, {"domain": "d", "not_after": not_after})
    assert result["verdict"] == expected, result["measured"]


def test_min_cert_days_reports_the_judgment_day():
    result = run("min_cert_days", {"min_days": 60}, {"domain": "d", "not_after": "2027-03-18"})
    assert "106 天" in result["measured"]


def test_env_audit_counts_every_bucket():
    params = {"keys": ["missing", "empty", "default_like"]}
    clean = {"missing": [], "empty": [], "default_like": [], "total_keys": 20}
    assert run("env_audit", params, clean)["verdict"] == "pass"
    dirty = {"missing": ["A"], "empty": [], "default_like": [], "total_keys": 20}
    assert run("env_audit", params, dirty)["verdict"] == "fail"
    assert "missing" in run("env_audit", params, dirty)["measured"]


def test_ports_closed_fails_when_any_port_answers():
    params = {"ports": ["5432", "6379"]}
    assert run("ports_closed", params, {"ports": {"5432": {"reachable": False},
                                                  "6379": {"reachable": False}}})["verdict"] == "pass"
    assert run("ports_closed", params, {"ports": {"5432": {"reachable": True},
                                                  "6379": {"reachable": False}}})["verdict"] == "fail"


def test_sample_defect_zero_uses_sample_size_from_observation():
    result = run("sample_defect_zero", {"sample_size": 10, "metric": "x"},
                 {"sample_size": 8, "defects": []})
    assert result["verdict"] == "pass"
    assert "抽样 8 条" in result["measured"]
    failed = run("sample_defect_zero", {"sample_size": 10, "metric": "x"},
                 {"sample_size": 10, "defects": [{"id": "row-3"}]})
    assert failed["verdict"] == "fail"
    assert failed["detail"]["first_defect"] == {"id": "row-3"}


def test_metrics_zero_requires_all_metrics():
    params = {"metrics": ["a", "b"]}
    assert run("metrics_zero", params, {"metrics": {"a": 0, "b": 0}})["verdict"] == "pass"
    assert run("metrics_zero", params, {"metrics": {"a": 0, "b": 2}})["verdict"] == "fail"
    with pytest.raises(KeyError):
        run("metrics_zero", params, {"metrics": {"a": 0}})


def test_metric_compare_honours_operator():
    assert run("metric_compare", {"metric": "m", "op": "<=", "value": 2}, {"value": 2})["verdict"] == "pass"
    assert run("metric_compare", {"metric": "m", "op": "<=", "value": 2}, {"value": 3})["verdict"] == "fail"
    assert run("metric_compare", {"metric": "m", "op": "==", "value": 0}, {"value": 0})["verdict"] == "pass"


def test_scenario_pass_lists_the_first_failed_assertion():
    raw = {"scenario": "login", "assertions": [{"name": "a", "ok": True},
                                                {"name": "b", "ok": False}]}
    result = run("scenario_pass", {"scenario": "login"}, raw)
    assert result["verdict"] == "fail"
    assert result["detail"]["first_failed"]["name"] == "b"
    assert "失败 1 条" in result["measured"]


def test_rate_at_least_keeps_denominator():
    result = run("rate_at_least", {"metric": "pass_rate", "min": 0.8},
                 {"rate": 0.7, "matched": 7, "total": 10})
    assert result["verdict"] == "fail"
    assert "7/10" in result["measured"]
    assert run("rate_at_least", {"metric": "pass_rate", "min": 0.8},
               {"rate": 0.8, "matched": 8, "total": 10})["verdict"] == "pass"


def test_item_without_checker_is_rejected():
    with pytest.raises(probe_engine.ProbeError):
        probe_engine.evaluate_item({"id": "X-01"}, {"anything": 1}, DAY)


def test_unknown_checker_is_rejected():
    item = {"id": "X-01", "check": {"checker": "not_implemented", "params": {}}}
    with pytest.raises(probe_engine.ProbeError):
        probe_engine.evaluate_item(item, {}, DAY)


def test_evaluate_all_covers_every_measurable_item(config, observations):
    results = probe_engine.evaluate_all(config, observations, DAY)
    expected = sum(1 for i in config["items"] if "check" in i)
    assert len(results) == expected
    assert {r["item_id"] for r in results} == {i["id"] for i in config["items"] if "check" in i}


def test_evaluate_all_refuses_missing_observation(config):
    with pytest.raises(probe_engine.ProbeError):
        probe_engine.evaluate_all(config, {"items": {}}, DAY)

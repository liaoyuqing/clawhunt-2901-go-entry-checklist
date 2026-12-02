"""Negative control for the whole pipeline: a broken environment must turn the checklist red.

If the same probes pass on a clean dataset and on a deliberately broken one, the checklist is
measuring nothing. These tests pin both directions.
"""

from __future__ import annotations

import datetime as dt

import pytest

import iam_stub
import probe_engine
from stub_transport import StubTransport

DAY = dt.date(2026, 12, 2)
ACCOUNT_ITEMS = ["ACC-01", "ACC-02", "ACC-03", "ACC-04", "ACC-05", "ACC-06", "ACC-07", "ACC-08"]
TRAIN_ITEMS = ["TRAIN-02", "TRAIN-04"]


def verdicts(config, dataset) -> dict[str, str]:
    transport = StubTransport(dataset)
    result: dict[str, str] = {}
    for item in config["items"]:
        if "check" not in item:
            continue
        try:
            raw = transport.observe(item["id"], item["check"]["checker"],
                                    item["check"].get("params", {}))
        except Exception:
            continue
        result[item["id"]] = probe_engine.evaluate_item(item, raw, DAY)["verdict"]
    return result


def test_clean_dataset_passes_every_stub_item(config):
    result = verdicts(config, iam_stub.CLEAN)
    failing = {k: v for k, v in result.items() if v == "fail"}
    assert failing == {}
    assert set(result) == set(ACCOUNT_ITEMS + TRAIN_ITEMS)


def test_dirty_dataset_fails_the_account_and_training_items(config):
    result = verdicts(config, iam_stub.DIRTY)
    assert result["ACC-03"] == "fail"
    assert result["ACC-04"] == "fail"
    assert result["ACC-06"] == "fail"
    assert result["ACC-01"] == "fail"
    assert result["ACC-07"] == "fail"
    assert result["ACC-08"] == "fail"
    assert result["TRAIN-02"] == "fail"
    assert result["TRAIN-04"] == "fail"


def test_scope_check_is_not_a_permission_check(config):
    """ACC-05 must fail for the right reason: the caller may read, but not this org."""
    transport = StubTransport(iam_stub.CLEAN)
    raw = transport.observe("ACC-05", "scenario_pass", {})
    cross = raw["assertions"][0]
    same = raw["assertions"][1]
    assert cross["reason"] == "out_of_scope"
    assert same["reason"] == "in_scope"


def test_dirty_dataset_changes_the_verdict_not_just_the_number(config):
    clean = verdicts(config, iam_stub.CLEAN)
    dirty = verdicts(config, iam_stub.DIRTY)
    changed = [k for k in clean if clean[k] != dirty[k]]
    assert len(changed) >= 8, changed


def test_sampling_is_reproducible(config):
    first = StubTransport(iam_stub.CLEAN).observe("ACC-01", "sample_defect_zero", {"sample_size": 10})
    second = StubTransport(iam_stub.CLEAN).observe("ACC-01", "sample_defect_zero", {"sample_size": 10})
    assert first == second


def test_sampling_returns_the_requested_size_when_population_allows(config):
    transport = StubTransport(iam_stub.CLEAN)
    for size in (5, 8, 10):
        raw = transport.observe("ACC-01", "sample_defect_zero", {"sample_size": size})
        assert raw["sample_size"] == size


def test_stub_refuses_items_outside_its_domain():
    from transports import UnsupportedChecker
    with pytest.raises(UnsupportedChecker):
        StubTransport(iam_stub.CLEAN).observe("ENV-04", "min_cert_days", {"min_days": 60})


def test_unknown_token_is_rejected():
    with pytest.raises(KeyError):
        iam_stub.resolve_scope("tok-not-issued")


def test_both_datasets_come_from_the_same_builder():
    """Clean and dirty are one constructor with different input, not two implementations."""
    assert iam_stub.CLEAN == iam_stub.build_dataset(dirty=False)
    assert iam_stub.DIRTY == iam_stub.build_dataset(dirty=True)
    assert [sorted(a) for a in iam_stub.CLEAN.accounts[:3]] == \
           [sorted(a) for a in iam_stub.DIRTY.accounts[:3]]


def test_dirty_dataset_differs_only_in_data_not_in_checkers(config):
    """Same item ids, same checkers, same params: only the served rows change."""
    clean_ids = sorted(r for r in verdicts(config, iam_stub.CLEAN))
    dirty_ids = sorted(r for r in verdicts(config, iam_stub.DIRTY))
    assert clean_ids == dirty_ids


def test_session_credential_cannot_be_replayed():
    used: set[str] = set()
    first = iam_stub.verify_session("cred-abc-123456", used)
    second = iam_stub.verify_session("cred-abc-123456", used)
    assert first["ok"] is True and first["reused"] is False
    assert second["ok"] is False and second["reused"] is True

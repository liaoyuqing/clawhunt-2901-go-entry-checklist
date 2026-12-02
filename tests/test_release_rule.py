"""Release gate: the document promises a threshold, these tests pin that behaviour."""

from __future__ import annotations

import datetime as dt

import pytest

import release_rule

DAY = dt.date(2026, 12, 2)
DEMO = __import__("pathlib").Path(__file__).resolve().parent.parent / "demo"


def _records(config, rule, fails: list[str], with_remediation: bool = True) -> dict:
    """Every item starts as a pass with its declared evidence file, which the demo run wrote."""
    records = {}
    for item in config["items"]:
        records[item["id"]] = {"verdict": "pass",
                               "evidence": [str(DEMO / item["evidence"]["file"])],
                               "measured": "unit"}
    for item_id in fails:
        entry = {"verdict": "fail", "evidence": []}
        if with_remediation:
            entry["remediation"] = {"plan": "补做", "owner": "示例", "due": "2026-12-02"}
        records[item_id] = entry
    return records


def _should(config) -> list[str]:
    return [i["id"] for i in config["items"] if not i["must"]]


def _must(config) -> list[str]:
    return [i["id"] for i in config["items"] if i["must"]]


def decide(config, root, records, release_day=DAY) -> dict:
    return release_rule.decide(config["items"], records, {}, root, release_day,
                               config["meta"]["release_rule"])


def test_all_pass_is_releasable(config, root):
    decision = decide(config, root, _records(config, None, []))
    assert decision["releasable"] is True
    assert decision["blockers"] == []
    assert decision["counts"]["must_fail"] == 0


def test_should_failures_up_to_threshold_are_releasable(config, root):
    threshold = config["meta"]["release_rule"]["should_threshold"]
    fails = _should(config)[:threshold]
    decision = decide(config, root, _records(config, None, fails))
    assert decision["releasable"] is True, decision["blockers"]
    assert decision["counts"]["should_fail"] == threshold


def test_one_more_should_failure_blocks(config, root):
    threshold = config["meta"]["release_rule"]["should_threshold"]
    fails = _should(config)[:threshold + 1]
    decision = decide(config, root, _records(config, None, fails))
    assert decision["releasable"] is False
    assert any("超过阈值" in b for b in decision["blockers"])


def test_single_must_failure_blocks_even_with_no_should_failure(config, root):
    decision = decide(config, root, _records(config, None, _must(config)[:1]))
    assert decision["releasable"] is False
    assert any("必须项不通过" in b for b in decision["blockers"])


def test_should_failure_without_plan_blocks(config, root):
    decision = decide(config, root, _records(config, None, [_should(config)[0]],
                                             with_remediation=False))
    assert decision["releasable"] is False
    assert any("缺少补救计划" in b for b in decision["blockers"])


def test_remediation_due_after_release_day_blocks(config, root):
    records = _records(config, None, [_should(config)[0]])
    records[_should(config)[0]]["remediation"]["due"] = "2026-12-20"
    decision = decide(config, root, records)
    assert decision["releasable"] is False
    assert any("晚于计划放行日" in b for b in decision["blockers"])


def test_remediation_due_on_release_day_is_accepted(config, root):
    records = _records(config, None, [_should(config)[0]])
    records[_should(config)[0]]["remediation"]["due"] = DAY.isoformat()
    assert decide(config, root, records)["releasable"] is True


def test_recorded_pass_without_evidence_is_downgraded(config, root):
    records = _records(config, None, [])
    victim = config["items"][0]["id"]
    records[victim]["evidence"] = []
    decision = decide(config, root, records)
    row = next(r for r in decision["rows"] if r["id"] == victim)
    assert row["verdict"] == "fail"
    assert row["source"] == "evidence_gate"
    assert decision["releasable"] is False


def test_missing_evidence_file_is_downgraded(config, root):
    records = _records(config, None, [])
    victim = config["items"][0]["id"]
    records[victim]["evidence"] = ["docs/checks/does-not-exist.log"]
    decision = decide(config, root, records)
    row = next(r for r in decision["rows"] if r["id"] == victim)
    assert row["verdict"] == "fail"
    assert any("证据文件不存在" in reason for reason in row["reasons"])


def test_unrecorded_item_is_pending_and_blocks(config, root):
    records = _records(config, None, [])
    victim = config["items"][-1]["id"]
    records.pop(victim)
    decision = decide(config, root, records)
    assert decision["counts"]["pending"] == 1
    assert decision["releasable"] is False


def test_probe_result_is_used_when_no_manual_record(config, root):
    victim = config["items"][0]["id"]
    records = _records(config, None, [])
    records.pop(victim)
    decision = release_rule.decide(config["items"], records,
                                   {victim: {"verdict": "fail", "measured": "probe says no"}},
                                   root, DAY, config["meta"]["release_rule"])
    row = next(r for r in decision["rows"] if r["id"] == victim)
    assert row["verdict"] == "fail"
    assert row["source"] == "probe"


def test_group_counts_add_up(config, root):
    decision = decide(config, root, _records(config, None, []))
    total = sum(b["total"] for b in decision["groups"].values())
    assert total == len(config["items"])
    assert set(decision["groups"]) == {i["group"] for i in config["items"]}


def test_markdown_render_has_one_row_per_item(config, root):
    decision = decide(config, root, _records(config, None, []))
    rendered = release_rule.render_markdown(decision)
    lines = rendered.splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("| 项 | 组 |"))
    rows = lines[start + 2:]
    rows = [l for l in rows if l.startswith("| ")]
    assert len(rows) == len(config["items"])


def test_gates_report_must_blocker_separately(config, root):
    victim = _must(config)[0]
    decision = decide(config, root, _records(config, None, [victim]))
    gates = decision["gates"]
    assert gates["must_gate"] is False
    assert gates["must_fail_count"] == 1
    assert gates["must_total"] == len(_must(config))
    assert gates["should_gate"] is True
    assert decision["releasable"] is False
    rendered = release_rule.render_markdown(decision)
    assert "总体放行：否" in rendered
    assert "| 必须项 |" in rendered


def test_gates_report_should_threshold_breach(config, root):
    threshold = config["meta"]["release_rule"]["should_threshold"]
    fails = _should(config)[:threshold + 1]
    decision = decide(config, root, _records(config, None, fails))
    gates = decision["gates"]
    assert gates["must_gate"] is True
    assert gates["should_gate"] is False
    assert gates["should_total"] == len(_should(config))
    assert gates["pending_gate"] is True
    assert decision["releasable"] is False


def test_render_escapes_pipe_characters(config, root):
    records = _records(config, None, [])
    victim = config["items"][0]["id"]
    records[victim]["measured"] = "a|b"
    decision = decide(config, root, records)
    row = next(r for r in decision["rows"] if r["id"] == victim)
    assert "|" not in row["measured"] or release_rule.render_markdown(decision).count("||") == 0

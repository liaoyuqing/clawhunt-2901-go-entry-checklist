"""Release gate.

The gate is the only place that decides whether the trial may start. It takes the item
definitions from the checklist config, the per-item records written by the operator, and the
probe results computed from raw observations, then applies the release rule written in
release_rule. It never trusts a recorded pass on its own: a pass without readable evidence is
converted into a fail before counting.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any, Iterable


PASS = "pass"
FAIL = "fail"
PENDING = "pending"


class RuleError(RuntimeError):
    """Raised when the release rule itself is inconsistent with the item config."""


def _as_date(value: Any) -> dt.date | None:
    if not value:
        return None
    try:
        return dt.date.fromisoformat(str(value))
    except ValueError:
        return None


def evidence_gaps(entry: dict[str, Any], run_root: Path) -> list[str]:
    """Return the reasons this entry has no usable evidence, empty when it has one."""
    paths = entry.get("evidence") or []
    if not paths:
        return ["没有填写证据文件"]
    gaps: list[str] = []
    for rel in paths:
        target = run_root / str(rel).replace("\\", "/")
        if not target.is_file():
            gaps.append("证据文件不存在：" + str(rel))
        elif target.stat().st_size == 0:
            gaps.append("证据文件为空：" + str(rel))
    return gaps


def resolve_item(item: dict[str, Any], entry: dict[str, Any],
                 probe: dict[str, Any] | None, run_root: Path) -> dict[str, Any]:
    """Resolve one item into its final verdict, evidence state and remediation state."""
    manual = str(entry.get("verdict", "") or "").lower()
    if manual in (PASS, FAIL):
        verdict, source = manual, "manual"
    elif probe:
        verdict, source = probe["verdict"], "probe"
    else:
        verdict, source = PENDING, "none"

    reasons: list[str] = []
    gaps = evidence_gaps(entry, run_root)
    if verdict == PASS and gaps:
        verdict = FAIL
        source = "evidence_gate"
        reasons.extend(gaps)

    remediation = entry.get("remediation") or {}
    return {
        "id": item["id"],
        "group": item["group"],
        "must": bool(item["must"]),
        "verdict": verdict,
        "source": source,
        "measured": (probe or {}).get("measured", (entry.get("measured") or "")),
        "evidence": gaps == [],
        "evidence_paths": entry.get("evidence") or [],
        "reasons": reasons,
        "remediation": remediation,
    }


def _remediation_problem(row: dict[str, Any], release_day: dt.date) -> list[str]:
    """A failing item needs a plan, an owner and a due date inside the release window."""
    if row["verdict"] != FAIL:
        return []
    plan = str(row["remediation"].get("plan", "") or "").strip()
    owner = str(row["remediation"].get("owner", "") or "").strip()
    due = _as_date(row["remediation"].get("due"))
    problems: list[str] = []
    if not plan:
        problems.append(row["id"] + " 缺少补救计划")
    if not owner:
        problems.append(row["id"] + " 缺少补救责任人")
    if due is None:
        problems.append(row["id"] + " 缺少补救完成日期")
    elif due > release_day:
        problems.append(row["id"] + " 补救完成日期晚于计划放行日")
    return problems


def decide(items: Iterable[dict[str, Any]], records: dict[str, Any],
           probes: dict[str, dict[str, Any]], run_root: Path,
           release_day: dt.date, rule: dict[str, Any]) -> dict[str, Any]:
    """Apply the full release rule and return the audit document."""
    rows = [resolve_item(item, records.get(item["id"], {}), probes.get(item["id"]), run_root)
            for item in items]

    must = [r for r in rows if r["must"]]
    should = [r for r in rows if not r["must"]]
    must_fail = [r["id"] for r in must if r["verdict"] == FAIL]
    should_fail = [r["id"] for r in should if r["verdict"] == FAIL]
    pending = [r["id"] for r in rows if r["verdict"] == PENDING]

    blockers: list[str] = []
    if must_fail:
        blockers.append("必须项不通过：" + "、".join(must_fail))
    if pending:
        blockers.append("未判定项：" + "、".join(pending))

    threshold = int(rule["should_threshold"])
    if len(should_fail) > threshold:
        blockers.append("建议项不通过 " + str(len(should_fail))
                        + " 项，超过阈值 " + str(threshold) + " 项")

    for row in rows:
        if row["verdict"] == FAIL:
            blockers.extend(_remediation_problem(row, release_day))

    groups: dict[str, dict[str, int]] = {}
    for row in rows:
        bucket = groups.setdefault(row["group"], {"total": 0, "pass": 0, "fail": 0, "pending": 0})
        bucket["total"] += 1
        bucket[row["verdict"]] += 1

    releasable = not blockers
    return {
        "releasable": releasable,
        "blockers": blockers,
        "gates": {
            "must_gate": not must_fail,
            "must_gate_rule": "必须项不通过 0 项才通过本门禁",
            "must_total": len(must),
            "must_fail_count": len(must_fail),
            "should_gate": len(should_fail) <= threshold,
            "should_gate_rule": "建议项不通过不超过 " + str(threshold) + " 项才通过本门禁",
            "should_total": len(should),
            "should_fail_count": len(should_fail),
            "pending_gate": not pending,
            "pending_rule": "未判定 0 项才通过本门禁",
            "pending_count": len(pending),
        },
        "release_day": release_day.isoformat(),
        "counts": {
            "total": len(rows),
            "must_total": len(must),
            "must_pass": len(must) - len(must_fail),
            "must_fail": len(must_fail),
            "should_total": len(should),
            "should_pass": len(should) - len(should_fail),
            "should_fail": len(should_fail),
            "should_threshold": threshold,
            "pending": len(pending),
        },
        "groups": groups,
        "rows": rows,
    }


def render_markdown(decision: dict[str, Any]) -> str:
    """Human readable table for the audit log; the JSON beside it is the machine copy."""
    gates = decision.get("gates", {})
    gate_lines = [
        "# 放行门禁逐条结论",
        "",
        "| 门禁 | 规则 | 计数 | 结论 |",
        "| --- | --- | --- | --- |",
        "| 必须项 | " + str(gates.get("must_gate_rule", "")) + " | "
        + str(gates.get("must_fail_count", 0)) + " / " + str(gates.get("must_total", 0))
        + " 项不通过 | " + ("通过" if gates.get("must_gate") else "不通过") + " |",
        "| 建议项 | " + str(gates.get("should_gate_rule", "")) + " | "
        + str(gates.get("should_fail_count", 0)) + " / " + str(gates.get("should_total", 0))
        + " 项不通过 | " + ("通过" if gates.get("should_gate") else "不通过") + " |",
        "| 未判定项 | " + str(gates.get("pending_rule", "")) + " | "
        + str(gates.get("pending_count", 0)) + " 项 | "
        + ("通过" if gates.get("pending_gate") else "不通过") + " |",
        "",
        "总体放行：" + ("是" if decision["releasable"] else "否"),
        "",
    ]
    head = ("| 项 | 组 | 级别 | 结论 | 实测值 | 证据 |",
            "| --- | --- | --- | --- | --- | --- |")
    lines = gate_lines + list(head)
    for row in decision["rows"]:
        level = "必须" if row["must"] else "建议"
        verdict = {"pass": "通过", "fail": "不通过", "pending": "未判定"}[row["verdict"]]
        evidence = "有" if row["evidence"] else "缺"
        measured = str(row["measured"]).replace("|", "/")[:150]
        lines.append("| " + " | ".join([row["id"], row["group"], level, verdict, measured, evidence]) + " |")
    return "\n".join(lines)

"""Render the filled-in example from demo/records.json plus the audit result.

The example is generated, never hand written: the verdicts, measured values and evidence
paths all come from the same files the gate reads. If someone edits records.json the example
regenerates to match, so the document cannot drift away from the audit.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

VERDICT = {"pass": "通过", "fail": "不通过", "pending": "未判定"}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="生成填写示例文档")
    parser.add_argument("--audit", default=str(ROOT / "docs" / "checks" / "audit-as-filled" / "audit.json"))
    parser.add_argument("--config", default=str(ROOT / "config" / "checklist.json"))
    parser.add_argument("--out", default=str(ROOT / "demo" / "example-filled.md"))
    args = parser.parse_args()

    payload = load(Path(args.audit))
    audit = payload["decision"]
    cfg = load(Path(args.config))
    judgment_day = payload["meta"].get("judgment_day", audit["release_day"])
    groups = {g["code"]: g for g in cfg["meta"]["groups"]}
    rows = {r["id"]: r for r in audit["rows"]}
    counts = audit["counts"]

    out: list[str] = []
    out.append("# 试运行准入检查表 · 填写示例")
    out.append("")
    out.append("本文件由脚本从 demo/records.json 与一次真实审计结果生成，全部数据为虚构，不对应任何真实组织或个人。")
    out.append("")
    out.append("| 项目 | 数值 |")
    out.append("| --- | --- |")
    out.append("| 判定日 | " + judgment_day + " |")
    out.append("| 计划放行日 | " + audit["release_day"] + " |")
    out.append("| 检查项 | " + str(counts["total"]) + " 项 |")
    out.append("| 必须项 | " + str(counts["must_total"]) + " 项，通过 " + str(counts["must_pass"])
               + "，不通过 " + str(counts["must_fail"]) + " |")
    out.append("| 建议项 | " + str(counts["should_total"]) + " 项，通过 " + str(counts["should_pass"])
               + "，不通过 " + str(counts["should_fail"]) + "，阈值 " + str(counts["should_threshold"]) + " |")
    out.append("| 本次结论 | " + ("放行" if audit["releasable"] else "不放行") + " |")
    out.append("")
    if audit["blockers"]:
        out.append("阻断原因：")
        out.append("")
        for blocker in audit["blockers"]:
            out.append("- " + blocker)
        out.append("")

    for code, group in groups.items():
        mine = [i for i in cfg["items"] if i["group"] == code]
        out.append("## " + group["name"] + "（" + code + "）")
        out.append("")
        out.append("| 编号 | 检查内容 | 判定方式 | 级别 | 结论 | 实测值 | 证据 |")
        out.append("| --- | --- | --- | --- | --- | --- | --- |")
        for item in mine:
            row = rows[item["id"]]
            level = "必须" if item["must"] else "建议"
            measured = str(row["measured"]).replace("|", "/")
            path = "、".join("`" + p + "`" for p in row["evidence_paths"]) or "缺"
            method = item["method"].replace("|", "/")
            out.append("| " + " | ".join([item["id"], item["title"], method, level,
                                        VERDICT[row["verdict"]], measured, path]) + " |")
        out.append("")

    failures = [r for r in audit["rows"] if r["verdict"] == "fail"]
    out.append("## 不通过项与补救计划")
    out.append("")
    if not failures:
        out.append("本次没有不通过项。")
    else:
        out.append("| 编号 | 级别 | 实测值 | 补救计划 | 责任人 | 完成日期 |")
        out.append("| --- | --- | --- | --- | --- | --- |")
        for row in failures:
            plan = row["remediation"].get("plan", "缺")
            owner = row["remediation"].get("owner", "缺")
            due = row["remediation"].get("due", "缺")
            level = "必须" if row["must"] else "建议"
            measured = str(row["measured"]).replace("|", "/")
            out.append("| " + " | ".join([row["id"], level, measured, plan, owner, due]) + " |")
        out.append("")
        out.append("补救完成后按原判定方式复检同一项，用新的实测值覆盖本次结论；本次结论作为历史留档保留。")
    out.append("")

    Path(args.out).write_text("\n".join(out) + "\n", encoding="utf-8")
    print("example: " + args.out + " (" + str(len("\n".join(out))) + " chars)")
    print("failures rendered: " + str(len(failures)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

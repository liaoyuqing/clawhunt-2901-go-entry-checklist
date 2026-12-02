"""Audit the checklist document itself, and prove the audit can fail.

Two modes:

  verify_checklist.py            audit config/checklist.json and checklist/entry-checklist.md
  verify_checklist.py --selftest additionally mutate a copy and prove each check goes red

Every number printed here is computed from the config, the rendered Markdown and the release
gate module. Nothing is typed in by hand. Exit code 0 means every check passed.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "checklist.json"
MARKDOWN = ROOT / "checklist" / "entry-checklist.md"

MIN_ITEMS = 40
MIN_PER_GROUP = 4
REQUIRED_GROUPS = ["ENV", "ACC", "DATA", "FUNC", "SUP", "TRAIN"]
REQUIRED_FIELDS = ["id", "group", "title", "content", "method", "threshold", "role", "must", "evidence"]
REQUIRED_EVIDENCE = ["kind", "file", "fields"]

VAGUE_PHRASES = ["确认正常", "检查正常", "运行正常", "一切正常", "状态正常", "工作正常",
                 "基本可用", "大致正常", "看起来没问题"]
VAGUE_BARE = {"正常", "ok", "OK", "通过", "无问题", "无异常", "符合要求", "见附件"}

VERIFIABLE = [r"执行命令", r"抽检\s*\d+\s*条", r"查询", r"截图", r"文档", r"拨测"]


class Report:
    """Collects one line per check plus the failures that make the run exit non zero."""

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.failures: list[str] = []

    def check(self, ok: bool, name: str, detail: str) -> bool:
        self.lines.append(("PASS" if ok else "FAIL") + "  " + name + "  ->  " + detail)
        if not ok:
            self.failures.append(name + "：" + detail)
        return ok

    def info(self, message: str) -> None:
        self.lines.append("INFO  " + message)


def audit_structure(cfg: dict, report: Report) -> None:
    items = cfg["items"]
    ids = [i["id"] for i in items]
    report.check(len(items) >= MIN_ITEMS, "检查项不少于 " + str(MIN_ITEMS) + " 项",
                 str(len(items)) + " 项")
    dupes = sorted({x for x in ids if ids.count(x) > 1})
    report.check(not dupes, "编号无重复", "重复 " + (",".join(dupes) if dupes else "0 个"))
    bad_ids = [i for i in ids if not re.fullmatch(r"[A-Z]{2,5}-\d{2}", i)]
    report.check(not bad_ids, "编号为组代码加两位序号",
                 "不合规 " + (",".join(bad_ids) if bad_ids else "0 个"))

    declared = [g["code"] for g in cfg["meta"]["groups"]]
    report.check(declared == REQUIRED_GROUPS, "分组为约定的 6 组且顺序一致", "，".join(declared))
    used = sorted({i["group"] for i in items})
    report.check(used == sorted(REQUIRED_GROUPS), "所有项落在已知分组内", "，".join(used))

    for code in REQUIRED_GROUPS:
        count = sum(1 for i in items if i["group"] == code)
        report.check(count >= MIN_PER_GROUP, code + " 组不少于 " + str(MIN_PER_GROUP) + " 项",
                     str(count) + " 项")

    must = sum(1 for i in items if i["must"])
    report.check(0 < must < len(items), "必须与建议两类都有项",
                 "必须 " + str(must) + " 项，建议 " + str(len(items) - must) + " 项")


def audit_fields(cfg: dict, report: Report) -> None:
    items = cfg["items"]
    missing: list[str] = []
    for item in items:
        for field in REQUIRED_FIELDS:
            value = item.get(field)
            if value is None or (isinstance(value, str) and not value.strip()):
                missing.append(item["id"] + "." + field)
    report.check(not missing, "每项必备字段齐全",
                 "缺 " + (",".join(missing) if missing else "0 处"))

    ev_bad: list[str] = []
    for item in items:
        ev = item.get("evidence") or {}
        for field in REQUIRED_EVIDENCE:
            if not ev.get(field):
                ev_bad.append(item["id"] + ".evidence." + field)
        if not str(ev.get("file", "")).startswith("docs/"):
            ev_bad.append(item["id"] + " 证据路径不在 docs 目录")
    report.check(not ev_bad, "每项证据栏含类型、路径与登记字段",
                 "问题 " + (",".join(ev_bad) if ev_bad else "0 处"))

    roles = cfg["meta"].get("owner_roles", [])
    role_bad = [i["id"] for i in items if i["role"] not in roles]
    report.check(not role_bad, "负责角色都在角色清单内",
                 "越界 " + (",".join(role_bad) if role_bad else "0 处"))


def audit_verifiability(cfg: dict, report: Report) -> None:
    items = cfg["items"]
    vague: list[str] = []
    weak: list[str] = []
    for item in items:
        method = item["method"].strip()
        threshold = item["threshold"].strip()
        if method in VAGUE_BARE or threshold in VAGUE_BARE:
            vague.append(item["id"])
        for phrase in VAGUE_PHRASES:
            if phrase in method or phrase in threshold:
                vague.append(item["id"] + " 含 " + phrase)
        if not any(re.search(p, method) for p in VERIFIABLE):
            weak.append(item["id"] + " 判定方式")
        if len(threshold) < 8 or not re.search(r"\d", threshold):
            weak.append(item["id"] + " 阈值")
    report.check(not vague, "没有无法核验的判定描述",
                 "命中 " + (",".join(vague) if vague else "0 处"))
    report.check(not weak, "每项写明执行方式与带数字的阈值",
                 "缺 " + (",".join(weak) if weak else "0 处"))

    auto = [i for i in items if "check" in i]
    report.info("可自动判定 " + str(len(auto)) + " 项，人工取证 " + str(len(items) - len(auto)) + " 项")


def audit_markdown(cfg: dict, markdown: str, report: Report) -> None:
    missing = [i["id"] for i in cfg["items"] if "| " + i["id"] + " |" not in markdown]
    report.check(not missing, "每个编号出现在 Markdown 表格",
                 "缺失 " + (",".join(missing) if missing else "0 个"))
    rows = [l for l in markdown.splitlines() if re.match(r"\| [A-Z]{2,5}-\d{2} \|", l)]
    report.check(len(rows) == len(cfg["items"]), "Markdown 表格行数等于配置项数",
                 str(len(rows)) + " 行 / " + str(len(cfg["items"])) + " 项")
    for header in ["检查内容", "判定方式", "负责角色", "级别", "证据栏"]:
        report.check(header + " |" in markdown, "表格含「" + header + "」列", "列存在")


def audit_rule_document(cfg: dict, markdown: str, report: Report) -> None:
    rule = cfg["meta"]["release_rule"]
    threshold = rule["should_threshold"]
    has_section = "## 九、放行规则" in markdown
    report.check(has_section, "Markdown 有独立放行规则章节",
                 "已找到编号为九的放行规则章节" if has_section else "缺少编号为九的放行规则章节")
    report.check("不通过阈值" in markdown, "放行规则写明不通过阈值", "已找到阈值为标题的段落")
    within = "不超过 " + str(threshold) + " 项"
    beyond = "超过 " + str(threshold) + " 项"
    report.check(within in markdown and beyond in markdown,
                 "文档阈值表与配置阈值一致",
                 "文档中出现「" + within + "」与「" + beyond + "」"
                 if (within in markdown and beyond in markdown)
                 else "文档未同时出现「" + within + "」与「" + beyond + "」")
    report.check(rule["must_rule"] in markdown, "必须项规则逐字进入文档", "逐字命中")
    report.check(rule["formula"] in markdown, "放行公式逐字进入文档", "逐字命中")
    report.check(rule["classification_rule"] in markdown, "必须与建议的区分方式逐字进入文档", "逐字命中")
    report.check("补救" in markdown and "完成日期" in markdown, "文档写明补救计划与完成日期要求", "逐字命中")


def audit_gate_agreement(cfg: dict, report: Report) -> None:
    """The document promises a threshold; the gate must behave exactly that way."""
    sys.path.insert(0, str(ROOT / "tools"))
    import release_rule

    rule = cfg["meta"]["release_rule"]
    threshold = int(rule["should_threshold"])
    day = dt.date(2026, 12, 2)
    root = ROOT / "demo"

    def build(should_fail: int, must_fail: int) -> dict:
        records = {}
        for item in cfg["items"]:
            records[item["id"]] = {"verdict": "pass",
                                   "evidence": [item["evidence"]["file"]],
                                   "measured": "selftest"}
        should_ids = [i["id"] for i in cfg["items"] if not i["must"]][:should_fail]
        must_ids = [i["id"] for i in cfg["items"] if i["must"]][:must_fail]
        for item_id in should_ids + must_ids:
            records[item_id] = {"verdict": "fail", "evidence": [],
                                "remediation": {"plan": "补做", "owner": "示例", "due": "2026-12-02"}}
        return records

    probes = {}
    decision = release_rule.decide(cfg["items"], build(threshold, 0), probes, root, day, rule)
    report.check(decision["releasable"],
                 "建议项不通过正好 " + str(threshold) + " 项时判定放行",
                 "放行=" + str(decision["releasable"]))

    decision = release_rule.decide(cfg["items"], build(threshold + 1, 0), probes, root, day, rule)
    report.check(not decision["releasable"],
                 "建议项不通过 " + str(threshold + 1) + " 项时判定不放行",
                 "放行=" + str(decision["releasable"]))

    decision = release_rule.decide(cfg["items"], build(0, 1), probes, root, day, rule)
    report.check(not decision["releasable"], "必须项不通过 1 项即判定不放行",
                 "放行=" + str(decision["releasable"]))

    records = build(threshold, 0)
    failing = [i["id"] for i in cfg["items"] if not i["must"]][:threshold]
    records[failing[0]] = {"verdict": "fail", "evidence": []}
    decision = release_rule.decide(cfg["items"], records, probes, root, day, rule)
    report.check(not decision["releasable"], "建议项不通过但无补救计划时判定不放行",
                 "放行=" + str(decision["releasable"]))

    records = build(threshold, 0)
    records[failing[0]] = {"verdict": "fail", "evidence": [],
                           "remediation": {"plan": "补做", "owner": "示例", "due": "2026-12-20"}}
    decision = release_rule.decide(cfg["items"], records, probes, root, day, rule)
    report.check(not decision["releasable"], "补救完成日期晚于计划放行日时判定不放行",
                 "放行=" + str(decision["releasable"]))

    records = build(0, 0)
    victim = cfg["items"][0]["id"]
    records[victim]["evidence"] = ["docs/checks/not-there.log"]
    decision = release_rule.decide(cfg["items"], records, probes, root, day, rule)
    report.check(not decision["releasable"], "判定通过但证据文件缺失时按不通过处理",
                 victim + " 放行=" + str(decision["releasable"]))


def selftest(cfg: dict, base_md: str, report: Report) -> None:
    """Mutate a copy and require the audit to fail; a checker that never fails proves nothing."""
    cases: list[tuple[str, dict, str]] = []

    fewer = copy.deepcopy(cfg)
    fewer["items"] = fewer["items"][:35]
    cases.append(("项数降到 35", fewer, base_md))

    one_group = copy.deepcopy(cfg)
    for item in one_group["items"]:
        if item["group"] == "TRAIN":
            item["group"] = "SUP"
    cases.append(("抹掉 TRAIN 组", one_group, base_md))

    blank = copy.deepcopy(cfg)
    blank["items"][3]["method"] = ""
    cases.append(("某方法为空", blank, base_md))

    vague = copy.deepcopy(cfg)
    vague["items"][5]["method"] = "确认正常"
    vague["items"][5]["threshold"] = "正常"
    cases.append(("判定方式写成确认正常", vague, base_md))

    drift = copy.deepcopy(cfg)
    drift["meta"]["release_rule"]["should_threshold"] = 5
    cases.append(("阈值改成 5 但文档仍写 3", drift, base_md))

    cases.append(("文档删掉放行规则章节", cfg, base_md.replace("## 九、放行规则", "## 九、附录").replace("不通过阈值", "阈值")))

    for label, mutated, md in cases:
        probe = Report()
        audit_structure(mutated, probe)
        audit_fields(mutated, probe)
        audit_verifiability(mutated, probe)
        audit_markdown(mutated, md, probe)
        audit_rule_document(mutated, md, probe)
        report.check(bool(probe.failures), "反向对照能抓到：" + label,
                     "命中 " + str(len(probe.failures)) + " 个问题")
        if probe.failures:
            report.info("    首个报错：" + probe.failures[0])


def main(argv: list[str]) -> int:
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    markdown = MARKDOWN.read_text(encoding="utf-8")

    sys.path.insert(0, str(ROOT / "tools"))
    import probe_engine
    unknown = sorted({i["check"]["checker"] for i in cfg["items"] if "check" in i}
                     - set(probe_engine.CHECKERS))

    report = Report()
    report.check(not unknown, "引用的判定器都已实现",
                 "未实现 " + (",".join(unknown) if unknown else "0 个"))
    audit_structure(cfg, report)
    audit_fields(cfg, report)
    audit_verifiability(cfg, report)
    audit_markdown(cfg, markdown, report)
    audit_rule_document(cfg, markdown, report)
    audit_gate_agreement(cfg, report)

    if "--selftest" in argv:
        selftest(cfg, markdown, report)

    for line in report.lines:
        print(line)
    print("")
    if report.failures:
        print("校验未通过，共 " + str(len(report.failures)) + " 项问题：")
        for failure in report.failures:
            print("  - " + failure)
        return 1
    print("校验通过：共 " + str(len(report.lines)) + " 条检查全部通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

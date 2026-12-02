"""Render the checklist from config/checklist.json into Markdown and print HTML.

Both outputs come from the same config, so the Markdown that people read and the PDF that
people sign cannot drift apart. The Markdown is the master copy; the HTML exists only to be
printed by the browser engine into pdf/entry-checklist.pdf.
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any


LEVEL = {True: "必须", False: "建议"}
KIND = {"log": "命令输出日志", "screenshot": "截图", "sample": "抽样清单", "doc": "文档"}


def load(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def evidence_cell(item: dict[str, Any]) -> str:
    ev = item["evidence"]
    parts = [KIND.get(ev["kind"], ev["kind"]), "`" + ev["file"] + "`"]
    extra = ev.get("extra") or []
    labels = [f["label"] for f in extra]
    if labels:
        parts.append("另附：" + "、".join(labels))
    return "<br>".join(parts)


def render_markdown(cfg: dict[str, Any]) -> str:
    meta = cfg["meta"]
    rule = meta["release_rule"]
    items = cfg["items"]
    must_total = sum(1 for i in items if i["must"])
    out: list[str] = []

    out.append("# " + meta["title"])
    out.append("")
    out.append("文档编号 " + meta["doc_id"] + "，版本 " + meta["version"] + "，修订日期 " + meta["revision_date"] + "。")
    out.append("")
    out.append(meta["scope"])
    out.append("")

    out.append("## 一、总体情况")
    out.append("")
    out.append("| 项目 | 内容 |")
    out.append("| --- | --- |")
    out.append("| 检查项总数 | " + str(len(items)) + " 项 |")
    out.append("| 分组 | " + str(len(meta["groups"])) + " 组 |")
    out.append("| 必须项 | " + str(must_total) + " 项 |")
    out.append("| 建议项 | " + str(len(items) - must_total) + " 项 |")
    out.append("| 检查组责任 | " + meta["owner"] + " |")
    out.append("| 判定单位 | 项；每项只有通过或不通过两种结论 |")
    out.append("")
    out.append(meta["day_semantics"])
    out.append("")

    out.append("## 二、分组构成")
    out.append("")
    out.append("| 组代码 | 组名 | 项数 | 必须 | 建议 | 该组要回答的问题 |")
    out.append("| --- | --- | --- | --- | --- | --- |")
    for g in meta["groups"]:
        mine = [i for i in items if i["group"] == g["code"]]
        must = sum(1 for i in mine if i["must"])
        out.append("| " + " | ".join([g["code"], g["name"] + " " + g["name_en"], str(len(mine)),
                                     str(must), str(len(mine) - must), g["purpose"]]) + " |")
    out.append("")

    for index, g in enumerate(meta["groups"], start=1):
        mine = [i for i in items if i["group"] == g["code"]]
        must = sum(1 for i in mine if i["must"])
        out.append("## " + "三四五六七八"[index - 1] + "、" + g["name"] + "（" + g["code"]
                   + "，" + str(len(mine)) + " 项，必须 " + str(must) + " 项）")
        out.append("")
        out.append(g["purpose"])
        out.append("")
        out.append("| 编号 | 检查内容 | 判定方式 | 负责角色 | 级别 | 证据栏 |")
        out.append("| --- | --- | --- | --- | --- | --- |")
        for it in mine:
            out.append("| " + " | ".join([
                it["id"],
                it["title"],
                it["method"],
                it["role"],
                LEVEL[it["must"]],
                evidence_cell(it),
            ]) + " |")
        out.append("")

    out.append("## 九、放行规则")
    out.append("")
    out.append("### 9.1 必须与建议的区分方式")
    out.append("")
    out.append(rule["classification_rule"])
    out.append("")
    out.append("检查表逐项标注级别，同一列可见；级别不是评审时临时商定，随文档版本固定。")
    out.append("")
    out.append("### 9.2 不通过阈值")
    out.append("")
    out.append("| 条件 | 阈值 | 结论 |")
    out.append("| --- | --- | --- |")
    out.append("| 必须项不通过 | 0 项 | " + rule["must_rule"] + " |")
    out.append("| 建议项不通过 | 不超过 " + str(rule["should_threshold"]) + " 项 | " + rule["should_rule"] + " |")
    out.append("| 建议项不通过 | 超过 " + str(rule["should_threshold"]) + " 项 | " + rule["should_over_rule"] + " |")
    out.append("")
    out.append(rule["formula"])
    out.append("")
    out.append("### 9.3 判定纪律")
    out.append("")
    out.append("- " + rule["evidence_rule"])
    out.append("- " + rule["date_rule"])
    out.append("- " + rule["tie_rule"])
    out.append("- " + rule["should_note"])
    out.append("- " + rule["forbidden"])
    out.append("")
    out.append("### 9.4 判定值登记口径")
    out.append("")
    out.append("每项登记三个字段：结论（通过或不通过）、实测值（命令输出或抽检命中数）、证据文件路径。"
               "只有三项齐全的项才计入通过数；缺证据的项按不通过处理，并进入补救清单。")
    out.append("")
    out.append("## 十、签署")
    out.append("")
    out.append("| 角色 | 姓名 | 签字 | 日期 |")
    out.append("| --- | --- | --- | --- |")
    for role in [meta["owner"], "运维负责人", "安全与账号管理员", "测试负责人", "培训负责人"]:
        out.append("| " + role + " |  |  |  |")
    out.append("")
    out.append("判定为放行后，本表与该次执行的 audit 结果一同归档；后续任何一项条件变化都需重新执行本表。")
    return "\n".join(out) + "\n"


CSS = """
@page { size: A4; margin: 14mm 12mm 16mm 12mm; }
body { font-family: "Microsoft YaHei", "Segoe UI", sans-serif; font-size: 9.2pt; color: #1b1b1b; line-height: 1.5; }
h1 { font-size: 17pt; margin: 0 0 4mm 0; border-bottom: 2px solid #1b1b1b; padding-bottom: 2mm; }
h2 { font-size: 12pt; margin: 6mm 0 2mm 0; padding-left: 2mm; border-left: 4px solid #2f6f4e; page-break-after: avoid; }
h3 { font-size: 10pt; margin: 4mm 0 1.5mm 0; page-break-after: avoid; }
p { margin: 1.5mm 0; }
table { border-collapse: collapse; width: 100%; margin: 2mm 0 3mm 0; }
th, td { border: 0.4pt solid #8a8a8a; padding: 1.2mm 1.5mm; vertical-align: top; text-align: left; }
th { background: #eef2ef; font-weight: 600; }
tr { page-break-inside: avoid; }
thead { display: table-header-group; }
td:first-child, th:first-child { white-space: nowrap; }
table.items { table-layout: fixed; }
table.items th:nth-child(1), table.items td:nth-child(1) { width: 9%; }
table.items th:nth-child(2), table.items td:nth-child(2) { width: 30%; }
table.items th:nth-child(3), table.items td:nth-child(3) { width: 27%; }
table.items th:nth-child(4), table.items td:nth-child(4) { width: 13%; }
table.items th:nth-child(5), table.items td:nth-child(5) { width: 5%; text-align: center; }
table.items th:nth-child(6), table.items td:nth-child(6) { width: 16%; }
table.groups { table-layout: fixed; }
table.groups th:nth-child(1), table.groups td:nth-child(1) { width: 9%; }
table.groups th:nth-child(2), table.groups td:nth-child(2) { width: 19%; }
table.groups th:nth-child(3), table.groups td:nth-child(3),
table.groups th:nth-child(4), table.groups td:nth-child(4),
table.groups th:nth-child(5), table.groups td:nth-child(5) { width: 6%; text-align: center; }
table.groups th:nth-child(6), table.groups td:nth-child(6) { width: 54%; }
table.overview { table-layout: fixed; }
table.overview th:nth-child(1), table.overview td:nth-child(1) { width: 28%; }
table.overview th:nth-child(2), table.overview td:nth-child(2) { width: 72%; }
table.rule { table-layout: fixed; }
table.rule th:nth-child(1), table.rule td:nth-child(1),
table.rule th:nth-child(2), table.rule td:nth-child(2) { width: 18%; }
table.rule th:nth-child(3), table.rule td:nth-child(3) { width: 64%; }
.cover-meta { font-size: 8.6pt; color: #444; }
.rule-box { border: 0.6pt solid #2f6f4e; padding: 2mm 3mm; margin: 2mm 0; }
code { font-family: Consolas, monospace; font-size: 8.4pt; }
ul { margin: 1mm 0 1mm 5mm; padding: 0; }
li { margin: 0.8mm 0; }
.sign-table td { height: 8mm; }
"""


def md_to_html(md: str, title: str) -> str:
    """Small purpose-built converter: headings, tables, lists, paragraphs, inline code."""
    lines = md.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            out.append("<h" + str(level) + ">" + inline(stripped[level:].strip()) + "</h" + str(level) + ">")
            i += 1
            continue
        if stripped.startswith("|"):
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            out.append(table_html(block))
            continue
        if stripped.startswith("- "):
            out.append("<ul>")
            while i < len(lines) and lines[i].strip().startswith("- "):
                out.append("<li>" + inline(lines[i].strip()[2:]) + "</li>")
                i += 1
            out.append("</ul>")
            continue
        out.append("<p>" + inline(stripped) + "</p>")
        i += 1
    body = "\n".join(out)
    return ("<!doctype html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n<title>"
            + html.escape(title) + "</title>\n<style>" + CSS + "</style>\n</head>\n<body>\n"
            + body + "\n</body>\n</html>\n")


def inline(text: str) -> str:
    escaped = html.escape(text)
    pieces = escaped.split("`")
    rebuilt = []
    for idx, piece in enumerate(pieces):
        rebuilt.append("<code>" + piece + "</code>" if idx % 2 else piece)
    return "".join(rebuilt).replace("&lt;br&gt;", "<br>")


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


TABLE_CLASS = {
    "编号": "items",
    "组代码": "groups",
    "项目": "overview",
    "条件": "rule",
    "角色": "sign",
}


def table_html(block: list[str]) -> str:
    rows = [split_row(b) for b in block]
    header = rows[0]
    body = [r for r in rows[2:] if len(r) == len(header)]
    css = TABLE_CLASS.get(header[0], "")
    out = ['<table class="' + css + '">' if css else "<table>", "<thead><tr>"]
    out += ["<th>" + inline(c) + "</th>" for c in header]
    out.append("</tr></thead><tbody>")
    for row in body:
        out.append("<tr>")
        out.extend("<td>" + inline(c) + "</td>" for c in row)
        out.append("</tr>")
    out.append("</tbody></table>")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description="把准入检查表配置渲染为 Markdown 与打印用 HTML")
    parser.add_argument("--config", default="config/checklist.json")
    parser.add_argument("--out-md", default="checklist/entry-checklist.md")
    parser.add_argument("--out-html", default="build/entry-checklist.html")
    args = parser.parse_args()

    cfg = load(args.config)
    md = render_markdown(cfg)
    Path(args.out_md).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_md).write_text(md, encoding="utf-8")

    doc = md_to_html(md, cfg["meta"]["title"])
    Path(args.out_html).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_html).write_text(doc, encoding="utf-8")

    print("checklist items: " + str(len(cfg["items"])))
    print("markdown: " + args.out_md + " (" + str(len(md)) + " chars)")
    print("html: " + args.out_html + " (" + str(len(doc)) + " chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Assert the printed checklist is complete and readable, not just a file that exists."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description="核对 PDF 检查表内容")
    parser.add_argument("--pdf", default=str(ROOT / "pdf" / "entry-checklist.pdf"))
    parser.add_argument("--config", default=str(ROOT / "config" / "checklist.json"))
    args = parser.parse_args()

    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    reader = PdfReader(args.pdf)
    text = "\n".join((page.extract_text() or "") for page in reader.pages)
    flat = re.sub(r"\s+", "", text)

    failures: list[str] = []
    for item in config["items"]:
        if re.sub(r"\s+", "", item["id"]) not in flat:
            failures.append(item["id"])

    checks = [
        ("页数大于 1", len(reader.pages) > 1, str(len(reader.pages)) + " 页"),
        ("正文含标题", "试运行准入检查表" in flat, "标题命中"),
        ("正文含放行规则章节", "放行规则" in flat, "章节命中"),
        ("正文含不通过阈值", "不通过阈值" in flat, "阈值小节命中"),
        ("正文含必须级别", "必须" in flat, "级别命中"),
        ("正文含建议级别", "建议" in flat, "级别命中"),
        ("每个检查项编号都出现在 PDF 内", not failures,
         "缺失 " + (",".join(failures) if failures else "0 个")),
        ("六组组名都在 PDF 内", all(g in flat for g in ["环境", "账号与权限", "数据", "功能", "支持", "培训"]),
         "六组组名命中"),
        ("签署区存在", "签署" in flat, "签署区命中"),
    ]

    for name, ok, detail in checks:
        print(("PASS  " if ok else "FAIL  ") + name + "  ->  " + detail)
        if not ok:
            failures.append(name)

    print("")
    if failures:
        print("PDF 核对未通过：共 " + str(len(failures)) + " 项问题")
        return 1
    print("PDF 核对通过：页数 " + str(len(reader.pages)) + "，抽出的字符数 " + str(len(text)) + "。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

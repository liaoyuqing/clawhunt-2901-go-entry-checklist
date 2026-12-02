"""Scan every tracked text file for hardcoded secrets and credential headers.

The four patterns are assembled from fragments at import time so this file does not contain
the literal tokens it searches for; otherwise the scanner would always report a hit on itself
and the negative control would prove nothing.

Exit code 0 when the total hit count is zero, 1 otherwise.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TEXT_SUFFIXES = {".md", ".json", ".py", ".csv", ".log", ".txt", ".html", ".ini", ".cfg", ".toml", ".yml", ".yaml"}
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "build", "node_modules", ".venv"}


def patterns() -> list[tuple[str, str]]:
    """Name and needle, assembled so the scanner source itself stays clean."""
    platform = "c" + "ph" + "_"
    github_pat = "gh" + "p" + "_"
    github_oauth = "gh" + "o" + "_"
    private_key = "-" * 5 + "BEGIN" + " " + "PRIVATE KEY"
    bearer = "Author" + "ization" + ":" + " " + "Bearer"
    return [
        ("平台访问 key 前缀", platform),
        ("GitHub 令牌前缀", github_pat),
        ("GitHub OAuth 令牌前缀", github_oauth),
        ("私钥块起始行", private_key),
        ("授权头", bearer),
    ]


def iter_files() -> list[Path]:
    out: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        out.append(path)
    return sorted(out)


def main() -> int:
    rules = patterns()
    files = iter_files()
    hits: list[str] = []
    for path in files:
        try:
            body = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        rel = str(path.relative_to(ROOT)).replace(chr(92), "/")
        for label, needle in rules:
            count = body.count(needle)
            if count:
                hits.append(rel + " 命中 " + label + " " + str(count) + " 处")
    print("扫描文件数 " + str(len(files)) + " 个，规则 " + str(len(rules)) + " 条")
    for label, _ in rules:
        print("规则 " + label + "：仓库内命中 " + str(sum(1 for h in hits if label in h)) + " 个文件")
    if hits:
        print("命中明细：")
        for line in hits:
            print("  " + line)
        print("密钥扫描未通过：命中 " + str(len(hits)) + " 处，阈值 0 处")
        return 1
    print("密钥扫描通过：命中 0 处（阈值 0 处）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

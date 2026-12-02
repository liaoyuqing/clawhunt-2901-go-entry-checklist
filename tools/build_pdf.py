"""Print build/entry-checklist.html to pdf/entry-checklist.pdf.

Uses the Chromium print pipeline already present on the machine (Edge or Chrome).
Falls back to any executable named by the CHROME_BIN environment variable, so the same
command works on a workstation and on a build agent. No network access is involved: the
HTML carries its own CSS and references nothing external.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/microsoft-edge",
    "/usr/bin/google-chrome",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def find_browser() -> str:
    override = os.environ.get("CHROME_BIN", "")
    if override and Path(override).is_file():
        return override
    for path in CANDIDATES:
        if Path(path).is_file():
            return path
    for name in ("msedge", "chrome", "chromium", "google-chrome"):
        found = shutil.which(name)
        if found:
            return found
    raise SystemExit("找不到可用的浏览器内核，请用 CHROME_BIN 指定可执行文件路径")


def build(html_path: Path, pdf_path: Path, timeout: int = 180) -> int:
    browser = find_browser()
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    if pdf_path.exists():
        pdf_path.unlink()
    uri = html_path.resolve().as_uri()
    with tempfile.TemporaryDirectory(prefix="pdf-profile-") as profile:
        command = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            "--disable-background-networking",
            "--user-data-dir=" + profile,
            "--print-to-pdf=" + str(pdf_path.resolve()),
            "--print-to-pdf-no-header",
            "--no-pdf-header-footer",
            uri,
        ]
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    if not pdf_path.is_file() or pdf_path.stat().st_size == 0:
        sys.stderr.write(result.stderr[-2000:])
        raise SystemExit("打印失败，未生成 PDF")
    return pdf_path.stat().st_size


def main() -> int:
    parser = argparse.ArgumentParser(description="把检查表 HTML 打印为 PDF")
    parser.add_argument("--html", default=str(ROOT / "build" / "entry-checklist.html"))
    parser.add_argument("--pdf", default=str(ROOT / "pdf" / "entry-checklist.pdf"))
    args = parser.parse_args()

    html_path = Path(args.html)
    if not html_path.is_file():
        raise SystemExit("先运行 tools/render_checklist.py 生成 HTML")
    size = build(html_path, Path(args.pdf))
    print("pdf: " + args.pdf + " (" + str(size) + " bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

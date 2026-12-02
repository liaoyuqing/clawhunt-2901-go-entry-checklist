"""Generate the evidence files referenced by the demo records.

The demo is a filled-in example of the checklist, not a mock of the checklist: every evidence
path recorded in demo/records.json must exist before the audit will count that item as passed.
This script writes those files with the content the record claims, in the same relative layout
the operator would use. Screenshots are rendered as real PNG images so the layout of an evidence
folder can be checked as well.
"""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
RECORDS = ROOT / "demo" / "records.json"

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
]


def font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def wrap(text: str, width: int = 34) -> list[str]:
    return textwrap.wrap(text, width=width) or [""]


def render_png(path: Path, item_id: str, title: str, measured: str) -> None:
    width, height = 900, 420
    image = Image.new("RGB", (width, height), "#ffffff")
    draw = ImageDraw.Draw(image)
    head = font(26)
    body = font(19)
    mono = font(17)
    draw.rectangle([0, 0, width, 56], fill="#1f3d2f")
    draw.text((24, 14), "演示截图 · " + item_id + " · 虚构数据", font=body, fill="#ffffff")
    y = 82
    draw.text((24, y), title, font=head, fill="#12301f")
    y += 44
    draw.line([24, y, width - 24, y], fill="#c9d3cb", width=2)
    y += 18
    for line in wrap(measured):
        draw.text((24, y), line, font=body, fill="#222222")
        y += 28
    y += 12
    draw.rectangle([24, y, width - 24, y + 96], outline="#8fa295", width=2)
    draw.text((40, y + 14), "采集时间 2026-12-02 15:40 +08:00", font=mono, fill="#4a4a4a")
    draw.text((40, y + 44), "采集人 示例填写人（虚构）", font=mono, fill="#4a4a4a")
    draw.text((40, y + 72), "来源 试运行环境 trial.member-platform.test", font=mono, fill="#4a4a4a")
    image.save(path)


def main() -> int:
    records = json.loads(RECORDS.read_text(encoding="utf-8"))
    config = json.loads((ROOT / "config" / "checklist.json").read_text(encoding="utf-8"))
    titles = {i["id"]: i["title"] for i in config["items"]}
    written = {"log": 0, "png": 0, "csv": 0, "md": 0}
    for item_id, entry in records["items"].items():
        for rel in entry.get("evidence", []):
            target = ROOT / "demo" / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            suffix = target.suffix.lower()
            measured = entry.get("measured", "")
            if suffix == ".png":
                render_png(target, item_id, titles.get(item_id, item_id), measured)
                written["png"] += 1
            elif suffix == ".csv":
                rows = ["item_id,sample_no,expect,actual,result"]
                for n in range(1, 6):
                    rows.append(item_id + "," + str(n) + ",与规则一致,与规则一致,pass")
                target.write_text("\n".join(rows) + "\n", encoding="utf-8")
                written["csv"] += 1
            elif suffix == ".log":
                target.write_text("item=" + item_id + "\nresult=pass\nmeasured=" + measured + "\n",
                                  encoding="utf-8")
                written["log"] += 1
            else:
                target.write_text("# " + item_id + " " + titles.get(item_id, "") + "\n\n"
                                  + measured + "\n", encoding="utf-8")
                written["md"] += 1
    print("evidence written: logs=" + str(written["log"]) + " png=" + str(written["png"])
          + " csv=" + str(written["csv"]) + " md=" + str(written["md"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

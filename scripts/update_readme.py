"""Rewrite the "recent notes" block in README.md from notes/*.md front matter."""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from urllib.parse import quote

import yaml

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
SITE = "https://seynmann.github.io/GIS-Daily-learning"
START, END = "<!-- RECENT:START -->", "<!-- RECENT:END -->"

rows = []
for path in sorted((ROOT / "notes").glob("*.md")):
    text = path.read_text(encoding="utf-8")
    meta = {}
    if text.startswith("---"):
        meta = yaml.safe_load(text.split("---", 2)[1]) or {}
    date = meta.get("date") or path.name[:10]
    if isinstance(date, (dt.date, dt.datetime)):
        date = date.strftime("%Y-%m-%d")
    try:
        dt.date.fromisoformat(str(date)[:10])
    except ValueError:
        continue  # not a dated note (e.g. a scratch file)
    title = meta.get("title") or path.stem
    domain = str(meta.get("domain") or "").upper()
    url = f"{SITE}/notes/{quote(path.stem)}/"
    rows.append((str(date), f"| {date} | {domain} | [{title}]({url}) |"))

rows.sort(reverse=True)
table = "| 日期 | 领域 | 知识点 |\n|---|---|---|\n" + "\n".join(r for _, r in rows[:7])
if not rows:
    table = "_暂无笔记_"

readme = README.read_text(encoding="utf-8")
new = re.sub(
    re.escape(START) + r".*?" + re.escape(END),
    f"{START}\n{table}\n{END}",
    readme,
    flags=re.S,
)
README.write_text(new, encoding="utf-8")
print(f"README updated with {min(len(rows), 7)} recent notes")

"""Generate site pages from notes/*.md and topics.yml.

Run automatically by the mkdocs-gen-files plugin during `mkdocs build`.
It produces:
  - notes/<file>.md  : a copy of each note with series prev/next links appended
  - index.md         : today's note + the last 7 days
  - tree.md          : knowledge tree, domain -> series -> parts
  - timeline.md      : all notes grouped by month
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from pathlib import Path

import mkdocs_gen_files
import yaml

ROOT = Path(__file__).resolve().parent.parent
NOTES_DIR = ROOT / "notes"
TOPICS_FILE = ROOT / "topics.yml"

DOMAINS = {
    "GIS": "GIS 地理信息系统",
    "RS": "RS 遥感",
    "CS": "CS 计算机科学",
}


def split_front_matter(text: str) -> tuple[dict, str]:
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            meta = yaml.safe_load(parts[1]) or {}
            return meta, parts[2]
    return {}, text


def parse_date(value) -> str | None:
    """Return the value as 'YYYY-MM-DD', or None if it is not a valid date."""
    if isinstance(value, (dt.date, dt.datetime)):
        return value.strftime("%Y-%m-%d")
    try:
        return dt.date.fromisoformat(str(value).strip()[:10]).strftime("%Y-%m-%d")
    except ValueError:
        return None


def badge(domain: str) -> str:
    return f'<span class="domain domain-{domain}">{domain}</span>'


def load_notes() -> list[dict]:
    notes = []
    for path in sorted(NOTES_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        try:
            meta, _ = split_front_matter(text)
        except yaml.YAMLError as e:
            print(f"[gen_pages] skip {path.name}: bad front matter ({e})")
            continue
        date = parse_date(meta.get("date")) or parse_date(path.name[:10])
        if not date:
            print(f"[gen_pages] skip {path.name}: no valid date (YYYY-MM-DD)")
            continue
        notes.append(
            {
                "file": path.name,
                "text": text,
                "title": str(meta.get("title") or path.stem[11:] or path.stem),
                "date": str(date),
                "domain": str(meta.get("domain") or "CS").upper(),
                "series": str(meta.get("series") or ""),
                "part": int(meta.get("part") or 0),
                "summary": str(meta.get("summary") or ""),
            }
        )
    notes.sort(key=lambda n: (n["date"], n["file"]))
    return notes


def load_series() -> dict[str, dict]:
    if not TOPICS_FILE.exists():
        return {}
    data = yaml.safe_load(TOPICS_FILE.read_text(encoding="utf-8")) or {}
    return {str(s["id"]): s for s in data.get("series") or [] if "id" in s}


def link(note: dict, prefix: str = "notes/") -> str:
    return f"[{note['title']}]({prefix}{note['file']})"


notes = load_notes()
series_meta = load_series()

by_series: dict[str, list[dict]] = defaultdict(list)
for n in notes:
    by_series[n["series"]].append(n)
for members in by_series.values():
    members.sort(key=lambda n: (n["part"], n["date"]))


def series_title(sid: str) -> str:
    if not sid:
        return "独立知识点"
    return str(series_meta.get(sid, {}).get("title") or sid)


# ---- note pages (copy + series navigation) --------------------------------
for n in notes:
    body = n["text"].rstrip() + "\n"
    members = by_series[n["series"]]
    if n["series"] and len(members) > 1:
        i = members.index(n)
        prev_md = (
            f"[← {members[i - 1]['title']}]({members[i - 1]['file']})" if i > 0 else ""
        )
        next_md = (
            f"[{members[i + 1]['title']} →]({members[i + 1]['file']})"
            if i < len(members) - 1
            else ""
        )
        body += (
            f"\n\n---\n\n**所属专题：** [{series_title(n['series'])}](../tree.md#{n['series']})"
            f"（第 {i + 1} / {len(members)} 篇）\n\n"
            f'<div class="series-nav" markdown>\n<span>{prev_md}</span>'
            f'<span>{next_md}</span>\n</div>\n'
        )
    with mkdocs_gen_files.open(f"notes/{n['file']}", "w") as f:
        f.write(body)
    mkdocs_gen_files.set_edit_path(f"notes/{n['file']}", f"../notes/{n['file']}")


# ---- index.md -------------------------------------------------------------
with mkdocs_gen_files.open("index.md", "w") as f:
    f.write("---\nhide:\n  - toc\n---\n\n# GIS Daily Learning\n\n")
    f.write("每天一个 **GIS / 遥感 / 计算机** 知识点 —— 前沿为主，经典打底。\n\n")
    if notes:
        latest = notes[-1]
        f.write('<div class="today-card" markdown>\n\n')
        f.write(
            f'<div class="meta">最新 · {latest["date"]} · {badge(latest["domain"])} · '
            f"{series_title(latest['series'])}</div>\n\n"
        )
        f.write(f"### {link(latest)}\n\n")
        if latest["summary"]:
            f.write(f"{latest['summary']}\n\n")
        f.write("</div>\n\n")
        f.write("## 最近 7 天\n\n")
        for n in reversed(notes[-7:]):
            f.write(f"- `{n['date']}` {badge(n['domain'])} {link(n)}\n")
        f.write(
            f"\n共 **{len(notes)}** 篇笔记，"
            f"**{len([s for s in by_series if s])}** 个专题。"
            "按专题复习请看 [知识树](tree.md)。\n"
        )
    else:
        f.write("第一篇笔记即将到来。\n")


# ---- tree.md --------------------------------------------------------------
def norm(s: str) -> str:
    return "".join(s.split()).lower()


with mkdocs_gen_files.open("tree.md", "w") as f:
    f.write("# 知识树\n\n按 领域 → 专题 → 篇目 组织，适合系统复习。灰色条目为计划中、尚未发布的内容。\n\n")
    # every series that appears in topics.yml or in a note
    all_ids = list(series_meta) + [s for s in by_series if s and s not in series_meta]
    for domain, domain_title in DOMAINS.items():
        ids = [
            sid
            for sid in all_ids
            if str(series_meta.get(sid, {}).get("domain") or (by_series[sid][0]["domain"] if by_series.get(sid) else "")).upper()
            == domain
        ]
        singles = [n for n in by_series.get("", []) if n["domain"] == domain]
        if not ids and not singles:
            continue
        f.write(f"## {domain_title}\n\n")
        for sid in ids:
            meta = series_meta.get(sid, {})
            members = by_series.get(sid, [])
            planned = [str(p) for p in meta.get("planned") or []]
            written_titles = {norm(n["title"]) for n in members}
            pending = [
                p
                for p in planned
                if not any(norm(p) in t or t in norm(p) for t in written_titles)
            ]
            total = len(members) + len(pending)
            status = "✅ 已完结" if meta.get("status") == "done" else "🌱 进行中"
            f.write(
                f'### {series_title(sid)} {{ #{sid} }}\n\n'
                f'<span class="tree-progress">{status} · {len(members)}/{total} 篇</span>\n\n'
            )
            if meta.get("description"):
                f.write(f"{meta['description']}\n\n")
            for i, n in enumerate(members, 1):
                f.write(f"{i}. {link(n)} <small>`{n['date']}`</small>\n")
            for j, p in enumerate(pending, len(members) + 1):
                f.write(f'{j}. <span class="tree-planned">{p}（计划中）</span>\n')
            f.write("\n")
        if singles:
            f.write("### 独立知识点\n\n")
            for n in singles:
                f.write(f"- {link(n)} <small>`{n['date']}`</small>\n")
            f.write("\n")
    if not notes and not series_meta:
        f.write("暂无内容。\n")


# ---- timeline.md ----------------------------------------------------------
with mkdocs_gen_files.open("timeline.md", "w") as f:
    f.write("# 时间线\n\n")
    by_month: dict[str, list[dict]] = defaultdict(list)
    for n in notes:
        by_month[n["date"][:7]].append(n)
    for month in sorted(by_month, reverse=True):
        y, m = month.split("-")
        f.write(f"## {y} 年 {int(m)} 月\n\n")
        for n in reversed(by_month[month]):
            f.write(
                f"- `{n['date'][5:]}` {badge(n['domain'])} {link(n)} "
                f"<small>· {series_title(n['series'])}</small>\n"
            )
        f.write("\n")
    if not notes:
        f.write("暂无内容。\n")

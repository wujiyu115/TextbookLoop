"""Download portable lesson outlines and offline courseware."""
from __future__ import annotations

import html
import io
import json
import zipfile
from pathlib import Path

from . import service
from .animation_html import PLAYER, render_animation
from ..web.paths import data_dir

MEDIA_TYPES = {"html": "text/html", "md": "text/markdown", "json": "application/json", "zip": "application/zip"}


def _outline(artifact: dict) -> str:
    outline = artifact["outline"]
    lines = [f"# {artifact['title']}", "", "## 学习目标", ""]
    lines.extend(f"- {goal}" for goal in outline["goals"])
    lines.extend(["", "## 课件大纲", ""])
    lines.extend(f"{index}. {title}" for index, title in enumerate(outline["topics"], 1))
    pages = "、".join(map(str, outline["pages"]))
    source = artifact["textbook_title"] + (f"，PDF 第 {pages} 页" if pages else "")
    lines.extend(["", "## 教材出处", "", source, ""])
    return "\n".join(lines)


def _lesson(artifact: dict) -> str:
    sections = []
    player = ""
    for scene in artifact["scenes"]:
        body = scene.get("body") or scene.get("subtitle") or ""
        items = "".join(f"<li>{html.escape(str(item))}</li>" for item in scene.get("items", []))
        diagram = scene.get("diagram")
        figure = ""
        if diagram and diagram.get("kind") == "animation":
            figure = render_animation(diagram)
            player = PLAYER
        elif diagram and diagram.get("kind") == "segments":
            segments = diagram.get("segments", [])
            total = sum(segment["value"] for segment in segments)
            offset = 20
            parts = []
            for index, segment in enumerate(segments if total else []):
                width = 660 * segment["value"] / total
                color = "#0284c7" if index % 2 == 0 else "#38bdf8"
                label = html.escape(str(segment.get("label", "")))
                value = html.escape(f'{segment["value"]}{diagram.get("unit", "")}')
                parts.append(f'<rect x="{offset}" y="40" width="{width}" height="40" fill="{color}" stroke="white"/>'
                             f'<text x="{offset+width/2}" y="30" text-anchor="middle" fill="currentColor">{label}</text>'
                             f'<text x="{offset+width/2}" y="105" text-anchor="middle" fill="currentColor">{value}</text>')
                offset += width
            figure = f'<svg viewBox="0 0 700 140" role="img">{"".join(parts)}</svg><p>{html.escape(diagram.get("caption", ""))}</p>'
        elif diagram:
            figure = '<div class="flow">' + " → ".join(html.escape(node) for node in diagram.get("nodes", [])) + "</div>"
        checkpoint = ""
        if scene.get("prompt") or scene.get("answer"):
            checkpoint = f'<p>{html.escape(scene.get("prompt", ""))}</p>'
            if scene.get("answer"):
                checkpoint += f'<details><summary>查看答案与思路</summary><p>{html.escape(scene["answer"])}</p></details>'
        sections.append(f'<section><h2>{html.escape(scene.get("title", ""))}</h2><p>{html.escape(body)}</p>{figure}{checkpoint}'
                        + (f"<ul>{items}</ul>" if items else "") + "</section>")
    title = html.escape(artifact["title"])
    outline = artifact["outline"]
    goals = "".join(f"<li>{html.escape(goal)}</li>" for goal in outline["goals"])
    source = html.escape(artifact["textbook_title"])
    pages = "、".join(map(str, outline["pages"]))
    if pages:
        source += f"，PDF 第 {pages} 页"
    return f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{title}</title><style>body{{font:18px system-ui;line-height:1.6;max-width:900px;margin:auto;padding:clamp(12px,4vw,32px);background:#f7f7f7;color:#222}}
section{{background:white;border:1px solid #ddd;border-radius:12px;padding:clamp(12px,4vw,24px);margin:18px 0}}h1{{font-size:32px}}p{{white-space:pre-line}}summary{{cursor:pointer}}
.flow{{padding:24px;background:#eef2ff;color:#222;border-radius:8px;text-align:center;font-weight:bold}}@media(prefers-color-scheme:dark){{body{{background:#111;color:#eee}}section{{background:#191919;border-color:#333}}}}
</style><h1>{title}</h1>{'<h2>学习目标</h2><ul>'+goals+'</ul>' if goals else ''}{''.join(sections)}<footer>{source}</footer>{player}</html>'''


def render_export(artifact: dict, format: str) -> bytes:
    if format == "md":
        return _outline(artifact).encode("utf-8")
    if format == "html":
        return _lesson(artifact).encode("utf-8")
    if format in {"json", "zip"}:
        metadata = {**artifact, "sources": [{"page_number": page} for page in artifact["outline"]["pages"]]}
        document = json.dumps(metadata, ensure_ascii=False, indent=2).encode("utf-8")
        if format == "json":
            return document
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("index.html", _lesson(artifact))
            archive.writestr("outline.md", _outline(artifact))
            archive.writestr("course.json", document)
        return buffer.getvalue()
    raise ValueError("支持 html、md、json、zip")


def export_artifact(artifact_id: str, format: str = "html") -> Path:
    content = render_export(service.get_artifact(artifact_id), format)
    directory = data_dir() / "exports"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{artifact_id}.{format}"
    path.write_bytes(content)
    return path

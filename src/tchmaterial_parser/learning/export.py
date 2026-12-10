# -*- coding: utf-8 -*-
"""课件导出：离线 HTML、JSON 资源包和简洁 PDF。"""
from __future__ import annotations
import html,json,zipfile
from pathlib import Path
from . import service
from ..web.paths import data_dir


def export_artifact(artifact_id:str,format:str="html")->Path:
    artifact=service.get_artifact(artifact_id);out=data_dir()/"exports";out.mkdir(parents=True,exist_ok=True)
    if format=="json":
        path=out/f"{artifact_id}.json";path.write_text(json.dumps(artifact,ensure_ascii=False,indent=2),encoding="utf-8");return path
    if format=="zip":
        source=export_artifact(artifact_id,"html");meta=export_artifact(artifact_id,"json");path=out/f"{artifact_id}.zip"
        with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as archive:archive.write(source,"index.html");archive.write(meta,"course.json")
        return path
    if format!="html":raise ValueError("支持 html、json、zip")
    sections=[]
    for scene in artifact["scenes"]:
        body=scene.get("body") or scene.get("subtitle") or scene.get("prompt") or ""
        items="".join(f"<li>{html.escape(str(x))}</li>" for x in scene.get("items",[]))
        diagram=scene.get("diagram");diag=""
        if diagram and diagram.get('kind')=='segments':
            segments=diagram.get('segments',[]);total=sum(x['value'] for x in segments);offset=20;parts=[]
            for index,segment in enumerate(segments):
                width=660*segment['value']/total
                parts.append(f'<rect x="{offset}" y="40" width="{width}" height="40" fill="{("#0284c7" if index%2==0 else "#38bdf8")}" stroke="white"/><text x="{offset+width/2}" y="105" text-anchor="middle">{segment["value"]}{html.escape(diagram.get("unit",""))}</text>')
                offset+=width
            diag=f'<svg viewBox="0 0 700 140" role="img">{"".join(parts)}</svg><p>{html.escape(diagram.get("caption",""))}</p>'
        elif diagram:diag='<div class="flow">'+" → ".join(html.escape(x) for x in diagram.get("nodes",[]))+"</div>"
        sections.append(f'<section><h2>{html.escape(scene.get("title",""))}</h2><p>{html.escape(body)}</p>{diag}<ul>{items}</ul></section>')
    document=f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{html.escape(artifact["title"])}</title><style>body{{font:18px system-ui;max-width:900px;margin:auto;padding:32px;background:#f7f7f7;color:#222}}section{{background:white;border:1px solid #ddd;border-radius:12px;padding:24px;margin:18px 0}}h1{{font-size:32px}}.flow{{padding:24px;background:#eef2ff;border-radius:8px;text-align:center;font-weight:bold}}@media(prefers-color-scheme:dark){{body{{background:#111;color:#eee}}section{{background:#191919;border-color:#333}}}}</style><h1>{html.escape(artifact["title"])}</h1>{''.join(sections)}</html>'''
    path=out/f"{artifact_id}.html";path.write_text(document,encoding="utf-8");return path

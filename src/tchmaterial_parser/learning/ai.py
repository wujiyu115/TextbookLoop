# -*- coding: utf-8 -*-
"""统一服务端模型配置：知识总结、课件、出题和教师问答共用。"""
from __future__ import annotations

import json
import os
from pathlib import Path

import requests

from ..web.paths import data_dir


def config_path() -> Path:
    return data_dir() / "ai-provider.json"


def get_config(public: bool = True) -> dict:
    try:
        saved = json.loads(config_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    data = {
        "provider": saved.get("provider", "openai"),
        "base_url": os.getenv("AI_BASE_URL", saved.get("base_url", "https://api.openai.com/v1")),
        "model": os.getenv("AI_MODEL", saved.get("model", "")),
        "api_key": os.getenv("AI_API_KEY", saved.get("api_key", "")),
        "skill_directory": saved.get("skill_directory", ""),
    }
    data["configured"] = bool(data["model"] and data["api_key"])
    if public:
        data["api_key"] = "***" if data["api_key"] else ""
    return data


def resolve_skill_directory(value: str) -> Path:
    root = data_dir() / Path(value).expanduser()
    for directory in (root, root / "teaching-animation"):
        if (directory / "SKILL.md").is_file():
            return directory.resolve()
    raise ValueError("请填写服务端可读的 Skill 目录，目录中应有 SKILL.md 或 teaching-animation/SKILL.md。")


def save_config(base_url: str, model: str, api_key: str | None = None, provider: str = "openai",
                skill_directory: str | None = None) -> dict:
    if provider not in ("openai", "gemini"):
        raise ValueError("不支持的模型接口类型")
    if not base_url.startswith(("https://", "http://")):
        raise ValueError("模型地址必须使用 HTTP 或 HTTPS")
    old = get_config(False)
    skills = old["skill_directory"] if skill_directory is None else skill_directory.strip()
    if skill_directory is not None and skills:
        resolve_skill_directory(skills)
    data = {"provider": provider, "base_url": base_url.rstrip("/"), "model": model,
            "api_key": api_key if api_key not in (None, "***") else old.get("api_key", ""),
            "skill_directory": skills}
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    path.chmod(0o600)
    return get_config()


def chat(system: str, user: str, json_mode: bool = False) -> str:
    cfg = get_config(False)
    if not cfg["configured"]:
        raise RuntimeError("请先配置统一模型。未配置时不会生成模板知识、课件或题目。")
    if cfg["provider"] == "gemini":
        payload = {"systemInstruction": {"parts": [{"text": system}]},
                   "contents": [{"role": "user", "parts": [{"text": user}]}],
                   "generationConfig": {"temperature": .2}}
        if json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"
        url = cfg["base_url"] + "/models/" + cfg["model"] + ":generateContent"
        headers = {"x-goog-api-key": cfg["api_key"]}
    else:
        payload = {"model": cfg["model"], "messages": [{"role": "system", "content": system},
                   {"role": "user", "content": user}], "temperature": .2}
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        url = cfg["base_url"] + "/chat/completions"
        headers = {"Authorization": f"Bearer {cfg['api_key']}"}
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=(10, 180))
        if not response.ok:
            # 不把可能包含 URL/凭据的 requests 异常回显给浏览器。
            detail = response.json().get("error", {})
            message = detail.get("message", "") if isinstance(detail, dict) else str(detail)
            raise RuntimeError(f"模型请求失败（HTTP {response.status_code}）：{message[:300]}".replace(cfg["api_key"], "<已隐藏>"))
        result = response.json()
        if cfg["provider"] == "gemini":
            return "".join(part.get("text", "") for part in result["candidates"][0]["content"]["parts"])
        return result["choices"][0]["message"]["content"]
    except requests.RequestException:
        raise RuntimeError("模型连接失败或超时，请检查统一模型地址和网络。") from None


def teacher(question: str, context: str) -> str:
    return chat("你是严谨的中小学教师。只根据给定教材证据回答；若证据不足就明确说明。",
                f"教材证据：\n{context}\n\n学生问题：{question}")

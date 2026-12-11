"""模型结构化输出：严格解析、代码围栏兼容、有限格式修正重试。"""
from __future__ import annotations

import json
import re
from typing import Callable

from . import ai


def parse_object(raw: str) -> dict:
    text = raw.strip().lstrip("\ufeff")
    if text.startswith("```"):
        match = re.fullmatch(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL | re.IGNORECASE)
        if match:
            text = match.group(1).strip()
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("输出根节点必须是JSON对象")
    return value


def request_object(system: str, user: str, label: str, validate: Callable | None = None, *, chat: Callable | None = None):
    error = ""
    for attempt in range(3):
        correction = (f"\n上次输出未通过校验：{error}。请重新根据原资料生成完整JSON。所有属性名使用双引号，"
                      "禁止尾逗号、注释、单引号和JSON之外的说明。" if attempt else "")
        raw = (chat or ai.chat)(system + correction, user, json_mode=True)
        try:
            value = parse_object(raw)
            return validate(value) if validate else value
        except (ValueError, TypeError, KeyError) as exc:
            # 只回传校验信息，不把可能包含教材/凭据的整段输出写入错误日志。
            error = str(exc)[:400]
    raise ValueError(f"{label}：模型输出连续3次未通过校验：{error}")

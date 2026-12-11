"""Run the isolated Node.js Pi SDK worker with the application's model configuration."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess

from . import ai


def chat(system: str, user: str, json_mode: bool = False) -> str:
    config = ai.get_config(False)
    if not config["configured"]:
        raise RuntimeError("请先在模型配置中设置统一模型。")
    worker = Path(os.environ["TCHMATERIAL_PI_AGENT_DIR"]) if "TCHMATERIAL_PI_AGENT_DIR" in os.environ else Path(__file__).resolve().parents[3] / "pi-agent"
    custom = config.get("skill_directory", "")
    skill_directory = str(ai.resolve_skill_directory(custom)) if custom else None
    try:
        result = subprocess.run(
            ["node", str(worker / "generate.mjs")],
            input=json.dumps({"config": config, "system": system, "user": user, "skill_directory": skill_directory}, ensure_ascii=False),
            encoding="utf-8", stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=180,
        )
    except OSError:
        raise RuntimeError("无法启动课件生成器，请检查 Node.js 和 Pi SDK 安装。") from None
    except subprocess.TimeoutExpired:
        raise RuntimeError("课件生成超时，请检查模型地址和网络后重试。") from None
    if result.returncode or not result.stdout.strip():
        raise RuntimeError("Pi 课件生成失败，请检查模型配置及接口的流式输出支持。")
    return result.stdout

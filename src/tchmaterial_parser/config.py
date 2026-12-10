# -*- coding: utf-8 -*-
# Docker 数据目录中的 JSON 配置读写与登录凭据维护
#
# 鉴权相关三项：
# - access_token：X-ND-AUTH 的 MAC id，也用于 Authorization: Bearer
# - mac_key：官网 HMAC 密钥；没有它就只能生成占位头
# - token_diff：官网 Fe(diff) 的时钟差（毫秒），只影响 nonce 时间戳
# 不要把 refresh_token 写入配置。旧用户可能只有 AccessToken 注册表值，加载时 mac_key 为空是正常的。

import json, os
from pathlib import Path

from .auth import TokenCredentials, parse_token_input
from .network import headers
from .platform_utils import print_error

access_token: str | None = None
mac_key: str | None = None
token_diff: int = 0 # 与 UC Token JSON 的 diff 对应，单位毫秒

CONFIG_KEYS = {"access_token", "mac_key", "token_diff", "theme"}

def config_file_path() -> Path:
    return Path.home() / ".config" / "tchMaterial-parser" / "data.json"

def config_location() -> str:
    return "已保存至 Docker 数据目录。"

def load_config() -> dict[str, str]: # 读取本地存储的配置
    config: dict[str, str] = {}

    try:
        target_file = config_file_path() # 在其他平台上，从 JSON 文件读取
        if not target_file or not os.path.exists(target_file): # 文件不存在表示尚未保存过配置
            return {}
        with open(target_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            print_error(TypeError("配置文件的根节点必须是对象"))
            return {}
        for name in CONFIG_KEYS:
            if name not in data:
                continue
            value = data[name]
            if not isinstance(value, str):
                print_error(TypeError(f"配置项 {name} 必须是字符串"))
                continue
            config[name] = value
        return config
    except Exception as e:
        print_error(e)
        return {}

def save_config(**updates: str) -> None: # 保存配置，并与已有配置合并
    target_file = config_file_path() # 在其他平台上，写入 JSON 文件
    data = load_config() # 先读取已有配置，避免覆盖其他配置项
    data.update(updates)
    os.makedirs(os.path.dirname(target_file), exist_ok=True)
    with open(target_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def apply_static_headers() -> None:
    """更新全局占位头。私有下载不要用这份 X-ND-AUTH，应走 network.request_headers。"""
    headers["Authorization"] = f"Bearer {access_token or '0'}"
    headers["X-ND-AUTH"] = f'MAC id="{access_token or "0"}",nonce="0",mac="0"'

def apply_credentials(credentials: TokenCredentials) -> None:
    """写入内存中的凭据并刷新占位头。空 access_token 视为未登录。"""
    global access_token, mac_key, token_diff
    access_token = credentials.access_token or None
    mac_key = credentials.mac_key
    token_diff = credentials.diff
    apply_static_headers()

def load_access_token(config: dict[str, str]) -> None: # 从已读取的配置中加载登录凭据
    token = config.get("access_token") or ""
    stored_mac = config.get("mac_key") or ""
    try:
        stored_diff = int(config.get("token_diff") or 0)
    except ValueError:
        stored_diff = 0
    apply_credentials(TokenCredentials(token, stored_mac or None, stored_diff))

def set_access_token(raw: str) -> str: # 校验三项 JSON 并保存；空内容则清除已保存的登录凭据
    credentials = parse_token_input(raw)
    apply_credentials(credentials)
    save_config(
        access_token=credentials.access_token,
        mac_key=credentials.mac_key or "",
        token_diff=str(credentials.diff),
    )
    if not credentials.access_token:
        return f"登录凭据已清除。\n{config_location()}"
    return f"登录凭据已保存！\n{config_location()}"

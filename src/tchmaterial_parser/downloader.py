# -*- coding: utf-8 -*-
"""Docker/Web 下载引擎：鉴权请求、路径分配、断点清理与 PDF 书签。"""

from __future__ import annotations

import os
import re
import threading
import time
import traceback
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from xml.etree import ElementTree

from requests import RequestException

from . import config
from .api import ResourceInfo
from .bookmarks import add_bookmarks
from .network import REQUEST_TIMEOUT, request_headers, session
from .platform_utils import print_error

PRIVATE_DOWNLOAD_HOSTS = tuple(f"r{index}-ndr-private.ykt.cbern.com.cn" for index in range(1, 4))
_400_RETRY_DELAYS = (1.0, 3.0)
_MIN_REQUEST_INTERVAL = 0.2
_download_slots = threading.BoundedSemaphore(3)
_rate_lock = threading.Lock()
_last_request_at = 0.0


class DownloadStopped(Exception):
    """用户主动停止下载。"""


def redact_access_token(text: str) -> str:
    """隐藏异常文本和 URL 中可能存在的登录凭据。"""
    text = re.sub(r"([?&]accessToken=)[^&\s'\"]+", r"\1<已隐藏>", text, flags=re.IGNORECASE)
    for secret in (config.access_token, config.mac_key):
        if secret:
            text = text.replace(secret, "<已隐藏>")
    return text


def download_mirror_urls(url: str) -> list[str]:
    """按原地址优先生成私有 CDN 镜像；普通地址保持不变。"""
    parts = urlsplit(url)
    hostname = parts.hostname or ""
    if hostname not in PRIVATE_DOWNLOAD_HOSTS:
        return [url]
    hosts = [hostname, *(host for host in PRIVATE_DOWNLOAD_HOSTS if host != hostname)]
    return [urlunsplit((parts.scheme, host, parts.path, parts.query, parts.fragment)) for host in hosts]


def _pace_request() -> None:
    global _last_request_at
    if _MIN_REQUEST_INTERVAL <= 0:
        return
    with _rate_lock:
        wait = _MIN_REQUEST_INTERVAL - (time.monotonic() - _last_request_at)
        if wait > 0:
            time.sleep(wait)
        _last_request_at = time.monotonic()


def request_download(url: str, cancel: threading.Event | None = None):
    """请求资源；400 时同地址退避重试，其他服务器错误按顺序切换镜像。"""
    attempted_urls: list[str] = []
    last_response = None
    last_exception: RequestException | None = None
    stop_event = cancel or threading.Event()

    for candidate_url in download_mirror_urls(url):
        attempted_urls.append(candidate_url)
        retry = 0
        while True:
            if stop_event.is_set():
                if last_response is not None:
                    last_response.close()
                raise DownloadStopped()
            try:
                _pace_request()
                response = session.get(
                    candidate_url,
                    headers=request_headers(candidate_url),
                    stream=True,
                    timeout=REQUEST_TIMEOUT,
                )
            except RequestException as error:
                last_exception = error
                break

            if last_response is not None:
                last_response.close()
            last_response = response
            if response.ok:
                return response, attempted_urls
            if response.status_code in (401, 403):
                return response, attempted_urls
            if response.status_code == 400:
                if retry < len(_400_RETRY_DELAYS):
                    response.close()
                    stop_event.wait(_400_RETRY_DELAYS[retry])
                    retry += 1
                    continue
                return response, attempted_urls
            break

    if last_response is not None:
        return last_response, attempted_urls
    if last_exception is not None:
        raise RuntimeError(redact_access_token(str(last_exception))) from None
    raise RuntimeError("没有可用的下载地址")


def storage_error_code(response) -> str | None:
    try:
        root = ElementTree.fromstring(response.content)
        return root.findtext("Code")
    except (AttributeError, ElementTree.ParseError, TypeError):
        return None


def download_failure_reason(response, attempted_urls: list[str]) -> str:
    status_code = response.status_code
    error_code = storage_error_code(response)
    reason = f"服务器返回 HTTP 状态码 {status_code}"
    if error_code:
        reason += f"（{error_code}）"
    if status_code in (401, 403):
        reason += "，Access Token 可能已过期或无效，请重新设置" if config.access_token else "，该资源需要有效的 Access Token，请先设置"
    elif status_code == 400 and error_code == "InvalidArgument":
        reason += "，私有资源暂时无法访问。请稍后重试；若持续失败，请重新设置 Access Token" if config.access_token else "，该私有资源需要有效的 Access Token，请先设置"
    if len(attempted_urls) > 1:
        reason += f"，已尝试 {len(attempted_urls)} 个下载镜像"
    return reason


_INVALID_FILENAME_REPLACEMENTS = str.maketrans({
    "<": "＜", ">": "＞", ":": "：", '"': "＂", "/": "／",
    "\\": "＼", "|": "｜", "?": "？", "*": "＊",
})
_CONTROL_FILENAME_CHARS = re.compile(r"[\x00-\x1f]")
_WINDOWS_RESERVED_NAMES = frozenset({
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(10)),
    *(f"LPT{i}" for i in range(10)),
})


def sanitize_filename(filename: str) -> str:
    filename = _CONTROL_FILENAME_CHARS.sub("_", filename.translate(_INVALID_FILENAME_REPLACEMENTS)).rstrip(" .")
    if not filename:
        return "download"
    stem, extension = os.path.splitext(filename)
    return f"_{stem}{extension}" if stem.upper() in _WINDOWS_RESERVED_NAMES else filename


def download_filename(resource: ResourceInfo) -> str:
    return sanitize_filename(f"{resource.title or 'download'}.{resource.file_format}")


def filename_key(filename: str) -> str:
    return os.path.normcase(filename).casefold()


def allocate_download_paths(resources: list[ResourceInfo], directory: str) -> list[str]:
    """提前分配唯一目标路径，避免并发任务共用同一个临时文件。"""
    base_filenames = [download_filename(resource) for resource in resources]
    base_counts = Counter(filename_key(filename) for filename in base_filenames)
    edition_filenames = []
    for resource, filename in zip(resources, base_filenames):
        if base_counts[filename_key(filename)] > 1 and resource.edition:
            filename = sanitize_filename(f"[{resource.edition}] {filename}")
        edition_filenames.append(filename)

    reserved_paths: set[str] = set()
    allocated_paths = []
    for resource, filename in zip(resources, edition_filenames):
        subdirectory = os.path.join(directory, *(sanitize_filename(part) for part in resource.relative_dir))
        candidate = os.path.join(subdirectory, filename)
        stem, extension = os.path.splitext(candidate)
        sequence = 2
        while filename_key(candidate) in reserved_paths or os.path.exists(f"{candidate}.tmp"):
            candidate = f"{stem} ({sequence}){extension}"
            sequence += 1
        reserved_paths.add(filename_key(candidate))
        allocated_paths.append(candidate)
    return allocated_paths


def create_download_state(url: str, save_path: str) -> dict:
    return {
        "download_url": url,
        "save_path": save_path,
        "downloaded_size": 0,
        "total_size": 0,
        "finished": False,
        "failed_reason": None,
        "stopped": False,
        "phase": "排队中",
        "cancel": threading.Event(),
        "speed": 0,
        "error_details": None,
    }


def download_file(url: str, save_path: str, chapters: list[dict] | None = None, current_state: dict | None = None) -> dict:
    """下载一个资源到临时文件，成功后原子替换目标文件，并返回实时状态。"""
    state = current_state or create_download_state(url, save_path)
    temp_path = f"{save_path}.tmp"
    temp_created = False

    def check_stopped() -> None:
        if state["cancel"].is_set():
            raise DownloadStopped()

    response = None
    try:
        check_stopped()
        with _download_slots:
            state["phase"] = "正在连接"
            response, attempted_urls = request_download(url, state["cancel"])
            check_stopped()
            if not response.ok:
                state["failed_reason"] = download_failure_reason(response, attempted_urls)
            else:
                try:
                    total = max(0, int(response.headers.get("Content-Length", 0)))
                except (TypeError, ValueError):
                    total = 0
                state["total_size"] = 0 if response.headers.get("Content-Encoding") else total
                state["phase"] = "下载中"
                sampled_at = time.monotonic()
                sampled_size = 0
                Path(save_path).parent.mkdir(parents=True, exist_ok=True)
                with open(temp_path, "xb") as file:
                    temp_created = True
                    chunk_size = 131072 if state["total_size"] < 20971520 else 262144 if state["total_size"] < 52428800 else 524288
                    for chunk in response.iter_content(chunk_size=chunk_size):
                        check_stopped()
                        if not chunk:
                            continue
                        file.write(chunk)
                        state["downloaded_size"] += len(chunk)
                        now = time.monotonic()
                        if now - sampled_at >= 0.5:
                            state["speed"] = (state["downloaded_size"] - sampled_size) / (now - sampled_at)
                            sampled_at, sampled_size = now, state["downloaded_size"]
                check_stopped()
                if state["total_size"] and state["downloaded_size"] != state["total_size"]:
                    state["failed_reason"] = f"文件下载不完整，需下载 {state['total_size']} 字节，实际下载 {state['downloaded_size']} 字节"
                else:
                    if chapters:
                        state["phase"] = "写入书签"
                        add_bookmarks(temp_path, chapters)
                    check_stopped()
                    os.replace(temp_path, save_path)
                    temp_created = False
    except DownloadStopped:
        state["stopped"] = True
    except Exception as error:
        if state["cancel"].is_set():
            state["stopped"] = True
        else:
            print_error(RuntimeError(redact_access_token(str(error))))
            state["failed_reason"] = redact_access_token(f"无法完成下载：{error}")
            state["error_details"] = redact_access_token(traceback.format_exc().rstrip())
    finally:
        if temp_created:
            try:
                os.remove(temp_path)
            except OSError as error:
                cleanup_error = redact_access_token(f"无法清理临时文件：{error}")
                state["failed_reason"] = f"{state['failed_reason'] or ''}\n{cleanup_error}".strip()
        if response is not None:
            try:
                response.close()
            except Exception as error:
                print_error(RuntimeError(redact_access_token(str(error))))
        state["speed"] = 0
        state["finished"] = True
    return state

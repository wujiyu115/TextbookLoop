import json
from pathlib import Path
import shutil
import subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from src.tchmaterial_parser.learning import pi_agent


@pytest.mark.parametrize(("provider", "custom_skill"), [("openai", False), ("gemini", False), ("openai", True)])
def test_sdk_loads_skill_and_streams_without_tools(provider, custom_skill, monkeypatch, tmp_path):
    worker = Path(__file__).resolve().parents[1] / "pi-agent"
    if not shutil.which("node") or not (worker / "node_modules" / "@earendil-works" / "pi-coding-agent").is_dir():
        pytest.skip("install Node.js and run npm ci in pi-agent to test the Pi SDK")
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append((self.path, self.headers, payload))
            answer = '{"scenes":[]}'
            if provider == "gemini":
                reply = {"candidates": [{"content": {"role": "model", "parts": [{"text": answer}]}, "finishReason": "STOP"}]}
            else:
                reply = {"id": "test", "object": "chat.completion.chunk", "choices": [
                    {"index": 0, "delta": {"content": answer}, "finish_reason": "stop"}]}
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(f"data: {json.dumps(reply)}\n\n".encode())
            if provider == "openai":
                self.wfile.write(b"data: [DONE]\n\n")

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        config = {"provider": provider, "base_url": f"http://127.0.0.1:{server.server_port}/v1/",
                  "model": "mock-model", "api_key": "test-key", "configured": True}
        if custom_skill:
            folder = tmp_path / "my-visual-lesson"
            folder.mkdir()
            (folder / "SKILL.md").write_text("---\nname: my-visual-lesson\ndescription: Custom lesson guide.\n---\n\n自定义图解规则", encoding="utf-8")
            config["skill_directory"] = str(folder)
        monkeypatch.setattr(pi_agent.ai, "get_config", lambda public: config)
        monkeypatch.setenv("TCHMATERIAL_PI_AGENT_DIR", str(worker))
        run = subprocess.run
        monkeypatch.setattr(pi_agent.subprocess, "run", lambda *args, **kwargs: run(*args, **(kwargs | {"timeout": 10})))
        try:
            assert json.loads(pi_agent.chat("只返回 JSON", "某一课的教材正文")) == {"scenes": []}
        finally:
            server.shutdown()
            thread.join()

    [(url, headers, payload)] = requests
    if provider == "gemini":
        assert url.startswith("/v1/models/mock-model:streamGenerateContent")
        assert headers["x-goog-api-key"] == "test-key"
    else:
        assert url == "/v1/chat/completions" and payload["model"] == "mock-model" and payload["stream"]
        assert headers["Authorization"] == "Bearer test-key"
    assert not payload.get("tools")
    prompt = json.dumps(payload, ensure_ascii=False)
    skill = "my-visual-lesson" if custom_skill else "teaching-animation"
    assert f'skill name=\\"{skill}\\"' in prompt
    texts = ("自定义图解规则",) if custom_skill else ("面积拆分", "时间·速度·路程", "两位数乘法")
    for text in (*texts, "某一课的教材正文"):
        assert text in prompt
    assert "test-key" not in prompt

# 贡献者指南

感谢帮助改进本项目。本项目面向真实用户，请让每次改动保持清晰、可验证，并尊重国家中小学智慧教育平台及相关权利人的资源版权。

## 开始之前

- 提交问题前请搜索已有 Issue 与 Pull Request。
- Bug 报告请提供复现步骤、容器日志、镜像版本和浏览器信息，界面问题最好附截图。
- 不要在 Issue、提交信息、代码或日志中公开 Access Token。

## 技术栈

本项目只提供 Docker 版：

- Python 3.10+；
- FastAPI + Uvicorn 后端；
- React 18 + TypeScript + Vite 前端；
- Tailwind CSS、Radix UI/shadcn 组件、TanStack Query、React Router 与 Lucide 图标；
- `/data` 挂载目录持久化教材、记录、设置和凭据。

桌面端、Tkinter、PyInstaller 和原生安装包不再属于项目范围。

## 本地开发

```bash
python -m pip install -e . pytest flake8
npm --prefix pi-agent ci  # 为课件生成安装 Pi SDK，需要 Node.js >= 22.19
python -m tchmaterial_parser.web --reload
```

默认访问 `http://127.0.0.1:8080`。开发产生的临时文件统一放在 `.tmp/`。

## 测试与检查

```bash
python -m pytest
python -m flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics
docker build -t textbookloop .
```

修改容器入口、依赖、静态资源或数据路径时，还应运行镜像并检查：

```bash
docker run --rm -d --name textbookloop-test -p 18080:8080 textbookloop
curl -fsS http://127.0.0.1:18080/api/health
docker rm -f textbookloop-test
```

## 代码与界面约定

- 兼容 Python 3.10，使用 4 空格、`snake_case` 和双引号。
- 优先最小修复，复用已有解析、鉴权、下载和存储逻辑。
- UI 修改必须检查桌面/移动布局以及浅色/深色模式。
- 界面文案直接面向用户，避免实现细节和需求描述式表达。
- 所有持久化数据都必须位于可配置的数据目录中，容器镜像内不得保存用户凭据。
- 未被 `.gitignore` 忽略的文件不得包含明文 Access Token 等敏感数据。

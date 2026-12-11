<div align="center">

<img src="./assets/logo.svg" alt="TextbookLoop Logo" width="112" />

# TextbookLoop

从教材到练习与复习的自托管学习工作台 · Docker 版

[![Docker](https://img.shields.io/badge/Docker-amd64%20%7C%20arm64-2496ED?logo=docker&logoColor=white)](https://github.com/wujiyu115/TextbookLoop/pkgs/container/textbookloop)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/github/license/happycola233/tchMaterial-parser)](./LICENSE)

</div>

## ✨ 功能

- 按学段、学科、版本逐层浏览电子课本与自主学习课件
- 搜索、批量解析和下载 PDF、音频等资源
- 下载队列、实时进度、失败原因和历史记录
- PDF 章节书签、教材封面预览与浏览器内查看
- 从教材提取知识点，生成课件、图解和练习
- 记录错题，按知识点安排复习
- Access Token 本地持久化，支持私有资源鉴权
- 采用与本机 StreamCap 当前版本一致的 React + TypeScript + Vite + Tailwind + Radix/shadcn 技术栈
- 复用 StreamCap 的桌面侧栏、移动底栏、卡片、明暗主题和响应式布局模式
- 自动适配浅色/深色模式，支持桌面与移动浏览器

> 本仓库只提供 Docker 部署方式，不再提供 Windows、macOS、Linux 桌面程序或 PyInstaller 构建产物。

## 🐳 快速开始

### Docker Compose

编辑仓库内的 `docker-compose.yml`，把宿主机数据目录改成你的实际路径，然后运行：

```bash
docker compose up -d
```

默认访问地址为 `http://<主机地址>:6109`。

### Docker CLI

```bash
docker run -d \
  --name TextbookLoop \
  -p 8080:8080 \
  -e TZ=Asia/Shanghai \
  -e PUID=1000 \
  -e PGID=1000 \
  -v /path/to/textbookloop-data:/data \
  --restart unless-stopped \
  ghcr.io/wujiyu115/textbookloop:latest
```

启动后访问 `http://<主机地址>:8080`。镜像提供 `linux/amd64` 与 `linux/arm64`。

## 📦 数据目录

容器内所有持久化数据都位于 `/data`：

```text
/data/
├── downloads/       # 已下载教材
├── records.json     # 下载记录
├── settings.json    # Web 设置
├── thumbnails/      # PDF 封面缓存
└── .config/tchMaterial-parser/data.json  # 登录凭据
```

删除或更新容器前，请确保 `/data` 已挂载到宿主机。也可以把 `/data/downloads` 单独挂载到大容量磁盘。

## ⚙️ 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `PORT` | `8080` | 容器内监听端口 |
| `TZ` | `Asia/Shanghai` | 容器时区 |
| `PUID` | `0` | 写入挂载目录时使用的用户 ID |
| `PGID` | `0` | 写入挂载目录时使用的用户组 ID |
| `TCHMATERIAL_DATA_DIR` | `/data` | 数据根目录，通常无需修改 |

如果宿主机挂载目录不允许容器写入，请把 `PUID`、`PGID` 设置为该目录属主的 UID/GID。

## 🔑 Access Token

公开教材通常无需登录。下载私有资源时，在网页「设置」中按引导获取并保存凭据 JSON。凭据只写入 `/data`，接口不会回显明文，也不会上传到项目服务器。

Access Token 通常有时效；出现 401、403 或持续的私有资源 400 错误时，请重新获取。

## 🔒 网络安全

应用默认不提供账号密码登录。任何能访问映射端口的人都可以浏览和下载资源，因此：

- 建议只在可信内网中运行；
- 不要把端口直接暴露到公网；
- 公网访问请使用带身份验证的反向代理，如 Authelia、Cloudflare Access 或 Nginx Basic Auth。

## 🎬 教学动画图解

制作内容时，点击「进入制作后台」。在「模型配置」设置模型，在「知识点审核」发布教材知识点，再到「课件与练习制作」生成草稿。可编辑学习目标和场景标题，预览动画与随堂检查，然后点击「发布课件和大纲」。题目在同一页逐题审核发布。已有课件草稿也可以直接预览和发布。

学习者从「今日学习」进入「课件与大纲」，可阅读已发布内容、播放图解并进入对应知识点的练习。「错题与复习」支持回看讲解和重做；订正后，在到期复习中独立答对即可巩固。大纲可下载为 Markdown，离线 HTML 可播放动画并展开随堂答案，ZIP 资源包包含这两份文件和课件 JSON。制作后台和学习区共用同一个家庭自托管实例，当前入口切换无需登录。

学习区的「AI 对话」支持独立会话和历史问答。输入主题后可直接提问，或点击「生成课件」制作带动画图解的自定义课件。生成结果可从对话或历史问答打开，也可导出大纲和离线课件。会话和课件随学习数据库保存在 `/data`。

「模型配置 → 课件 Skill 目录」可填写服务端的自定义技能目录。Docker 环境可将技能放在数据挂载内，例如 `/data/skills/teaching-animation/SKILL.md`，并填入 `/data/skills`。也可直接填写含 `SKILL.md` 的目录，支持可选的 `references/examples.json`。留空使用镜像内置的教学 Skill。

课件生成通过 Pi Agent SDK 加载 [`teaching-animation`](pi-agent/skills/teaching-animation/SKILL.md) 技能，参考随包的路程和两位数乘法示例。SDK 不开放工具，只返回图形和步骤数据。课件复用统一模型配置，不需要另行登录 Pi；模型接口须支持流式输出（OpenAI 兼容 Chat Completions 或 Gemini `streamGenerateContent`）。知识分析与题目生成仍使用原有接口。

## 🛠️ 开发与验证

日常运行只支持 Docker。开发者可分别启动 FastAPI 与 Vite：

```bash
python -m pip install -e . pytest flake8
# 图解生成需要 Node.js >= 22.19；Docker 镜像已内置依赖。
npm --prefix pi-agent ci
python -m tchmaterial_parser.web --reload

cd frontend
npm install
npm run dev
```

提交前执行：

```bash
python -m pytest
python -m flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics
cd frontend && npm run build
docker build -t textbookloop .
```

容器服务入口为 `python -m tchmaterial_parser.web`，健康检查为 `GET /api/health`。

## ⚖️ 免责声明

本工具仅用于学习与技术研究。下载和使用资源时，请遵守国家中小学智慧教育平台的服务条款及相关法律法规，尊重资源版权，勿将下载内容用于商业用途或未经授权的传播。

## 📜 许可证

项目采用 [MIT License](./LICENSE)。第三方资源许可见 [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md)。

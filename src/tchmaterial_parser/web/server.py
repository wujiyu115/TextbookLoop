# -*- coding: utf-8 -*-
"""Docker 版 FastAPI 应用：提供 API 并托管 React SPA。"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

from .. import __version__
from . import jobs
from .api import router
from ..learning.api import router as learning_router
from ..learning import assistant
from ..learning import db as learning_db
from ..learning import jobs as learning_jobs
from .paths import ensure_dirs

logger = logging.getLogger("tchmaterial.web")
FRONTEND_DIR = Path(os.getenv("TCHMATERIAL_FRONTEND_DIR", Path(__file__).resolve().parents[3] / "frontend" / "dist"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_dirs()
    jobs.manager.recover_interrupted()
    learning_db.initialize()
    learning_jobs.recover()
    assistant.recover()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logger.info("TextbookLoop %s 已启动", __version__)
    try:
        yield
    finally:
        jobs.manager.shutdown()


def create_app(frontend_dir: Path | None = None) -> FastAPI:
    app = FastAPI(
        title="TextbookLoop",
        description="自托管教材学习工作台：教材下载、知识点分析、练习与复习。",
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.include_router(router)
    app.include_router(learning_router)
    dist = frontend_dir or FRONTEND_DIR

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if not dist.is_dir():
            return JSONResponse({"detail": "前端尚未构建，请先在 frontend 目录执行 npm run build", "version": __version__}, status_code=500)
        target = (dist / full_path).resolve()
        try:
            target.relative_to(dist.resolve())
        except ValueError:
            return JSONResponse({"detail": "非法路径"}, status_code=400)
        if full_path and target.is_file():
            return FileResponse(target)
        return FileResponse(dist / "index.html", media_type="text/html; charset=utf-8")

    return app


app = create_app()

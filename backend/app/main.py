"""创建 FastAPI 应用，注册中间件、路由和数据库生命周期。"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .database import init_db
from .routers import chat, documents, history, memories, tools


@asynccontextmanager
async def lifespan(app: FastAPI):
    """在应用启动时创建持久化目录和数据库表。"""

    get_settings().ensure_directories()
    init_db()
    yield


settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.frontend_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(history.router)
app.include_router(tools.router)
app.include_router(memories.router)
app.mount("/uploads/images", StaticFiles(directory=settings.memory_image_dir), name="memory-images")


@app.get("/health")
def health():
    """返回后端健康状态，供本地检查和容器探针使用。"""

    return {
        "status": "ok",
        "message": "enterprise rag agent backend is running",
    }

"""配置 SQLAlchemy 引擎、会话工厂和数据库初始化流程。"""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    """所有 SQLAlchemy ORM 模型共享的声明式基类。"""

    pass


settings = get_settings()
engine = create_engine(
    f"sqlite:///{settings.sqlite_db_path.as_posix()}",
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db() -> None:
    """导入 ORM 模型并创建当前数据库中尚不存在的表。"""

    # 延迟导入可避免 database 与 models 在模块加载阶段形成循环依赖。
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db():
    """为 FastAPI 请求提供数据库会话，并在请求结束后可靠关闭。"""

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

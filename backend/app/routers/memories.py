"""提供文字、图片、敏感记忆入库和统一搜索接口。"""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..memory_crypto import MemorySecretConfigurationError, get_memory_cipher
from ..memory_service import MemoryService
from ..models import KnowledgeItem
from ..schemas import (
    MemoryCreateResponse,
    MemoryItemResponse,
    MemorySearchResult,
    MemoryUpdateRequest,
    SecretMemoryRequest,
    SecretRevealResponse,
    TextMemoryRequest,
)


router = APIRouter(prefix="/api/memories", tags=["memories"])
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024


@router.get("", response_model=list[MemoryItemResponse])
def list_memory_items(db: Session = Depends(get_db)):
    """返回知识库总览需要的全部文字、图片和敏感条目。"""

    try:
        return MemoryService(db).list_items()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"读取知识条目失败：{exc}") from exc


@router.post("/text", response_model=MemoryCreateResponse)
def create_text_memory(request: TextMemoryRequest, db: Session = Depends(get_db)):
    """创建普通文字记忆；敏感内容必须使用专用接口。"""

    if request.is_sensitive:
        raise HTTPException(
            status_code=400,
            detail="敏感内容请使用 /api/memories/secret 接口加密入库",
        )
    try:
        item = MemoryService(db).create_text(request.title, request.content, request.tags)
        return {
            "id": item.id,
            "item_type": item.item_type,
            "title": item.title,
            "preview_url": None,
            "message": "文字记忆入库成功",
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"文字记忆入库失败：{exc}") from exc


@router.post("/secret", response_model=MemoryCreateResponse)
def create_secret_memory(request: SecretMemoryRequest, db: Session = Depends(get_db)):
    """加密敏感明文，并仅向量化安全描述字段。"""

    try:
        # 先校验 Fernet 配置，避免向量服务初始化错误遮住密钥缺失提示。
        get_memory_cipher()
        item = MemoryService(db).create_secret(
            request.title,
            request.secret_content,
            request.note,
            request.tags,
            request.secret_hint,
        )
        return {
            "id": item.id,
            "item_type": item.item_type,
            "title": item.title,
            "preview_url": None,
            "message": "敏感记忆已加密入库",
        }
    except MemorySecretConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"敏感记忆入库失败：{exc}") from exc


@router.post("/image", response_model=MemoryCreateResponse)
def create_image_memory(
    file: UploadFile = File(...),
    title: str = Form(...),
    note: str = Form(""),
    tags: str = Form(""),
    db: Session = Depends(get_db),
):
    """保存图片并将标题、备注和标签作为可搜索文本入库。"""

    original_name = Path(file.filename or "").name
    extension = Path(original_name).suffix.lower()
    if extension not in IMAGE_EXTENSIONS:
        raise HTTPException(status_code=400, detail="仅支持 png、jpg、jpeg、webp 图片")

    stored_path: Path | None = None
    try:
        content = file.file.read(MAX_IMAGE_BYTES + 1)
        if len(content) > MAX_IMAGE_BYTES:
            raise ValueError("图片大小不能超过 10 MB")
        mime_type = _detect_image_mime(content)
        if mime_type is None or not _extension_matches_mime(extension, mime_type):
            raise ValueError("图片内容与扩展名不匹配或文件已损坏")

        settings = get_settings()
        stored_name = f"{uuid.uuid4().hex}{extension}"
        stored_path = settings.memory_image_dir / stored_name
        stored_path.write_bytes(content)
        preview_url = f"/uploads/images/{stored_name}"
        item = MemoryService(db).create_image(
            title=title,
            note=note,
            tags=[value.strip() for value in tags.replace("，", ",").split(",")],
            file_path=str(stored_path),
            preview_url=preview_url,
            mime_type=mime_type,
            size_bytes=len(content),
        )
        return {
            "id": item.id,
            "item_type": item.item_type,
            "title": item.title,
            "preview_url": item.preview_url,
            "message": "图片备注入库成功",
        }
    except ValueError as exc:
        if stored_path is not None:
            stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        if stored_path is not None:
            stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"图片备注入库失败：{exc}") from exc
    finally:
        file.file.close()


@router.get("/search", response_model=list[MemorySearchResult])
def search_memories(
    q: str = Query(min_length=1, max_length=10000),
    top_k: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """统一搜索上传文档切片、文字记忆、图片备注和敏感描述。"""

    try:
        return MemoryService(db).search(q, top_k)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"统一搜索失败：{exc}") from exc


@router.get("/secret/{item_id}/reveal", response_model=SecretRevealResponse)
def reveal_secret_memory(item_id: int, db: Session = Depends(get_db)):
    """在前端二次确认后解密指定敏感记忆。"""

    try:
        get_memory_cipher()
        return MemoryService(db).reveal_secret(item_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except MemorySecretConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"敏感内容解密失败：{exc}") from exc


@router.put("/{item_id}", response_model=MemoryItemResponse)
def update_memory_item(
    item_id: int,
    request: MemoryUpdateRequest,
    db: Session = Depends(get_db),
):
    """更新知识条目及其向量；敏感正文仅在明确提供时替换。"""

    try:
        item = db.get(KnowledgeItem, item_id)
        if item is not None and item.item_type == "secret":
            get_memory_cipher()
        service = MemoryService(db)
        updated = service.update_item(
            item_id=item_id,
            title=request.title,
            content=request.content,
            note=request.note,
            tags=request.tags,
            secret_hint=request.secret_hint,
            secret_content=request.secret_content,
        )
        return service.serialize_overview_item(updated)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except MemorySecretConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"更新知识条目失败：{exc}") from exc


@router.delete("/{item_id}")
def delete_memory_item(item_id: int, db: Session = Depends(get_db)):
    """删除知识条目、对应向量和图片文件。"""

    try:
        MemoryService(db).delete_item(item_id)
        return {"message": "knowledge item deleted", "item_id": item_id}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"删除知识条目失败：{exc}") from exc


def _detect_image_mime(content: bytes) -> str | None:
    """根据文件签名识别允许的图片类型。"""

    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    return None


def _extension_matches_mime(extension: str, mime_type: str) -> bool:
    """确认扩展名与文件签名识别结果一致。"""

    expected = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }
    return expected.get(extension) == mime_type

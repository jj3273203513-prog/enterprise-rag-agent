"""提供文档上传索引、列表查询和删除接口。"""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..document_loader import SUPPORTED_EXTENSIONS, DocumentLoadError, load_document
from ..models import DocumentRecord
from ..schemas import DocumentResponse, DocumentUpdateRequest
from ..text_splitter import split_documents
from ..vectorstores import get_vector_store


router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("/upload")
def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """保存并解析单个文档，将切片写入向量库和文档表。"""

    original_name = Path(file.filename or "").name
    extension = Path(original_name).suffix.lower()
    if not original_name or extension not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise HTTPException(status_code=400, detail=f"仅支持以下文件类型：{allowed}")

    settings = get_settings()
    stored_path = settings.upload_dir / f"{uuid.uuid4().hex}_{original_name}"
    record: DocumentRecord | None = None
    try:
        # 先以 UUID 前缀保存原文件，避免同名上传互相覆盖。
        with stored_path.open("wb") as destination:
            shutil.copyfileobj(file.file, destination)
        loaded = load_document(stored_path)
        if not loaded:
            raise DocumentLoadError("文档中没有可索引的有效文本")
        for item in loaded:
            item["metadata"]["file_name"] = original_name
            item["metadata"]["source"] = original_name

        record = DocumentRecord(
            file_name=original_name,
            file_path=str(stored_path),
            file_type=extension[1:],
            chunk_count=0,
        )
        db.add(record)
        db.flush()

        chunks = split_documents(loaded)
        for chunk in chunks:
            chunk["metadata"]["document_id"] = record.id
        if not chunks:
            raise DocumentLoadError("文档切片后没有可索引的有效文本")

        # 文档记录先 flush 获得主键，再把 document_id 写入向量 metadata。
        get_vector_store().add_chunks(chunks)
        record.chunk_count = len(chunks)
        db.commit()
        db.refresh(record)
        return {
            "document_id": record.id,
            "file_name": record.file_name,
            "chunk_count": record.chunk_count,
            "message": "upload and indexing success",
        }
    except (DocumentLoadError, ValueError) as exc:
        # 业务校验失败时同时回滚数据库并清理刚保存的原文件。
        db.rollback()
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        # 外部模型或向量库失败不能留下已提交的文档记录。
        db.rollback()
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"上传或索引失败：{exc}") from exc
    finally:
        file.file.close()


@router.get("", response_model=list[DocumentResponse])
def get_documents(db: Session = Depends(get_db)):
    """按创建时间倒序返回已上传文档列表。"""

    statement = select(DocumentRecord).order_by(DocumentRecord.created_at.desc())
    return list(db.scalars(statement).all())


@router.delete("/{document_id}")
def delete_document(document_id: int, db: Session = Depends(get_db)):
    """删除文档文件、向量切片和数据库记录。"""

    record = db.get(DocumentRecord, document_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文档不存在")
    try:
        # 优先删除向量；若向量库失败则保留数据库记录，便于后续重试。
        get_vector_store().delete_document(document_id)
        Path(record.file_path).unlink(missing_ok=True)
        db.delete(record)
        db.commit()
        return {"message": "document deleted", "document_id": document_id}
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"删除文档失败：{exc}") from exc


@router.put("/{document_id}", response_model=DocumentResponse)
def update_document(
    document_id: int,
    request: DocumentUpdateRequest,
    db: Session = Depends(get_db),
):
    """修改上传文档的展示名称，并同步更新向量 metadata。"""

    record = db.get(DocumentRecord, document_id)
    if record is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    new_name = Path(request.file_name).name.strip()
    if not new_name:
        raise HTTPException(status_code=400, detail="文档名称不能为空")
    old_name = record.file_name
    try:
        get_vector_store().update_document_metadata(document_id, new_name)
        record.file_name = new_name
        db.commit()
        db.refresh(record)
        return record
    except Exception as exc:
        db.rollback()
        try:
            get_vector_store().update_document_metadata(document_id, old_name)
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=f"更新文档名称失败：{exc}") from exc

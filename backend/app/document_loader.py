"""解析 TXT、Markdown、PDF 和 DOCX 文件为统一文档结构。"""

from __future__ import annotations

from pathlib import Path
from typing import Any


SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx"}


class DocumentLoadError(ValueError):
    """表示文档格式、编码或内容解析失败的可读业务异常。"""

    pass


def _item(text: str, path: Path, file_type: str, page: int | None = None) -> dict[str, Any]:
    """构造包含正文和来源元数据的统一文档字典。"""

    metadata: dict[str, Any] = {
        "source": str(path),
        "file_name": path.name,
        "file_type": file_type,
    }
    if page is not None:
        metadata["page"] = page
    return {"text": text.strip(), "metadata": metadata}


def load_document(file_path: str | Path) -> list[dict[str, Any]]:
    """读取指定文档并返回非空文本单元，PDF 会按页保留页码。"""

    path = Path(file_path)
    extension = path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise DocumentLoadError(f"不支持的文件类型：{extension or '无扩展名'}")
    if not path.exists():
        raise DocumentLoadError(f"文件不存在：{path}")

    try:
        if extension in {".txt", ".md"}:
            text = path.read_text(encoding="utf-8-sig").strip()
            return [_item(text, path, extension[1:])] if text else []

        if extension == ".pdf":
            from pypdf import PdfReader

            results = []
            # PDF 按页拆分，确保后续引用可以准确展示原始页码。
            for page_number, page in enumerate(PdfReader(str(path)).pages, start=1):
                text = (page.extract_text() or "").strip()
                if text:
                    results.append(_item(text, path, "pdf", page_number))
            return results

        from docx import Document as DocxDocument

        # DOCX 段落本身没有稳定页码，因此按原顺序合并非空段落。
        paragraphs = [paragraph.text.strip() for paragraph in DocxDocument(str(path)).paragraphs]
        text = "\n\n".join(paragraph for paragraph in paragraphs if paragraph)
        return [_item(text, path, "docx")] if text else []
    except DocumentLoadError:
        raise
    except UnicodeDecodeError as exc:
        raise DocumentLoadError("文本文件编码读取失败，请将文件保存为 UTF-8 编码") from exc
    except Exception as exc:
        # 将底层解析库异常统一转换为用户能够理解的上传错误。
        raise DocumentLoadError(f"读取文件 {path.name} 失败：{exc}") from exc

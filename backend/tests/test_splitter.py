"""验证文档切片过程会保留来源信息并生成稳定标识。"""

from app.text_splitter import split_documents


def test_splitter_preserves_metadata_and_adds_ids():
    """验证长文本被拆分，且每个切片包含 chunk_id 和 stable_id。"""

    documents = [
        {
            "text": "第一段内容。" * 20,
            "metadata": {"source": "demo.txt", "file_name": "demo.txt", "file_type": "txt"},
        }
    ]
    chunks = split_documents(documents, chunk_size=40, chunk_overlap=5)

    assert len(chunks) > 1
    assert chunks[0]["metadata"]["file_name"] == "demo.txt"
    assert chunks[0]["metadata"]["chunk_id"] == 0
    assert len(chunks[0]["metadata"]["stable_id"]) == 32
    assert chunks[0]["text"]

import { useCallback, useEffect, useState } from "react";

import api, { errorMessage, type DocumentItem } from "../api/client";

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [deleting, setDeleting] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await api.get<DocumentItem[]>("/api/documents");
      setDocuments(response.data);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const remove = async (document: DocumentItem) => {
    if (!window.confirm(`确定删除“${document.file_name}”及其向量索引吗？`)) return;
    setDeleting(document.id);
    try {
      await api.delete(`/api/documents/${document.id}`);
      setDocuments((current) => current.filter((item) => item.id !== document.id));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setDeleting(null);
    }
  };

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">DOCUMENT REGISTRY</span>
          <h2>知识库文档</h2>
        </div>
        <button className="ghost-button" onClick={() => void load()}>
          刷新列表
        </button>
      </div>
      <div className="stats-strip">
        <div>
          <span>文档总数</span>
          <strong>{documents.length}</strong>
        </div>
        <div>
          <span>切片总数</span>
          <strong>{documents.reduce((sum, item) => sum + item.chunk_count, 0)}</strong>
        </div>
        <div>
          <span>支持格式</span>
          <strong>4</strong>
        </div>
      </div>
      {error && <div className="alert error">{error}</div>}
      {loading ? (
        <div className="empty-state">正在读取文档列表...</div>
      ) : documents.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">KB</div>
          <strong>知识库还是空的</strong>
          <p>上传第一份 PDF、DOCX、TXT 或 Markdown 文档后，它会出现在这里。</p>
        </div>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>文档</th>
                <th>类型</th>
                <th>切片数</th>
                <th>创建时间</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {documents.map((document) => (
                <tr key={document.id}>
                  <td>
                    <div className="file-cell">
                      <span className="file-type">{document.file_type.toUpperCase()}</span>
                      <div>
                        <strong>{document.file_name}</strong>
                        <small>Document #{document.id}</small>
                      </div>
                    </div>
                  </td>
                  <td>{document.file_type.toUpperCase()}</td>
                  <td>{document.chunk_count}</td>
                  <td>{new Date(document.created_at).toLocaleString("zh-CN")}</td>
                  <td className="align-right">
                    <button
                      className="danger-button"
                      disabled={deleting === document.id}
                      onClick={() => void remove(document)}
                    >
                      {deleting === document.id ? "删除中" : "删除"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

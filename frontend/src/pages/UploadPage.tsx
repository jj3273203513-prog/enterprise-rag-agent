import { FormEvent, useState } from "react";

import api, { errorMessage } from "../api/client";
import UploadPanel from "../components/UploadPanel";

interface UploadResult {
  document_id: number;
  file_name: string;
  chunk_count: number;
  message: string;
}

export default function UploadPage() {
  const [file, setFile] = useState<File | null>(null);
  const [progress, setProgress] = useState(0);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<UploadResult | null>(null);
  const [error, setError] = useState("");

  const upload = async (event: FormEvent) => {
    event.preventDefault();
    if (!file) return;
    setLoading(true);
    setError("");
    setResult(null);
    const form = new FormData();
    form.append("file", file);
    try {
      const response = await api.post<UploadResult>("/api/documents/upload", form, {
        headers: { "Content-Type": "multipart/form-data" },
        // PDF 解析和多批 Embedding 可能超过全局 60 秒超时，上传接口单独放宽到 5 分钟。
        timeout: 300000,
        onUploadProgress: (progressEvent) => {
          if (progressEvent.total) {
            setProgress(Math.round((progressEvent.loaded / progressEvent.total) * 100));
          }
        },
      });
      setResult(response.data);
      setProgress(100);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="narrow-page">
      <section className="panel upload-panel">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">KNOWLEDGE INGESTION</span>
            <h2>添加知识文档</h2>
          </div>
          <span className="step-pill">解析 → 切片 → 向量化</span>
        </div>
        <form onSubmit={upload}>
          <UploadPanel
            file={file}
            onFile={(selected) => {
              setFile(selected);
              setResult(null);
              setError("");
              setProgress(0);
            }}
          />
          {loading && (
            <div className="progress-wrap">
              <div className="progress-label">
                <span>上传并建立索引</span>
                <strong>{progress}%</strong>
              </div>
              <div className="progress-track">
                <div style={{ width: `${progress}%` }} />
              </div>
              <small>文件上传完成后，模型加载和向量化可能还需一点时间。</small>
            </div>
          )}
          <button className="primary-button full-button" disabled={!file || loading}>
            {loading ? "正在处理文档..." : "上传并建立索引"}
          </button>
        </form>
        {result && (
          <div className="result-card success">
            <div className="result-icon">✓</div>
            <div>
              <strong>文档已进入知识库</strong>
              <p>
                文档 #{result.document_id} · {result.file_name} · {result.chunk_count} 个切片
              </p>
            </div>
          </div>
        )}
        {error && <div className="alert error">{error}</div>}
      </section>

      <section className="ingestion-notes">
        <article>
          <span>01</span>
          <strong>安全保存</strong>
          <p>原始文件保存在后端 data/uploads 目录中。</p>
        </article>
        <article>
          <span>02</span>
          <strong>结构保留</strong>
          <p>PDF 保留页码，所有切片保留来源与稳定标识。</p>
        </article>
        <article>
          <span>03</span>
          <strong>语义检索</strong>
          <p>默认使用智谱 Embedding-3 和 Chroma 向量数据库。</p>
        </article>
      </section>
    </div>
  );
}

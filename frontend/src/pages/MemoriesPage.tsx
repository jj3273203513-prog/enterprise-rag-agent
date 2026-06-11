import { DragEvent, FormEvent, useEffect, useRef, useState } from "react";

import api, {
  assetUrl,
  errorMessage,
  type MemoryCreateResult,
  type MemorySearchResult,
  type SecretRevealResult,
} from "../api/client";

function parseTags(value: string): string[] {
  return value
    .replace(/，/g, ",")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export default function MemoriesPage() {
  const [textTitle, setTextTitle] = useState("");
  const [textContent, setTextContent] = useState("");
  const [textTags, setTextTags] = useState("");
  const [secretNote, setSecretNote] = useState("");
  const [sensitive, setSensitive] = useState(false);
  const [textLoading, setTextLoading] = useState(false);
  const [textStatus, setTextStatus] = useState("");

  const [imageFile, setImageFile] = useState<File | null>(null);
  const [imagePreview, setImagePreview] = useState("");
  const [imageTitle, setImageTitle] = useState("");
  const [imageNote, setImageNote] = useState("");
  const [imageTags, setImageTags] = useState("");
  const [imageLoading, setImageLoading] = useState(false);
  const [imageResult, setImageResult] = useState<MemoryCreateResult | null>(null);
  const [imageStatus, setImageStatus] = useState("");

  const [query, setQuery] = useState("");
  const [results, setResults] = useState<MemorySearchResult[]>([]);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchStatus, setSearchStatus] = useState("");
  const [revealedSecrets, setRevealedSecrets] = useState<Record<string, string>>({});
  const imageInputRef = useRef<HTMLInputElement>(null);

  const selectImage = (file: File | null, source: "file" | "paste" | "drop" = "file") => {
    if (!file) return;
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
      setImageStatus("仅支持 PNG、JPG、JPEG 或 WebP 图片");
      return;
    }
    setImageFile(file);
    setImageResult(null);
    setImageStatus(
      source === "paste"
        ? "已从剪贴板粘贴截图，请补充标题和备注"
        : source === "drop"
          ? "已拖入图片，请补充标题和备注"
          : "",
    );
    if (!imageTitle.trim()) {
      setImageTitle(source === "paste" ? `剪贴板截图 ${new Date().toLocaleString("zh-CN")}` : file.name);
    }
  };

  useEffect(() => {
    if (!imageFile) {
      setImagePreview("");
      return;
    }
    const url = URL.createObjectURL(imageFile);
    setImagePreview(url);
    return () => URL.revokeObjectURL(url);
  }, [imageFile]);

  useEffect(() => {
    const handlePaste = (event: ClipboardEvent) => {
      const imageItem = Array.from(event.clipboardData?.items || []).find((item) =>
        item.type.startsWith("image/"),
      );
      const pasted = imageItem?.getAsFile();
      if (!pasted) return;
      event.preventDefault();
      const extension =
        pasted.type === "image/jpeg" ? "jpg" : pasted.type === "image/webp" ? "webp" : "png";
      selectImage(
        new File([pasted], `clipboard-${Date.now()}.${extension}`, { type: pasted.type }),
        "paste",
      );
    };
    window.addEventListener("paste", handlePaste);
    return () => window.removeEventListener("paste", handlePaste);
  });

  const submitText = async (event: FormEvent) => {
    event.preventDefault();
    setTextLoading(true);
    setTextStatus("");
    try {
      const tags = parseTags(textTags);
      const response = sensitive
        ? await api.post<MemoryCreateResult>("/api/memories/secret", {
            title: textTitle,
            secret_content: textContent,
            note: secretNote,
            tags,
          })
        : await api.post<MemoryCreateResult>("/api/memories/text", {
            title: textTitle,
            content: textContent,
            tags,
            is_sensitive: false,
          });
      setTextStatus(response.data.message);
      setTextTitle("");
      setTextContent("");
      setTextTags("");
      setSecretNote("");
    } catch (requestError) {
      setTextStatus(errorMessage(requestError));
    } finally {
      setTextLoading(false);
    }
  };

  const submitImage = async (event: FormEvent) => {
    event.preventDefault();
    if (!imageFile) return;
    setImageLoading(true);
    setImageStatus("");
    setImageResult(null);
    const form = new FormData();
    form.append("file", imageFile);
    form.append("title", imageTitle);
    form.append("note", imageNote);
    form.append("tags", imageTags);
    try {
      const response = await api.post<MemoryCreateResult>("/api/memories/image", form, {
        headers: { "Content-Type": "multipart/form-data" },
        timeout: 300000,
      });
      setImageResult(response.data);
      setImageStatus(response.data.message);
      setImageTitle("");
      setImageNote("");
      setImageTags("");
      setImageFile(null);
    } catch (requestError) {
      setImageStatus(errorMessage(requestError));
    } finally {
      setImageLoading(false);
    }
  };

  const search = async (event: FormEvent) => {
    event.preventDefault();
    const value = query.trim();
    if (!value) return;
    setSearchLoading(true);
    setSearchStatus("");
    try {
      const response = await api.get<MemorySearchResult[]>("/api/memories/search", {
        params: { q: value, top_k: 20 },
      });
      setResults(response.data);
      setSearchStatus(response.data.length ? "" : "没有找到相关知识");
    } catch (requestError) {
      setSearchStatus(errorMessage(requestError));
    } finally {
      setSearchLoading(false);
    }
  };

  const revealSecret = async (result: MemorySearchResult) => {
    if (!window.confirm("该内容包含敏感信息，确定要显示吗？")) return;
    try {
      const response = await api.get<SecretRevealResult>(
        `/api/memories/secret/${result.id}/reveal`,
      );
      setRevealedSecrets((current) => ({
        ...current,
        [result.id]: response.data.secret_content,
      }));
    } catch (requestError) {
      setSearchStatus(errorMessage(requestError));
    }
  };

  return (
    <div className="memory-page">
      <div className="memory-ingest-grid">
        <section className="panel memory-panel">
          <div className="panel-heading compact">
            <div>
              <span className="eyebrow">MANUAL MEMORY</span>
              <h2>文字记忆入库</h2>
            </div>
          </div>
          <form className="memory-form" onSubmit={submitText}>
            <label>
              标题
              <input
                value={textTitle}
                onChange={(event) => setTextTitle(event.target.value)}
                maxLength={255}
                required
              />
            </label>
            <label>
              {sensitive ? "敏感内容" : "正文内容"}
              <textarea
                value={textContent}
                onChange={(event) => setTextContent(event.target.value)}
                rows={6}
                required
              />
            </label>
            {sensitive && (
              <label>
                安全备注
                <textarea
                  value={secretNote}
                  onChange={(event) => setSecretNote(event.target.value)}
                  rows={3}
                  placeholder="仅填写可以安全参与搜索的描述，不要重复账号、密码或密钥"
                />
              </label>
            )}
            <label>
              标签
              <input
                value={textTags}
                onChange={(event) => setTextTags(event.target.value)}
                placeholder="个人信息, 座右铭"
              />
            </label>
            <label className="sensitive-toggle">
              <input
                type="checkbox"
                checked={sensitive}
                onChange={(event) => setSensitive(event.target.checked)}
              />
              <span>作为敏感信息加密保存</span>
            </label>
            {sensitive && (
              <div className="security-note">
                敏感正文不会进入 Embedding、向量库或大模型 Prompt。
              </div>
            )}
            <button className="primary-button full-button" disabled={textLoading}>
              {textLoading ? "正在入库..." : "提交记忆"}
            </button>
            {textStatus && <div className="inline-status">{textStatus}</div>}
          </form>
        </section>

        <section className="panel memory-panel">
          <div className="panel-heading compact">
            <div>
              <span className="eyebrow">IMAGE MEMORY</span>
              <h2>图片备注入库</h2>
            </div>
          </div>
          <form className="memory-form" onSubmit={submitImage}>
            <div
              className={`clipboard-dropzone ${imageFile ? "has-image" : ""}`}
              tabIndex={0}
              onClick={() => imageInputRef.current?.click()}
              onDragOver={(event) => event.preventDefault()}
              onDrop={(event: DragEvent<HTMLDivElement>) => {
                event.preventDefault();
                selectImage(event.dataTransfer.files?.[0] || null, "drop");
              }}
            >
              <input
                ref={imageInputRef}
                type="file"
                accept=".png,.jpg,.jpeg,.webp"
                onChange={(event) => selectImage(event.target.files?.[0] || null)}
                hidden
              />
              {imagePreview ? (
                <img src={imagePreview} alt="待上传图片预览" />
              ) : (
                <div className="clipboard-placeholder">
                  <strong>点击选图、拖入图片，或直接 Ctrl+V 粘贴截图</strong>
                  <span>支持微信截图、系统截图及 PNG/JPG/WebP，最大 10 MB</span>
                </div>
              )}
            </div>
            {imageFile && (
              <div className="selected-image-row">
                <span>{imageFile.name} · {(imageFile.size / 1024).toFixed(1)} KB</span>
                <button
                  className="ghost-button"
                  type="button"
                  onClick={() => {
                    setImageFile(null);
                    setImageStatus("");
                    if (imageInputRef.current) imageInputRef.current.value = "";
                  }}
                >
                  重新选择
                </button>
              </div>
            )}
            <label>
              标题
              <input
                value={imageTitle}
                onChange={(event) => setImageTitle(event.target.value)}
                required
              />
            </label>
            <label>
              备注
              <textarea
                value={imageNote}
                onChange={(event) => setImageNote(event.target.value)}
                rows={4}
              />
            </label>
            <label>
              标签
              <input
                value={imageTags}
                onChange={(event) => setImageTags(event.target.value)}
                placeholder="服务器, 阿里云, 安全组"
              />
            </label>
            <button className="primary-button full-button" disabled={!imageFile || imageLoading}>
              {imageLoading ? "正在入库..." : "上传图片并入库"}
            </button>
            {imageStatus && <div className="inline-status">{imageStatus}</div>}
            {imageResult?.preview_url && (
              <img
                className="memory-upload-preview"
                src={assetUrl(imageResult.preview_url)}
                alt={imageResult.title}
              />
            )}
          </form>
        </section>
      </div>

      <section className="panel memory-search-panel">
        <div className="panel-heading compact">
          <div>
            <span className="eyebrow">UNIFIED SEARCH</span>
            <h2>统一知识搜索</h2>
          </div>
        </div>
        <form className="memory-search-form" onSubmit={search}>
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="搜索上传文档、文字记忆、图片备注或敏感信息提示"
          />
          <button className="primary-button" disabled={searchLoading || !query.trim()}>
            {searchLoading ? "搜索中..." : "搜索"}
          </button>
        </form>
        {searchStatus && <div className="memory-search-status">{searchStatus}</div>}
        <div className="memory-results">
          {results.map((result) => (
            <article className={`memory-result ${result.item_type}`} key={result.id}>
              {result.item_type === "image" && result.preview_url && (
                <a href={assetUrl(result.preview_url)} target="_blank" rel="noreferrer">
                  <img src={assetUrl(result.preview_url)} alt={result.title} />
                </a>
              )}
              <div className="memory-result-body">
                <div className="memory-result-head">
                  <span className="memory-type">{result.item_type}</span>
                  <strong>{result.score.toFixed(2)}</strong>
                </div>
                <h3>{result.title}</h3>
                {result.note && <p>{result.note}</p>}
                {result.item_type === "secret" ? (
                  <div className="secret-content">
                    <code>{revealedSecrets[result.id] || "********"}</code>
                    {!revealedSecrets[result.id] && (
                      <button
                        className="ghost-button"
                        type="button"
                        onClick={() => void revealSecret(result)}
                      >
                        敏感信息，点击查看
                      </button>
                    )}
                  </div>
                ) : (
                  <p>{result.snippet}</p>
                )}
                {!!result.tags.length && (
                  <div className="memory-tags">
                    {result.tags.map((tag) => (
                      <span key={tag}>{tag}</span>
                    ))}
                  </div>
                )}
                <small>
                  {result.created_at
                    ? new Date(result.created_at).toLocaleString("zh-CN")
                    : "原有文件切片"}
                </small>
              </div>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}

import { FormEvent, type ReactNode, useCallback, useEffect, useState } from "react";

import api, {
  assetUrl,
  errorMessage,
  type DocumentItem,
  type MemoryItem,
} from "../api/client";

type Category = "all" | "file" | "text" | "image" | "secret";

type EditState =
  | { kind: "document"; item: DocumentItem; fileName: string }
  | {
      kind: "memory";
      item: MemoryItem;
      title: string;
      content: string;
      note: string;
      tags: string;
      secretHint: string;
      secretContent: string;
    };

const categoryLabels: Record<Category, string> = {
  all: "全部",
  file: "上传文档",
  text: "文字记忆",
  image: "图片记忆",
  secret: "敏感记忆",
};

function parseTags(value: string): string[] {
  return value
    .replace(/，/g, ",")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [category, setCategory] = useState<Category>("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyKey, setBusyKey] = useState("");
  const [editing, setEditing] = useState<EditState | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [documentResponse, memoryResponse] = await Promise.all([
        api.get<DocumentItem[]>("/api/documents"),
        api.get<MemoryItem[]>("/api/memories"),
      ]);
      setDocuments(documentResponse.data);
      setMemories(memoryResponse.data);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const removeDocument = async (document: DocumentItem) => {
    if (!window.confirm(`确定删除“${document.file_name}”及其全部向量切片吗？`)) return;
    setBusyKey(`file-${document.id}`);
    try {
      await api.delete(`/api/documents/${document.id}`);
      setDocuments((current) => current.filter((item) => item.id !== document.id));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusyKey("");
    }
  };

  const removeMemory = async (memory: MemoryItem) => {
    const extra = memory.item_type === "image" ? "，图片原文件也会删除" : "";
    if (!window.confirm(`确定删除“${memory.title}”及其向量索引吗${extra}？`)) return;
    setBusyKey(`${memory.item_type}-${memory.id}`);
    try {
      await api.delete(`/api/memories/${memory.id}`);
      setMemories((current) => current.filter((item) => item.id !== memory.id));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusyKey("");
    }
  };

  const openDocumentEdit = (item: DocumentItem) => {
    setEditing({ kind: "document", item, fileName: item.file_name });
  };

  const openMemoryEdit = (item: MemoryItem) => {
    setEditing({
      kind: "memory",
      item,
      title: item.title,
      content: item.content_text || "",
      note: item.note,
      tags: item.tags.join(", "),
      secretHint: item.secret_hint || item.title,
      secretContent: "",
    });
  };

  const submitEdit = async (event: FormEvent) => {
    event.preventDefault();
    if (!editing) return;
    const key =
      editing.kind === "document"
        ? `file-${editing.item.id}`
        : `${editing.item.item_type}-${editing.item.id}`;
    setBusyKey(key);
    setError("");
    try {
      if (editing.kind === "document") {
        const response = await api.put<DocumentItem>(`/api/documents/${editing.item.id}`, {
          file_name: editing.fileName,
        });
        setDocuments((current) =>
          current.map((item) => (item.id === response.data.id ? response.data : item)),
        );
      } else {
        const response = await api.put<MemoryItem>(`/api/memories/${editing.item.id}`, {
          title: editing.title,
          content: editing.item.item_type === "text" ? editing.content : null,
          note: editing.note,
          tags: parseTags(editing.tags),
          secret_hint:
            editing.item.item_type === "secret" ? editing.secretHint : null,
          secret_content:
            editing.item.item_type === "secret" && editing.secretContent.trim()
              ? editing.secretContent
              : null,
        });
        setMemories((current) =>
          current.map((item) => (item.id === response.data.id ? response.data : item)),
        );
      }
      setEditing(null);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusyKey("");
    }
  };

  const visibleDocuments = category === "all" || category === "file" ? documents : [];
  const visibleMemories =
    category === "all" ? memories : memories.filter((item) => item.item_type === category);
  const counts = {
    file: documents.length,
    text: memories.filter((item) => item.item_type === "text").length,
    image: memories.filter((item) => item.item_type === "image").length,
    secret: memories.filter((item) => item.item_type === "secret").length,
  };

  return (
    <div className="overview-page">
      <section className="panel overview-panel">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">KNOWLEDGE REGISTRY</span>
            <h2>知识库总览</h2>
          </div>
          <button className="ghost-button" onClick={() => void load()}>
            刷新全部
          </button>
        </div>
        <div className="overview-stats">
          <div>
            <span>全部条目</span>
            <strong>{documents.length + memories.length}</strong>
          </div>
          <div>
            <span>上传文档</span>
            <strong>{counts.file}</strong>
          </div>
          <div>
            <span>文字记忆</span>
            <strong>{counts.text}</strong>
          </div>
          <div>
            <span>图片记忆</span>
            <strong>{counts.image}</strong>
          </div>
          <div>
            <span>敏感记忆</span>
            <strong>{counts.secret}</strong>
          </div>
        </div>
        <div className="overview-filters">
          {(Object.keys(categoryLabels) as Category[]).map((value) => (
            <button
              className={category === value ? "selected" : ""}
              key={value}
              onClick={() => setCategory(value)}
            >
              {categoryLabels[value]}
            </button>
          ))}
        </div>
        {error && <div className="alert error">{error}</div>}
      </section>

      {loading ? (
        <section className="panel empty-state">正在读取知识库全部内容...</section>
      ) : visibleDocuments.length === 0 && visibleMemories.length === 0 ? (
        <section className="panel empty-state">
          <div className="empty-icon">KB</div>
          <strong>这个分类还没有内容</strong>
          <p>可通过文档上传或记忆中心添加新的知识条目。</p>
        </section>
      ) : (
        <>
          {!!visibleDocuments.length && (
            <OverviewSection title="上传文档" count={visibleDocuments.length}>
              <div className="overview-list">
                {visibleDocuments.map((document) => (
                  <article className="overview-item" key={`file-${document.id}`}>
                    <div className="overview-icon file">{document.file_type.toUpperCase()}</div>
                    <div className="overview-item-body">
                      <span className="overview-kind">上传文档</span>
                      <h3>{document.file_name}</h3>
                      <p>{document.chunk_count} 个向量切片 · Document #{document.id}</p>
                      <small>{new Date(document.created_at).toLocaleString("zh-CN")}</small>
                    </div>
                    <div className="overview-actions">
                      <button className="ghost-button" onClick={() => openDocumentEdit(document)}>
                        编辑
                      </button>
                      <button
                        className="danger-button"
                        disabled={busyKey === `file-${document.id}`}
                        onClick={() => void removeDocument(document)}
                      >
                        删除
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            </OverviewSection>
          )}

          {(["text", "image", "secret"] as const).map((itemType) => {
            const items = visibleMemories.filter((item) => item.item_type === itemType);
            if (!items.length) return null;
            return (
              <OverviewSection
                title={categoryLabels[itemType]}
                count={items.length}
                key={itemType}
              >
                <div className="overview-list">
                  {items.map((item) => (
                    <article className={`overview-item ${item.item_type}`} key={`${itemType}-${item.id}`}>
                      {item.item_type === "image" && item.preview_url ? (
                        <a
                          className="overview-image"
                          href={assetUrl(item.preview_url)}
                          target="_blank"
                          rel="noreferrer"
                        >
                          <img src={assetUrl(item.preview_url)} alt={item.title} />
                        </a>
                      ) : (
                        <div className={`overview-icon ${item.item_type}`}>
                          {item.item_type === "text" ? "TXT" : "SEC"}
                        </div>
                      )}
                      <div className="overview-item-body">
                        <span className="overview-kind">{categoryLabels[item.item_type]}</span>
                        <h3>{item.title}</h3>
                        <p>
                          {item.item_type === "secret"
                            ? item.note || "这是敏感信息，正文默认隐藏"
                            : item.content_text || item.note || "暂无内容说明"}
                        </p>
                        {!!item.tags.length && (
                          <div className="memory-tags">
                            {item.tags.map((tag) => (
                              <span key={tag}>{tag}</span>
                            ))}
                          </div>
                        )}
                        <small>
                          更新于 {new Date(item.updated_at).toLocaleString("zh-CN")}
                        </small>
                      </div>
                      <div className="overview-actions">
                        <button className="ghost-button" onClick={() => openMemoryEdit(item)}>
                          编辑
                        </button>
                        <button
                          className="danger-button"
                          disabled={busyKey === `${item.item_type}-${item.id}`}
                          onClick={() => void removeMemory(item)}
                        >
                          删除
                        </button>
                      </div>
                    </article>
                  ))}
                </div>
              </OverviewSection>
            );
          })}
        </>
      )}

      {editing && (
        <div className="modal-backdrop" role="presentation" onMouseDown={() => setEditing(null)}>
          <form
            className="edit-modal"
            onSubmit={submitEdit}
            onMouseDown={(event) => event.stopPropagation()}
          >
            <div className="edit-modal-head">
              <div>
                <span className="eyebrow">EDIT KNOWLEDGE</span>
                <h2>编辑知识条目</h2>
              </div>
              <button className="modal-close" type="button" onClick={() => setEditing(null)}>
                ×
              </button>
            </div>
            {editing.kind === "document" ? (
              <label>
                文档显示名称
                <input
                  value={editing.fileName}
                  onChange={(event) =>
                    setEditing({ ...editing, fileName: event.target.value })
                  }
                  required
                />
              </label>
            ) : (
              <>
                <label>
                  标题
                  <input
                    value={editing.title}
                    onChange={(event) =>
                      setEditing({ ...editing, title: event.target.value })
                    }
                    required
                  />
                </label>
                {editing.item.item_type === "text" && (
                  <label>
                    正文
                    <textarea
                      rows={7}
                      value={editing.content}
                      onChange={(event) =>
                        setEditing({ ...editing, content: event.target.value })
                      }
                      required
                    />
                  </label>
                )}
                {editing.item.item_type !== "text" && (
                  <label>
                    备注
                    <textarea
                      rows={4}
                      value={editing.note}
                      onChange={(event) =>
                        setEditing({ ...editing, note: event.target.value })
                      }
                    />
                  </label>
                )}
                <label>
                  标签
                  <input
                    value={editing.tags}
                    onChange={(event) =>
                      setEditing({ ...editing, tags: event.target.value })
                    }
                    placeholder="多个标签用逗号分隔"
                  />
                </label>
                {editing.item.item_type === "secret" && (
                  <>
                    <label>
                      搜索提示
                      <input
                        value={editing.secretHint}
                        onChange={(event) =>
                          setEditing({ ...editing, secretHint: event.target.value })
                        }
                      />
                    </label>
                    <label>
                      替换敏感正文（留空则保持原内容）
                      <textarea
                        rows={4}
                        value={editing.secretContent}
                        onChange={(event) =>
                          setEditing({ ...editing, secretContent: event.target.value })
                        }
                      />
                    </label>
                    <div className="security-note">
                      新敏感正文仍只会加密保存，不进入 Embedding 或 LLM。
                    </div>
                  </>
                )}
                {editing.item.item_type === "image" && (
                  <div className="security-note">
                    当前编辑仅更新图片标题、备注和标签；如需替换原图，请删除后重新入库。
                  </div>
                )}
              </>
            )}
            <div className="edit-modal-actions">
              <button className="ghost-button" type="button" onClick={() => setEditing(null)}>
                取消
              </button>
              <button className="primary-button" disabled={Boolean(busyKey)}>
                保存并更新向量
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

function OverviewSection({
  title,
  count,
  children,
}: {
  title: string;
  count: number;
  children: ReactNode;
}) {
  return (
    <section className="panel overview-section">
      <div className="panel-heading compact">
        <div>
          <span className="eyebrow">KNOWLEDGE TYPE</span>
          <h2>{title}</h2>
        </div>
        <span className="count-badge">{count}</span>
      </div>
      {children}
    </section>
  );
}

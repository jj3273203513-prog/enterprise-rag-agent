import { useState } from "react";

import api, {
  assetUrl,
  errorMessage,
  type SecretRevealResult,
} from "../api/client";
import type { Reference } from "../api/client";

export default function ReferenceList({ references }: { references: Reference[] }) {
  const [revealed, setRevealed] = useState<Record<number, string>>({});
  const [error, setError] = useState("");

  if (!references.length) return null;

  const reveal = async (reference: Reference) => {
    if (!reference.knowledge_item_id) return;
    if (!window.confirm("该内容包含敏感信息，确定要显示吗？")) return;
    try {
      const response = await api.get<SecretRevealResult>(
        `/api/memories/secret/${reference.knowledge_item_id}/reveal`,
      );
      setRevealed((current) => ({
        ...current,
        [reference.knowledge_item_id as number]: response.data.secret_content,
      }));
      setError("");
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  return (
    <div className="reference-section">
      <div className="section-label">引用来源 · {references.length}</div>
      {error && <div className="alert error">{error}</div>}
      <div className="reference-grid">
        {references.map((reference) => (
          <article className="reference-card" key={`${reference.id}-${reference.chunk_id}`}>
            <div className="reference-head">
              <span>引用 [{reference.id}]</span>
              <strong>{reference.score.toFixed(2)}</strong>
            </div>
            <div className="reference-file">{reference.title || reference.file_name}</div>
            <div className="reference-meta">
              {reference.item_type === "file"
                ? `页码 ${reference.page ?? "无"} · Chunk ${reference.chunk_id}`
                : reference.item_type}
            </div>
            {reference.item_type === "image" && reference.preview_url && (
              <a
                className="reference-image"
                href={assetUrl(reference.preview_url)}
                target="_blank"
                rel="noreferrer"
              >
                <img src={assetUrl(reference.preview_url)} alt={reference.title || "图片记忆"} />
              </a>
            )}
            {reference.is_sensitive && reference.knowledge_item_id ? (
              <div className="reference-secret">
                <code>{revealed[reference.knowledge_item_id] || "********"}</code>
                {!revealed[reference.knowledge_item_id] && (
                  <button
                    className="ghost-button"
                    type="button"
                    onClick={() => void reveal(reference)}
                  >
                    点击确认查看
                  </button>
                )}
              </div>
            ) : (
              <p>{reference.note || reference.text_preview}</p>
            )}
          </article>
        ))}
      </div>
    </div>
  );
}

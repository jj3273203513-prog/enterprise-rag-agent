import type { Reference } from "../api/client";

export default function ReferenceList({ references }: { references: Reference[] }) {
  if (!references.length) return null;

  return (
    <div className="reference-section">
      <div className="section-label">引用来源 · {references.length}</div>
      <div className="reference-grid">
        {references.map((reference) => (
          <article className="reference-card" key={`${reference.id}-${reference.chunk_id}`}>
            <div className="reference-head">
              <span>引用 [{reference.id}]</span>
              <strong>{reference.score.toFixed(2)}</strong>
            </div>
            <div className="reference-file">{reference.file_name}</div>
            <div className="reference-meta">
              页码 {reference.page ?? "无"} · Chunk {reference.chunk_id}
            </div>
            <p>{reference.text_preview}</p>
          </article>
        ))}
      </div>
    </div>
  );
}

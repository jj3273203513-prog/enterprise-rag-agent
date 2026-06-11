import { useCallback, useEffect, useState } from "react";

import api, {
  errorMessage,
  type HistoryMessage,
  type SessionItem,
} from "../api/client";
import MessageBubble from "../components/MessageBubble";

export default function HistoryPage() {
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [messages, setMessages] = useState<HistoryMessage[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const loadSessions = useCallback(async () => {
    try {
      const response = await api.get<SessionItem[]>("/api/history/sessions");
      setSessions(response.data);
      if (!selected && response.data.length) setSelected(response.data[0].id);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, [selected]);

  useEffect(() => {
    void loadSessions();
  }, [loadSessions]);

  useEffect(() => {
    if (!selected) {
      setMessages([]);
      return;
    }
    api
      .get<HistoryMessage[]>(`/api/history/sessions/${selected}`)
      .then((response) => setMessages(response.data))
      .catch((requestError) => setError(errorMessage(requestError)));
  }, [selected]);

  const remove = async (session: SessionItem) => {
    if (!window.confirm(`确定删除会话“${session.title}”吗？`)) return;
    try {
      await api.delete(`/api/history/sessions/${session.id}`);
      const remaining = sessions.filter((item) => item.id !== session.id);
      setSessions(remaining);
      setSelected(remaining[0]?.id || null);
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  return (
    <div className="history-layout">
      <aside className="session-list panel">
        <div className="panel-heading compact">
          <div>
            <span className="eyebrow">SESSIONS</span>
            <h2>会话</h2>
          </div>
          <span className="count-badge">{sessions.length}</span>
        </div>
        {loading ? (
          <div className="empty-state small">加载中...</div>
        ) : sessions.length === 0 ? (
          <div className="empty-state small">暂无历史会话</div>
        ) : (
          <div className="session-items">
            {sessions.map((session) => (
              <button
                className={`session-item ${selected === session.id ? "selected" : ""}`}
                key={session.id}
                onClick={() => setSelected(session.id)}
              >
                <span className="session-symbol">#</span>
                <span>
                  <strong>{session.title}</strong>
                  <small>{new Date(session.updated_at).toLocaleString("zh-CN")}</small>
                </span>
                <i
                  role="button"
                  aria-label="删除会话"
                  onClick={(event) => {
                    event.stopPropagation();
                    void remove(session);
                  }}
                >
                  ×
                </i>
              </button>
            ))}
          </div>
        )}
      </aside>

      <section className="history-detail panel">
        <div className="panel-heading compact">
          <div>
            <span className="eyebrow">CONVERSATION DETAIL</span>
            <h2>{sessions.find((session) => session.id === selected)?.title || "选择会话"}</h2>
          </div>
        </div>
        {error && <div className="alert error">{error}</div>}
        {messages.length ? (
          <div className="history-messages">
            {messages.map((message) => (
              <MessageBubble
                key={message.id}
                message={{
                  id: String(message.id),
                  role: message.role,
                  content: message.content,
                  references: message.references,
                  tool_trace: message.tool_trace,
                }}
              />
            ))}
          </div>
        ) : (
          <div className="empty-state">
            <div className="empty-icon">HS</div>
            <strong>选择左侧会话查看完整记录</strong>
          </div>
        )}
      </section>
    </div>
  );
}

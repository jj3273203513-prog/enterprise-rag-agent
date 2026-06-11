import { useEffect, useRef, useState } from "react";

import api, { errorMessage, type ChatResult } from "../api/client";
import ChatBox from "../components/ChatBox";
import MessageBubble, { type ChatMessage } from "../components/MessageBubble";

const welcome: ChatMessage = {
  id: "welcome",
  role: "assistant",
  content:
    "你好，我可以基于已上传的企业文档回答问题。切换到 **Agent 模式** 后，我还能调用计算器和时间工具。",
};

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([welcome]);
  const [mode, setMode] = useState<"rag" | "agent">("rag");
  const [topK, setTopK] = useState(5);
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const send = async (question: string) => {
    const userMessage: ChatMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      content: question,
    };
    setMessages((current) => [...current, userMessage]);
    setLoading(true);
    setError("");
    try {
      const response = await api.post<ChatResult>(`/api/chat/${mode}`, {
        question,
        session_id: sessionId,
        top_k: topK,
      });
      setSessionId(response.data.session_id);
      setMessages((current) => [
        ...current,
        {
          id: `assistant-${Date.now()}`,
          role: "assistant",
          content: response.data.answer,
          references: response.data.references,
          tool_trace: response.data.tool_trace,
        },
      ]);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setLoading(false);
    }
  };

  const newSession = () => {
    setMessages([welcome]);
    setSessionId(null);
    setError("");
  };

  return (
    <div className="chat-page">
      <div className="chat-toolbar">
        <div>
          <span className="eyebrow">ACTIVE SESSION</span>
          <strong>{sessionId ? `会话 #${sessionId}` : "新会话"}</strong>
        </div>
        <button className="ghost-button" onClick={newSession}>
          + 新建会话
        </button>
      </div>

      <div className="chat-stream">
        {messages.map((message) => (
          <MessageBubble key={message.id} message={message} />
        ))}
        {loading && (
          <div className="message-row assistant">
            <div className="avatar">AI</div>
            <div className="thinking">
              <i />
              <i />
              <i />
              正在检索与组织答案
            </div>
          </div>
        )}
        {error && <div className="alert error">{error}</div>}
        <div ref={endRef} />
      </div>

      <ChatBox
        loading={loading}
        mode={mode}
        topK={topK}
        onModeChange={setMode}
        onTopKChange={setTopK}
        onSend={send}
      />
    </div>
  );
}

import { FormEvent, KeyboardEvent, useState } from "react";

interface Props {
  loading: boolean;
  mode: "rag" | "agent";
  topK: number;
  onModeChange: (mode: "rag" | "agent") => void;
  onTopKChange: (topK: number) => void;
  onSend: (question: string) => Promise<void>;
}

export default function ChatBox({
  loading,
  mode,
  topK,
  onModeChange,
  onTopKChange,
  onSend,
}: Props) {
  const [question, setQuestion] = useState("");

  const submit = async (event?: FormEvent) => {
    event?.preventDefault();
    const value = question.trim();
    if (!value || loading) return;
    setQuestion("");
    await onSend(value);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submit();
    }
  };

  return (
    <form className="chat-composer" onSubmit={submit}>
      <textarea
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        onKeyDown={handleKeyDown}
        placeholder={
          mode === "agent"
            ? "试试：总结知识库内容，并告诉我 12+8 等于多少"
            : "输入一个需要从知识库中查找答案的问题..."
        }
        rows={3}
      />
      <div className="composer-footer">
        <div className="chat-settings">
          <div className="segmented">
            <button
              className={mode === "rag" ? "selected" : ""}
              onClick={() => onModeChange("rag")}
              type="button"
            >
              普通 RAG
            </button>
            <button
              className={mode === "agent" ? "selected" : ""}
              onClick={() => onModeChange("agent")}
              type="button"
            >
              Agent
            </button>
          </div>
          <label className="top-k">
            Top-K
            <input
              type="number"
              min={1}
              max={20}
              value={topK}
              onChange={(event) => onTopKChange(Number(event.target.value))}
            />
          </label>
        </div>
        <button className="primary-button send-button" disabled={loading || !question.trim()}>
          {loading ? "思考中..." : "发送"}
        </button>
      </div>
    </form>
  );
}

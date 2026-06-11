import ReactMarkdown from "react-markdown";

import type { Reference, ToolTraceItem } from "../api/client";
import ReferenceList from "./ReferenceList";
import ToolTrace from "./ToolTrace";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  references?: Reference[];
  tool_trace?: ToolTraceItem[];
}

export default function MessageBubble({ message }: { message: ChatMessage }) {
  const assistant = message.role === "assistant";
  return (
    <div className={`message-row ${assistant ? "assistant" : "user"}`}>
      <div className="avatar">{assistant ? "AI" : "你"}</div>
      <div className="message-content">
        <div className="message-author">{assistant ? "Enterprise Assistant" : "你"}</div>
        <div className="bubble">
          {assistant ? <ReactMarkdown>{message.content}</ReactMarkdown> : message.content}
        </div>
        {assistant && <ReferenceList references={message.references || []} />}
        {assistant && <ToolTrace trace={message.tool_trace || []} />}
      </div>
    </div>
  );
}

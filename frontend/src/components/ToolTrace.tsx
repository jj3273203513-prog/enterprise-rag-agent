import type { ToolTraceItem } from "../api/client";

const labels: Record<string, string> = {
  calculator: "计算器",
  current_time: "当前时间",
  knowledge_base_search: "知识库检索",
};

export default function ToolTrace({ trace }: { trace: ToolTraceItem[] }) {
  if (!trace.length) return null;

  return (
    <div className="trace-section">
      <div className="section-label">Agent 工具轨迹</div>
      <div className="trace-list">
        {trace.map((item, index) => (
          <article className="trace-card" key={`${item.tool}-${index}`}>
            <div className="trace-index">{index + 1}</div>
            <div>
              <strong>{labels[item.tool] || item.tool}</strong>
              <p>
                <span>输入</span>
                {item.input}
              </p>
              <p>
                <span>输出</span>
                {item.output}
              </p>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}

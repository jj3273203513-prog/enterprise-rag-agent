import { NavLink, Outlet, useLocation } from "react-router-dom";

const navigation = [
  { to: "/chat", icon: "AI", label: "知识库问答" },
  { to: "/upload", icon: "UP", label: "文档上传" },
  { to: "/memories", icon: "MM", label: "记忆中心" },
  { to: "/documents", icon: "KB", label: "知识库总览" },
  { to: "/history", icon: "HS", label: "历史记录" },
];

const titles: Record<string, { title: string; subtitle: string }> = {
  "/chat": { title: "知识库问答", subtitle: "检索企业知识，并保留每条答案的依据" },
  "/upload": { title: "文档上传", subtitle: "解析、切片并建立可检索的知识索引" },
  "/memories": { title: "记忆中心", subtitle: "录入文字、图片备注与加密敏感信息" },
  "/documents": { title: "知识库总览", subtitle: "统一维护文档、文字、图片和敏感记忆" },
  "/history": { title: "历史记录", subtitle: "回看问答、引用来源与工具调用轨迹" },
};

export default function Layout() {
  const location = useLocation();
  const heading = titles[location.pathname] || titles["/chat"];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">E</div>
          <div>
            <strong>Enterprise RAG</strong>
            <span>Knowledge Intelligence</span>
          </div>
        </div>
        <nav>
          {navigation.map((item) => (
            <NavLink
              key={item.to}
              className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}
              to={item.to}
            >
              <span className="nav-icon">{item.icon}</span>
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-status">
          <span className="status-dot" />
          <div>
            <strong>Local workspace</strong>
            <span>GLM-5.1 + Embedding-3</span>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div>
            <h1>{heading.title}</h1>
            <p>{heading.subtitle}</p>
          </div>
          <div className="topbar-badge">RAG + Agent</div>
        </header>
        <section className="content">
          <Outlet />
        </section>
      </main>
    </div>
  );
}

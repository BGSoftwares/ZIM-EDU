import { LogOut, ShieldCheck } from "lucide-react";
import ResourceLibraryPanel from "./ResourceLibraryPanel";
import MfaSettings from "./MfaSettings";

type ContentUser = { username: string; first_name?: string; last_name?: string; school_name?: string };
export default function ContentManagerDashboard({ user, onLogout }: { user: ContentUser; onLogout: () => void }) {
  const name = [user.first_name, user.last_name].filter(Boolean).join(" ") || user.username;
  return <div className="admin-shell">
    <aside className="admin-sidebar"><a className="brand" href="#"><span className="brand-mark">Z</span><span>ZIM <b>EDU</b><small>CONTENT WORKSPACE</small></span></a><div className="admin-nav-label">CONTENT</div><a className="admin-nav active">Learning resources</a><div className="admin-sidebar-bottom"><div className="admin-avatar">{name.slice(0,1).toUpperCase()}</div><div><b>{name}</b><small>Content manager</small></div><button title="Sign out" onClick={onLogout}><LogOut size={17}/></button></div></aside>
    <main className="admin-main"><MfaSettings /><header className="admin-topbar"><div><span className="eyebrow">ZIM EDU / CONTENT</span><h1>{user.school_name || "Content workspace"}</h1></div><span className="admin-secure"><ShieldCheck size={15}/> School-scoped content access</span></header>
      <section className="admin-welcome"><div><span className="eyebrow light">CONTENT MANAGEMENT</span><h2>Welcome, {name}.</h2><p>Upload, review and publish learning materials for your school community.</p></div></section>
      <ResourceLibraryPanel />
      <footer className="admin-footer">ZIM EDU Content Management <span>Content is visible to learners only after publication.</span></footer>
    </main>
  </div>;
}

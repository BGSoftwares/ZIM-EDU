import { useCallback, useEffect, useState } from "react";
import { GraduationCap, LogOut, RefreshCw, ShieldCheck, Users } from "lucide-react";
import { apiFetch, readApiError } from "./api";
import ResourceCatalog from "./ResourceCatalog";
import AssessmentWorkspace from "./AssessmentWorkspace";
import LearningAnalytics from "./LearningAnalytics";
import LearningTutor from "./LearningTutor";
import MfaSettings from "./MfaSettings";
import AcademicOperationsPanel from "./AcademicOperationsPanel";
import ReportCardsPanel from "./ReportCardsPanel";
import FeeManagementPanel from "./FeeManagementPanel";

type ParentUser = { username: string; first_name?: string; last_name?: string; school_name?: string };
type ChildClass = { class_name: string; grade: string; education_level: string; academic_year: string; subjects: string[] };
type Child = { id: number; name: string; relationship: string; is_primary_contact: boolean; classes: ChildClass[] };

export default function ParentDashboard({ user, onLogout }: { user: ParentUser; onLogout: () => void }) {
  const [children, setChildren] = useState<Child[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await apiFetch("/schools/academic/parent-overview/");
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load linked learner information."));
      const data = await response.json() as { children?: Child[] };
      setChildren(Array.isArray(data.children) ? data.children : []);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load linked learner information."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  const name = [user.first_name, user.last_name].filter(Boolean).join(" ") || user.username;
  return <div className="admin-shell">
    <aside className="admin-sidebar"><a className="brand" href="#"><span className="brand-mark">Z</span><span>ZIM <b>EDU</b><small>PARENT PORTAL</small></span></a><div className="admin-nav-label">FAMILY</div><a className="admin-nav active"><Users size={17}/> Linked learners</a><div className="admin-sidebar-bottom"><div className="admin-avatar">{name.slice(0,1).toUpperCase()}</div><div><b>{name}</b><small>Parent / guardian</small></div><button title="Sign out" onClick={onLogout}><LogOut size={17}/></button></div></aside>
    <main className="admin-main"><MfaSettings />
      <header className="admin-topbar"><div><span className="eyebrow">ZIM EDU / FAMILY</span><h1>{user.school_name || "Parent workspace"}</h1></div><div className="admin-top-actions"><span className="admin-secure"><ShieldCheck size={15}/> Linked account access</span><button className="admin-refresh" onClick={() => void load()}><RefreshCw size={16}/> Refresh</button></div></header>
      <section className="admin-welcome"><div><span className="eyebrow light">FAMILY LEARNING SUPPORT</span><h2>Welcome, {name}.</h2><p>Follow the classes and subjects of learners linked to your account.</p></div><div className="welcome-icon"><Users size={38}/></div></section>
      {error && <div className="admin-error" role="alert">{error}</div>}
      <section className="admin-stats"><article><span className="stat-icon"><Users/></span><small>Linked learners</small><strong>{loading ? "—" : children.length}</strong><em>Children connected to your account</em></article><article><span className="stat-icon green"><GraduationCap/></span><small>Active class enrolments</small><strong>{loading ? "—" : children.reduce((sum, child) => sum + child.classes.length, 0)}</strong><em>Across linked learners</em></article></section>
      <section className="admin-panel"><div className="panel-heading"><div><span className="eyebrow">LEARNER PROFILES</span><h2>My linked learners</h2><p>Contact your school if a learner should be linked or corrected.</p></div><span className="result-count">{children.length} learners</span></div>
        <div className="teacher-assignment-grid">{loading ? <p className="table-empty">Loading linked learners…</p> : children.length === 0 ? <p className="table-empty">No learners are linked to your parent account yet.</p> : children.map(child => <article className="teacher-assignment-card parent-child-card" key={child.id}><div className="teacher-assignment-icon"><GraduationCap size={19}/></div><div className="teacher-assignment-main"><span>{child.relationship || "Parent / guardian"}{child.is_primary_contact ? " · Primary contact" : ""}</span><h3>{child.name}</h3>{child.classes.length === 0 ? <p>No active class enrolments recorded.</p> : child.classes.map(group => <div className="student-subject-list" key={group.class_name}><b>{group.education_level} · {group.grade} · {group.class_name}</b><small>Academic year {group.academic_year}</small><span>{group.subjects.length ? group.subjects.join(" · ") : "No subjects allocated yet."}</span></div>)}</div></article>)}</div>
      </section><AcademicOperationsPanel role="parent" /><ReportCardsPanel role="parent" /><FeeManagementPanel role="parent" /><LearningAnalytics role="parent" /><LearningTutor /><AssessmentWorkspace role="parent" /><footer className="admin-footer">ZIM EDU Parent Portal <span>Only learners linked to your account are displayed.</span></footer>
    </main>
  </div>;
}

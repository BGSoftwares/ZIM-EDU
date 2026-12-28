import { useCallback, useEffect, useMemo, useState } from "react";
import { BookOpen, CalendarDays, GraduationCap, LogOut, RefreshCw, ShieldCheck, Users } from "lucide-react";
import { apiFetch, readApiError } from "./api";
import ResourceCatalog from "./ResourceCatalog";
import AssessmentWorkspace from "./AssessmentWorkspace";
import LearningAnalytics from "./LearningAnalytics";
import LearningTutor from "./LearningTutor";
import MfaSettings from "./MfaSettings";
import AcademicOperationsPanel from "./AcademicOperationsPanel";
import ReportCardsPanel from "./ReportCardsPanel";

type TeacherUser = { username: string; first_name?: string; last_name?: string; school_name?: string };
type Assignment = {
  id: number;
  subject: string;
  subject_code?: string;
  class_name: string;
  grade: string;
  education_level: string;
  academic_year: string;
  active_students: number;
};

export default function TeacherDashboard({ user, onLogout }: { user: TeacherUser; onLogout: () => void }) {
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await apiFetch("/schools/academic/teacher-overview/");
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load your teaching allocations."));
      const data = await response.json() as { assignments?: Assignment[] };
      setAssignments(Array.isArray(data.assignments) ? data.assignments : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load your teaching allocations.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const totals = useMemo(() => ({
    subjects: new Set(assignments.map(item => item.subject)).size,
    classes: new Set(assignments.map(item => item.class_name)).size,
    learners: assignments.reduce((sum, item) => sum + item.active_students, 0),
  }), [assignments]);

  const displayName = [user.first_name, user.last_name].filter(Boolean).join(" ") || user.username;

  return <div className="admin-shell">
    <aside className="admin-sidebar">
      <a className="brand" href="#"><span className="brand-mark">Z</span><span>ZIM <b>EDU</b><small>TEACHER WORKSPACE</small></span></a>
      <div className="admin-nav-label">WORKSPACE</div>
      <a className="admin-nav active"><BookOpen size={17}/> My teaching</a>
      <div className="admin-sidebar-bottom"><div className="admin-avatar">{displayName.slice(0, 1).toUpperCase()}</div><div><b>{displayName}</b><small>Teacher</small></div><button title="Sign out" onClick={onLogout}><LogOut size={17}/></button></div>
    </aside>
    <main className="admin-main"><MfaSettings />
      <header className="admin-topbar">
        <div><span className="eyebrow">ZIM EDU / TEACHER</span><h1>{user.school_name || "Teacher workspace"}</h1></div>
        <div className="admin-top-actions"><span className="admin-secure"><ShieldCheck size={15}/> School-scoped access</span><button className="admin-refresh" onClick={() => void load()}><RefreshCw size={16}/> Refresh</button></div>
      </header>
      <section className="admin-welcome">
        <div><span className="eyebrow light">YOUR TEACHING SPACE</span><h2>Welcome, {displayName}.</h2><p>Review your assigned subjects, classes and active learners.</p></div>
        <div className="welcome-icon"><GraduationCap size={38}/></div>
      </section>
      {error && <div className="admin-error" role="alert">{error}</div>}
      <section className="admin-stats">
        <article><span className="stat-icon"><BookOpen/></span><small>Teaching allocations</small><strong>{loading ? "—" : assignments.length}</strong><em>Class and subject assignments</em></article>
        <article><span className="stat-icon amber"><CalendarDays/></span><small>Subjects</small><strong>{loading ? "—" : totals.subjects}</strong><em>Distinct subjects assigned</em></article>
        <article><span className="stat-icon green"><GraduationCap/></span><small>Classes</small><strong>{loading ? "—" : totals.classes}</strong><em>Distinct class groups</em></article>
        <article><span className="stat-icon grey"><Users/></span><small>Active learner places</small><strong>{loading ? "—" : totals.learners}</strong><em>Counted across allocations</em></article>
      </section>
      <section className="admin-panel">
        <div className="panel-heading"><div><span className="eyebrow">TEACHING ALLOCATIONS</span><h2>My classes and subjects</h2><p>Your allocations are supplied by your school administrator.</p></div><span className="result-count">{assignments.length} assignments</span></div>
        <div className="teacher-assignment-grid">
          {loading ? <p className="table-empty">Loading your allocations…</p> : assignments.length === 0 ? <p className="table-empty">No teaching allocations have been assigned yet. Contact your school administrator.</p> : assignments.map(item => <article className="teacher-assignment-card" key={item.id}>
            <div className="teacher-assignment-icon"><BookOpen size={19}/></div>
            <div className="teacher-assignment-main"><span>{item.education_level} · {item.grade}</span><h3>{item.subject}</h3><p>{item.class_name} · {item.academic_year}</p></div>
            <div className="teacher-assignment-count"><strong>{item.active_students}</strong><small>active learners</small></div>
          </article>)}
        </div>
      </section>
      <AcademicOperationsPanel role="teacher" />
      <ReportCardsPanel role="teacher" />
      <LearningAnalytics role="teacher" />
      <LearningTutor />
      <AssessmentWorkspace role="teacher" />
      <ResourceCatalog />
      <footer className="admin-footer">ZIM EDU Teaching Workspace <span>Only your school's assigned teaching data is displayed.</span></footer>
    </main>
  </div>;
}

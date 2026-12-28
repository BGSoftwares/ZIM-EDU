import { useCallback, useEffect, useMemo, useState } from "react";
import { BookOpen, GraduationCap, LogOut, RefreshCw, ShieldCheck, Users } from "lucide-react";
import { apiFetch, readApiError } from "./api";
import ResourceCatalog from "./ResourceCatalog";
import AssessmentWorkspace from "./AssessmentWorkspace";
import LearningAnalytics from "./LearningAnalytics";
import LearningTutor from "./LearningTutor";
import MfaSettings from "./MfaSettings";
import AcademicOperationsPanel from "./AcademicOperationsPanel";
import ReportCardsPanel from "./ReportCardsPanel";
import FeeManagementPanel from "./FeeManagementPanel";

type StudentUser = { username: string; first_name?: string; last_name?: string; school_name?: string };
type Subject = { name: string; teacher: string };
type Enrolment = { id: number; class_name: string; grade: string; education_level: string; academic_year: string; subjects: Subject[] };

export default function StudentDashboard({ user, onLogout }: { user: StudentUser; onLogout: () => void }) {
  const [enrolments, setEnrolments] = useState<Enrolment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await apiFetch("/schools/academic/student-overview/");
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load your learning information."));
      const data = await response.json() as { enrolments?: Enrolment[] };
      setEnrolments(Array.isArray(data.enrolments) ? data.enrolments : []);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load your learning information."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  const subjects = useMemo(() => new Set(enrolments.flatMap(item => item.subjects.map(subject => subject.name))).size, [enrolments]);
  const name = [user.first_name, user.last_name].filter(Boolean).join(" ") || user.username;
  return <div className="admin-shell">
    <aside className="admin-sidebar"><a className="brand" href="#"><span className="brand-mark">Z</span><span>ZIM <b>EDU</b><small>STUDENT PORTAL</small></span></a><div className="admin-nav-label">MY LEARNING</div><a className="admin-nav active"><BookOpen size={17}/> My classes</a><div className="admin-sidebar-bottom"><div className="admin-avatar">{name.slice(0,1).toUpperCase()}</div><div><b>{name}</b><small>Student</small></div><button title="Sign out" onClick={onLogout}><LogOut size={17}/></button></div></aside>
    <main className="admin-main"><MfaSettings />
      <header className="admin-topbar"><div><span className="eyebrow">ZIM EDU / STUDENT</span><h1>{user.school_name || "My learning space"}</h1></div><div className="admin-top-actions"><span className="admin-secure"><ShieldCheck size={15}/> Private learner account</span><button className="admin-refresh" onClick={() => void load()}><RefreshCw size={16}/> Refresh</button></div></header>
      <section className="admin-welcome"><div><span className="eyebrow light">YOUR LEARNING JOURNEY</span><h2>Welcome, {name}.</h2><p>Your classes and subjects for the current school year.</p></div><div className="welcome-icon"><GraduationCap size={38}/></div></section>
      {error && <div className="admin-error" role="alert">{error}</div>}
      <section className="admin-stats"><article><span className="stat-icon"><GraduationCap/></span><small>Active class enrolments</small><strong>{loading ? "—" : enrolments.length}</strong><em>Your current class groups</em></article><article><span className="stat-icon amber"><BookOpen/></span><small>Subjects</small><strong>{loading ? "—" : subjects}</strong><em>Distinct subjects in your timetable</em></article><article><span className="stat-icon green"><Users/></span><small>Learning space</small><strong>{loading ? "—" : "Ready"}</strong><em>School-managed enrolments</em></article></section>
      <section className="admin-panel"><div className="panel-heading"><div><span className="eyebrow">MY ACADEMIC RECORD</span><h2>My classes and subjects</h2><p>Ask your school administrator if a class or subject is missing.</p></div><span className="result-count">{enrolments.length} classes</span></div>
        <div className="teacher-assignment-grid">{loading ? <p className="table-empty">Loading your classes…</p> : enrolments.length === 0 ? <p className="table-empty">You do not have an active class enrolment yet.</p> : enrolments.map(item => <article className="teacher-assignment-card" key={item.id}><div className="teacher-assignment-icon"><BookOpen size={19}/></div><div className="teacher-assignment-main"><span>{item.education_level} · {item.grade}</span><h3>{item.class_name}</h3><p>Academic year {item.academic_year}</p><div className="student-subject-list">{item.subjects.length ? item.subjects.map(subject => <span key={subject.name}>{subject.name}<small>{subject.teacher}</small></span>) : <span>Subjects have not yet been allocated.</span>}</div></div></article>)}</div>
      </section><AcademicOperationsPanel role="student" /><ReportCardsPanel role="student" /><FeeManagementPanel role="student" /><LearningAnalytics role="student" /><LearningTutor /><AssessmentWorkspace role="student" /><footer className="admin-footer">ZIM EDU Student Portal <span>Your academic information is private to your school account.</span></footer>
    </main>
  </div>;
}

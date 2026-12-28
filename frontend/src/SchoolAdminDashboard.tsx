import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { apiFetch, readApiError } from "./api";
import ResourceLibraryPanel from "./ResourceLibraryPanel";
import BillingPanel from "./BillingPanel";
import SchoolCashbookPanel from "./SchoolCashbookPanel";
import FeeManagementPanel from "./FeeManagementPanel";
import AcademicOperationsPanel from "./AcademicOperationsPanel";
import LearnerTransitionsPanel from "./LearnerTransitionsPanel";
import LearnerProgressionPanel from "./LearnerProgressionPanel";
import ReportCardsPanel from "./ReportCardsPanel";
import AcademicGradingPanel from "./AcademicGradingPanel";
import BillingNotifications from "./BillingNotifications";
import LearningAnalytics from "./LearningAnalytics";
import LearningTutor from "./LearningTutor";
import { BookOpen, GraduationCap, LogOut, RefreshCw, Search, ShieldCheck, UserPlus, Users } from "lucide-react";
import MfaSettings from "./MfaSettings";

type Member = { id: number; username: string; email: string; first_name: string; last_name: string; phone_number?: string; role: string; is_active: boolean; must_change_password: boolean };
type SchoolUser = { username: string; first_name?: string; last_name?: string; role: string; school_name?: string };
type NewMember = { first_name: string; last_name: string; username: string; email: string; phone_number: string; role: "teacher" | "student" | "parent" | "finance_officer"; password: string };
const emptyForm: NewMember = { first_name: "", last_name: "", username: "", email: "", phone_number: "", role: "teacher", password: "" };

export default function SchoolAdminDashboard({ user, onLogout }: { user: SchoolUser; onLogout: () => void }) {
  const [members, setMembers] = useState<Member[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [query, setQuery] = useState("");
  const [form, setForm] = useState<NewMember>(emptyForm);
  const [showForm, setShowForm] = useState(false);

  const loadMembers = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await apiFetch("/schools/members/");
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load school members."));
      const data: unknown = await response.json();
      if (!Array.isArray(data)) throw new Error("The server returned an unexpected member list.");
      setMembers(data as Member[]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load school members.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void loadMembers(); }, [loadMembers]);

  const counts = useMemo(() => ({
    total: members.length,
    teachers: members.filter(member => member.role === "teacher").length,
    students: members.filter(member => member.role === "student").length,
    parents: members.filter(member => member.role === "parent").length,
  }), [members]);

  const visibleMembers = useMemo(() => {
    const term = query.trim().toLowerCase();
    if (!term) return members;
    return members.filter(member => [member.first_name, member.last_name, member.username, member.email, member.role].join(" ").toLowerCase().includes(term));
  }, [members, query]);

  async function createMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true); setError(""); setNotice("");
    try {
      const response = await apiFetch("/schools/members/", { method: "POST", body: JSON.stringify(form) });
      if (!response.ok) {
        throw new Error(await readApiError(response, "Unable to create this account. Check the submitted fields."));
      }
      setForm(emptyForm);
      setShowForm(false);
      setNotice("Account created. The new member will be asked to change the temporary password at first sign-in.");
      await loadMembers();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to create this account.");
    } finally {
      setSaving(false);
    }
  }

  return <div className="admin-shell">
    <aside className="admin-sidebar">
      <a className="brand" href="#"><span className="brand-mark">Z</span><span>ZIM <b>EDU</b><small>SCHOOL WORKSPACE</small></span></a>
      <div className="admin-nav-label">WORKSPACE</div><a className="admin-nav active"><Users size={17}/> School members</a>
      <div className="admin-sidebar-bottom"><div className="admin-avatar">{(user.first_name || user.username).slice(0, 1).toUpperCase()}</div><div><b>{user.first_name || user.username}</b><small>School administrator</small></div><button title="Sign out" onClick={onLogout}><LogOut size={17}/></button></div>
    </aside>
    <main className="admin-main"><MfaSettings />
      <header className="admin-topbar"><div><span className="eyebrow">ZIM EDU / SCHOOL</span><h1>{user.school_name || "School workspace"}</h1></div><div className="admin-top-actions"><span className="admin-secure"><ShieldCheck size={15}/> School workspace</span><button className="admin-refresh" onClick={() => void loadMembers()}><RefreshCw size={16}/> Refresh</button></div></header>
      <section className="admin-welcome"><div><span className="eyebrow light">SCHOOL MANAGEMENT</span><h2>Welcome, {user.first_name || "Administrator"}.</h2><p>Manage your school's teachers, learners and parent accounts.</p></div><div className="welcome-icon"><GraduationCap size={38}/></div></section>
      {error && <div className="admin-error" role="alert">{error}</div>}
      {notice && <div className="admin-notice" role="status">{notice}</div>}
      <section className="admin-stats">
        <article><span className="stat-icon"><Users/></span><small>Total members</small><strong>{counts.total}</strong><em>Accounts in your school</em></article>
        <article><span className="stat-icon amber"><BookOpen/></span><small>Teachers</small><strong>{counts.teachers}</strong><em>Teaching accounts</em></article>
        <article><span className="stat-icon green"><GraduationCap/></span><small>Students</small><strong>{counts.students}</strong><em>Learner accounts</em></article>
        <article><span className="stat-icon grey"><Users/></span><small>Parents</small><strong>{counts.parents}</strong><em>Parent / guardian accounts</em></article>
      </section>
      <section className="admin-panel">
        <div className="panel-heading"><div><span className="eyebrow">PEOPLE & ACCESS</span><h2>School members</h2><p>Create and review accounts belonging to your school.</p></div><button className="admin-refresh" onClick={() => { setShowForm(value => !value); setError(""); }}>{showForm ? "Close form" : <><UserPlus size={16}/> Add member</>}</button></div>
        {showForm && <form className="member-form" onSubmit={createMember}>
          <label>First name<input required maxLength={150} value={form.first_name} onChange={event => setForm({ ...form, first_name: event.target.value })}/></label>
          <label>Surname<input required maxLength={150} value={form.last_name} onChange={event => setForm({ ...form, last_name: event.target.value })}/></label>
          <label>Username<input required maxLength={150} value={form.username} onChange={event => setForm({ ...form, username: event.target.value })}/></label>
          <label>Email<input required type="email" value={form.email} onChange={event => setForm({ ...form, email: event.target.value })}/></label>
          <label>Phone number<input value={form.phone_number} onChange={event => setForm({ ...form, phone_number: event.target.value })}/></label>
          <label>Role<select value={form.role} onChange={event => setForm({ ...form, role: event.target.value as NewMember["role"] })}><option value="teacher">Teacher</option><option value="student">Student</option><option value="parent">Parent / guardian</option><option value="finance_officer">Finance officer</option></select></label>
          <label className="member-password">Temporary password<input required minLength={10} type="password" autoComplete="new-password" value={form.password} onChange={event => setForm({ ...form, password: event.target.value })}/></label>
          <div className="member-form-actions"><small>New accounts must change this password at first sign-in.</small><button className="button" type="submit" disabled={saving}>{saving ? "Creating…" : "Create account"}</button></div>
        </form>}
        <div className="school-toolbar"><div className="admin-search"><Search size={17}/><input value={query} onChange={event => setQuery(event.target.value)} placeholder="Search name, username, email or role"/></div><span className="result-count">{visibleMembers.length} members</span></div>
        <div className="school-table-wrap"><table className="school-table"><thead><tr><th>MEMBER</th><th>EMAIL</th><th>ROLE</th><th>ACCOUNT STATUS</th></tr></thead><tbody>
          {loading ? <tr><td colSpan={4} className="table-empty">Loading members…</td></tr> : visibleMembers.length === 0 ? <tr><td colSpan={4} className="table-empty">No members found.</td></tr> : visibleMembers.map(member => <tr key={member.id}><td><b>{[member.first_name, member.last_name].filter(Boolean).join(" ") || member.username}</b><small>@{member.username}</small></td><td>{member.email}</td><td><span className="status-pill">{member.role.replace("_", " ")}</span></td><td><span className={"status-pill " + (member.is_active ? "approved" : "suspended")}>{member.must_change_password ? "Password change required" : member.is_active ? "Active" : "Inactive"}</span></td></tr>)}
        </tbody></table></div>
      </section>
      <BillingNotifications />
      <BillingPanel />
      <AcademicOperationsPanel role="school_admin" />
      <ReportCardsPanel role="school_admin" />
      <AcademicGradingPanel />
      <LearnerTransitionsPanel />
      <LearnerProgressionPanel />
      <FeeManagementPanel role="school_admin" />
      <SchoolCashbookPanel />
      <LearningAnalytics role="school_admin" />
      <LearningTutor />
      <ResourceLibraryPanel />
      <footer className="admin-footer">ZIM EDU School Administration <span>School data is restricted to your institution.</span></footer>
    </main>
  </div>;
}

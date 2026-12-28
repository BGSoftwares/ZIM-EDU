import { useCallback, useEffect, useState } from "react";
import { apiFetch, readApiError } from "./api";

type Role = "teacher" | "school_admin" | "student" | "parent";
type Metric = { attempts: number; learners: number; average_percentage: string | null; pass_rate: string | null; passes: number; needs_support: number };
type GroupMetric = { id: number; name: string } & Metric;
type Result = { attempt_id: number; student: string; assessment: string; subject: string; class_name: string; score: string | null; total_marks: string; percentage: string | null; outcome: string; submitted_at: string | null };
type AnalyticsData = { summary: Metric; pass_threshold: string; subjects: GroupMetric[]; classes: GroupMetric[]; learners: Array<{ student_id: number; student: string } & Metric>; recent_results: Result[] };

export default function LearningAnalytics({ role }: { role: Role }) {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [classId, setClassId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const params = new URLSearchParams();
      if (classId) params.set("class_group", classId);
      if (subjectId) params.set("subject", subjectId);
      const response = await apiFetch("/schools/assessments/analytics/" + (params.toString() ? "?" + params.toString() : ""));
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load learner progress analytics."));
      setData(await response.json() as AnalyticsData);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load learner progress analytics."); }
    finally { setLoading(false); }
  }, [classId, subjectId]);

  useEffect(() => { void load(); }, [load]);

  const summary = data?.summary;
  const manager = role === "teacher" || role === "school_admin";
  const percent = (value: string | null | undefined) => value === null || value === undefined ? "—" : value + "%";
  const title = manager ? "Performance overview" : role === "parent" ? "Linked learner progress" : "My learning progress";

  return <section className="admin-panel learning-analytics">
    <div className="panel-heading"><div><span className="eyebrow">LEARNER PROGRESS</span><h2>{title}</h2><p>Calculated from completed and teacher-marked assessments. Pass threshold: {data?.pass_threshold || "50"}%.</p></div><button className="admin-refresh" onClick={() => void load()} disabled={loading}>Refresh</button></div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {manager && data && <div className="analytics-filters"><label>Class<select value={classId} onChange={e => setClassId(e.target.value)}><option value="">All allocated classes</option>{data.classes.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label>Subject<select value={subjectId} onChange={e => setSubjectId(e.target.value)}><option value="">All allocated subjects</option>{data.subjects.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label></div>}
    <div className="analytics-stat-grid">
      <article><small>Marked attempts</small><strong>{loading ? "—" : summary?.attempts ?? 0}</strong><span>Completed assessments</span></article>
      <article><small>Learners</small><strong>{loading ? "—" : summary?.learners ?? 0}</strong><span>With marked attempts</span></article>
      <article><small>Average score</small><strong>{loading ? "—" : percent(summary?.average_percentage)}</strong><span>Across marked responses</span></article>
      <article><small>Pass rate</small><strong>{loading ? "—" : percent(summary?.pass_rate)}</strong><span>{summary?.passes ?? 0} passes · {summary?.needs_support ?? 0} need support</span></article>
    </div>
    {manager && <div className="analytics-breakdowns">
      <div><h3>Subject performance</h3>{loading ? <p className="table-empty">Loading…</p> : !data?.subjects.length ? <p className="table-empty">No marked subject results yet.</p> : data.subjects.map(item => <div className="analytics-row" key={item.id}><b>{item.name}</b><span>{percent(item.average_percentage)} average</span><strong>{percent(item.pass_rate)} pass</strong></div>)}</div>
      <div><h3>Class performance</h3>{loading ? <p className="table-empty">Loading…</p> : !data?.classes.length ? <p className="table-empty">No marked class results yet.</p> : data.classes.map(item => <div className="analytics-row" key={item.id}><b>{item.name}</b><span>{item.learners} learners</span><strong>{percent(item.pass_rate)} pass</strong></div>)}</div>
    </div>}
    {manager && <div className="analytics-learners"><h3>Learner performance</h3><div className="school-table-wrap"><table className="school-table"><thead><tr><th>LEARNER</th><th>ATTEMPTS</th><th>AVERAGE</th><th>PASS RATE</th><th>SUPPORT</th></tr></thead><tbody>{loading ? <tr><td colSpan={5} className="table-empty">Loading learner results…</td></tr> : !data?.learners.length ? <tr><td colSpan={5} className="table-empty">No marked learner results yet.</td></tr> : data.learners.map(item => <tr key={item.student_id}><td><b>{item.student}</b></td><td>{item.attempts}</td><td>{percent(item.average_percentage)}</td><td>{percent(item.pass_rate)}</td><td>{item.needs_support}</td></tr>)}</tbody></table></div></div>}
    <div className="analytics-recent"><h3>Recent marked assessments</h3>{loading ? <p className="table-empty">Loading recent results…</p> : !data?.recent_results.length ? <p className="table-empty">No marked assessments to display yet. Results appear after teachers finish marking.</p> : data.recent_results.map(item => <article key={item.attempt_id}><div><b>{manager ? item.student : item.assessment}</b><span>{manager ? item.assessment + " · " : ""}{item.subject} · {item.class_name}</span></div><strong>{percent(item.percentage)}</strong></article>)}</div>
  </section>;
}

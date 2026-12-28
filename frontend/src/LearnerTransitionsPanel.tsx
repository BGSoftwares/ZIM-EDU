import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { ArrowRightLeft, RefreshCw, Users } from "lucide-react";
import { apiFetch, readApiError } from "./api";

type ClassOption = { id: number; name: string; academic_year?: string; grade?: string };
type Learner = { enrollment_id: number; student_id: number; name: string; username: string };

export default function LearnerTransitionsPanel() {
  const [classes, setClasses] = useState<ClassOption[]>([]);
  const [source, setSource] = useState("");
  const [target, setTarget] = useState("");
  const [action, setAction] = useState<"promote" | "transfer">("promote");
  const [effectiveOn, setEffectiveOn] = useState("");
  const [learners, setLearners] = useState<Learner[]>([]);
  const [selected, setSelected] = useState<number[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadClasses = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await apiFetch("/schools/academic/classes/");
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load classes."));
      const data = await response.json();
      setClasses((Array.isArray(data) ? data : []).filter((item: any) => item.is_active).map((item: any) => ({
        id: item.id, name: item.name, academic_year: item.academic_year_name || item.academic_year, grade: item.grade_name || item.grade,
      })));
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load classes."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void loadClasses(); }, [loadClasses]);

  async function loadRoster(id: string) {
    setSource(id); setLearners([]); setSelected([]); setError(""); setNotice("");
    if (!id) return;
    try {
      const response = await apiFetch("/schools/academic/enrolments/transition/?class_group=" + encodeURIComponent(id));
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load active learners."));
      const data = await response.json();
      setLearners(Array.isArray(data.learners) ? data.learners : []);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load active learners."); }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(""); setNotice("");
    try {
      const response = await apiFetch("/schools/academic/enrolments/transition/", {
        method: "POST",
        body: JSON.stringify({ action, source_class: source, target_class: target, effective_on: effectiveOn, learner_ids: selected }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to complete learner transition."));
      const data = await response.json();
      setNotice(data.detail || "Learner transition completed.");
      setSelected([]);
      await loadRoster(source);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to complete learner transition."); }
    finally { setSaving(false); }
  }

  const targets = classes.filter(item => item.id.toString() !== source);
  return <section className="admin-panel">
    <div className="panel-heading"><div><span className="eyebrow">ACADEMIC YEAR MANAGEMENT</span><h2><ArrowRightLeft size={18}/> Learner promotion & transfers</h2><p>Move selected learners while preserving their previous enrolment history.</p></div><button className="admin-refresh" onClick={() => void loadClasses()} disabled={loading}><RefreshCw size={15}/> Refresh</button></div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {notice && <div className="admin-notice" role="status">{notice}</div>}
    <form className="member-form" onSubmit={submit}>
      <label>Transition type<select value={action} onChange={event => { setAction(event.target.value as "promote" | "transfer"); setTarget(""); }}><option value="promote">Promote to next academic year</option><option value="transfer">Transfer within the same academic year</option></select></label>
      <label>Source class<select required value={source} onChange={event => void loadRoster(event.target.value)}><option value="">Select source class</option>{classes.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      <label>Target class<select required value={target} onChange={event => setTarget(event.target.value)}><option value="">Select target class</option>{targets.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      <label>Effective date<input type="date" required value={effectiveOn} onChange={event => setEffectiveOn(event.target.value)}/></label>
      <div className="member-form-actions"><small>{action === "promote" ? "Promotion requires a later academic year and a higher grade." : "Transfers must remain in the same academic year."} Target class capacity is enforced by the server.</small></div>
      {learners.length > 0 && <div className="school-table-wrap"><table className="school-table"><thead><tr><th><input aria-label="Select all learners" type="checkbox" checked={selected.length === learners.length} onChange={event => setSelected(event.target.checked ? learners.map(item => item.student_id) : [])}/></th><th>LEARNER</th><th>USERNAME</th></tr></thead><tbody>{learners.map(item => <tr key={item.student_id}><td><input aria-label={"Select " + item.name} type="checkbox" checked={selected.includes(item.student_id)} onChange={event => setSelected(current => event.target.checked ? [...current, item.student_id] : current.filter(id => id !== item.student_id))}/></td><td>{item.name}</td><td>{item.username}</td></tr>)}</tbody></table></div>}
      <div className="member-form-actions"><small><Users size={14}/> {selected.length} of {learners.length} active learners selected.</small><button className="button" type="submit" disabled={saving || loading || !source || !target || !effectiveOn || !selected.length}>{saving ? "Processing…" : action === "promote" ? "Promote selected learners" : "Transfer selected learners"}</button></div>
    </form>
  </section>;
}

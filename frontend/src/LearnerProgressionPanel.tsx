import { useCallback, useEffect, useState } from "react";
import { GraduationCap, RefreshCw, Users } from "lucide-react";
import { apiFetch, readApiError } from "./api";

type ClassOption = { id: number; name: string; grade: string; academic_year: string };
type Learner = { enrollment_id: number; student_id: number; name: string; username: string };

export default function LearnerProgressionPanel() {
  const [classes, setClasses] = useState<ClassOption[]>([]);
  const [source, setSource] = useState("");
  const [target, setTarget] = useState("");
  const [learners, setLearners] = useState<Learner[]>([]);
  const [selected, setSelected] = useState<number[]>([]);
  const [decision, setDecision] = useState<"graduate" | "repeat">("repeat");
  const [effectiveOn, setEffectiveOn] = useState("");
  const [reason, setReason] = useState("");
  const [isFinalGrade, setIsFinalGrade] = useState(false);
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
        id: item.id, name: item.name, grade: item.grade_name || item.grade,
        academic_year: item.academic_year_name || item.academic_year,
      })));
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load classes."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void loadClasses(); }, [loadClasses]);

  async function loadRoster(id: string) {
    setSource(id); setTarget(""); setLearners([]); setSelected([]); setIsFinalGrade(false); setError(""); setNotice("");
    if (!id) return;
    try {
      const response = await apiFetch("/schools/academic/enrolments/progression/?class_group=" + encodeURIComponent(id));
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load the learner roster."));
      const data = await response.json();
      setLearners(Array.isArray(data.learners) ? data.learners : []);
      setIsFinalGrade(Boolean(data.class_group?.is_final_grade));
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load the learner roster."); }
  }

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setError(""); setNotice("");
    try {
      const response = await apiFetch("/schools/academic/enrolments/progression/", {
        method: "POST",
        body: JSON.stringify({
          decision, source_class: source, target_class: decision === "repeat" ? target : null,
          effective_on: effectiveOn, learner_ids: selected, reason,
        }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to save progression decisions."));
      const data = await response.json();
      setNotice(data.detail || "Progression decisions saved.");
      setSelected([]);
      await loadRoster(source);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to save progression decisions."); }
    finally { setSaving(false); }
  }

  const sourceClass = classes.find(item => item.id.toString() === source);
  const targets = classes.filter(item => item.id.toString() !== source && item.grade === sourceClass?.grade && item.academic_year !== sourceClass?.academic_year);
  return <section className="admin-panel">
    <div className="panel-heading"><div><span className="eyebrow">LEARNER LIFECYCLE</span><h2><GraduationCap size={18}/> Graduation & repeat-year decisions</h2><p>Record end-of-year outcomes while preserving each learner's enrolment history.</p></div><button className="admin-refresh" onClick={() => void loadClasses()} disabled={loading}><RefreshCw size={15}/> Refresh</button></div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {notice && <div className="admin-notice" role="status">{notice}</div>}
    <form className="member-form" onSubmit={submit}>
      <label>Source class<select required value={source} onChange={event => void loadRoster(event.target.value)}><option value="">Select class</option>{classes.map(item => <option key={item.id} value={item.id}>{item.name} — {item.academic_year}</option>)}</select></label>
      <label>Decision<select value={decision} onChange={event => { setDecision(event.target.value as "graduate" | "repeat"); setTarget(""); }}><option value="repeat">Repeat current grade next year</option><option value="graduate" disabled={!isFinalGrade}>Graduate from final configured grade</option></select></label>
      {decision === "repeat" && <label>Next-year target class<select required value={target} onChange={event => setTarget(event.target.value)}><option value="">Select same-grade class in a later year</option>{targets.map(item => <option key={item.id} value={item.id}>{item.name} — {item.academic_year}</option>)}</select></label>}
      <label>Effective date<input type="date" required value={effectiveOn} onChange={event => setEffectiveOn(event.target.value)}/></label>
      <label>Reason / supporting note<input maxLength={500} value={reason} onChange={event => setReason(event.target.value)} placeholder="Optional administrative note"/></label>
      {learners.length > 0 && <div className="school-table-wrap"><table className="school-table"><thead><tr><th><input aria-label="Select all learners" type="checkbox" checked={selected.length === learners.length} onChange={event => setSelected(event.target.checked ? learners.map(item => item.student_id) : [])}/></th><th>LEARNER</th><th>USERNAME</th></tr></thead><tbody>{learners.map(item => <tr key={item.student_id}><td><input aria-label={"Select " + item.name} type="checkbox" checked={selected.includes(item.student_id)} onChange={event => setSelected(current => event.target.checked ? [...current, item.student_id] : current.filter(id => id !== item.student_id))}/></td><td>{item.name}</td><td>{item.username}</td></tr>)}</tbody></table></div>}
      <div className="member-form-actions"><small><Users size={14}/> {selected.length} of {learners.length} active learners selected. Decisions are applied atomically.</small><button className="button" type="submit" disabled={saving || loading || !source || !effectiveOn || !selected.length || (decision === "repeat" && !target) || (decision === "graduate" && !isFinalGrade)}>{saving ? "Saving…" : decision === "graduate" ? "Graduate selected learners" : "Record repeat-year decisions"}</button></div>
    </form>
  </section>;
}

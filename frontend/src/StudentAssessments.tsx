import { useCallback, useEffect, useState } from "react";
import { BookOpen, CheckCircle2, Clock3, FileCheck2, RefreshCw, Send } from "lucide-react";
import { apiFetch, readApiError } from "./api";

type Question = { id: number; prompt: string; question_type: string; options: {id:string;label:string}[]; default_marks: string };
type AssessmentItem = { id: number; position: number; marks: string; question: Question };
type Assessment = { id: number; title: string; instructions: string; kind: string; subject: string; class_name: string; total_marks: string; question_count: number; duration_minutes: number | null; closes_at: string | null; completed_attempts: number; in_progress_attempt_id: number | null };
type Attempt = { attempt_id: number; assessment: Assessment & { items: AssessmentItem[] }; responses: {assessment_question_id:number;answer:unknown}[] };
type Result = { id:number; assessment_title:string; subject:string; status:string; score:string|null; total_marks:string; submitted_at:string|null; attempt_number:number };

export default function StudentAssessments() {
  const [available, setAvailable] = useState<Assessment[]>([]);
  const [results, setResults] = useState<Result[]>([]);
  const [attempt, setAttempt] = useState<Attempt | null>(null);
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [availableResponse, resultResponse] = await Promise.all([
        apiFetch("/schools/assessments/available/"), apiFetch("/schools/assessments/results/"),
      ]);
      if (!availableResponse.ok) throw new Error(await readApiError(availableResponse, "Unable to load available assessments."));
      if (!resultResponse.ok) throw new Error(await readApiError(resultResponse, "Unable to load your results."));
      const [a, r] = await Promise.all([availableResponse.json(), resultResponse.json()]);
      setAvailable(Array.isArray(a) ? a : []); setResults(Array.isArray(r) ? r : []);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load assessments."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function start(id: number) {
    setSaving(true); setError(""); setNotice("");
    try {
      const response = await apiFetch(`/schools/assessments/${id}/start/`, { method: "POST", body: JSON.stringify({}) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to start this assessment."));
      const data = await response.json() as Attempt;
      setAttempt(data);
      const saved: Record<number,string> = {};
      for (const row of data.responses || []) if (typeof row.answer === "string" || typeof row.answer === "boolean") saved[row.assessment_question_id] = String(row.answer);
      setAnswers(saved);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to start assessment."); }
    finally { setSaving(false); }
  }

  async function submit() {
    if (!attempt) return;
    if (!window.confirm("Submit your answers now? You cannot change them after submission.")) return;
    setSaving(true); setError(""); setNotice("");
    try {
      const response = await apiFetch(`/schools/assessments/attempts/${attempt.attempt_id}/submit/`, {
        method: "POST", body: JSON.stringify({
          responses: attempt.assessment.items.map(item => ({
            assessment_question_id: item.id,
            answer: answers[item.id] ?? "",
          })),
        }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to submit your assessment."));
      const result = await response.json() as {status:string;score:string|null;awaiting_manual_marking:boolean};
      setAttempt(null); setAnswers({});
      setNotice(result.awaiting_manual_marking ? "Your answers have been submitted. Written responses are awaiting teacher marking." : `Assessment submitted. Your score is ${result.score}.`);
      await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to submit assessment."); }
    finally { setSaving(false); }
  }

  return <section className="admin-panel student-assessments">
    <div className="panel-heading"><div><span className="eyebrow">TESTS & PRACTICE</span><h2>My assessments</h2><p>Complete class tests and practice activities assigned by your teachers.</p></div><button className="admin-refresh" onClick={() => void load()}><RefreshCw size={16}/> Refresh</button></div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {notice && <div className="admin-notice" role="status">{notice}</div>}
    {attempt ? <div className="student-active-assessment">
      <div className="student-assessment-title"><span className="eyebrow">ASSESSMENT IN PROGRESS</span><h3>{attempt.assessment.title}</h3><p>{attempt.assessment.subject} · {attempt.assessment.class_name} · {attempt.assessment.total_marks} marks</p>{attempt.assessment.instructions && <p>{attempt.assessment.instructions}</p>}</div>
      {attempt.assessment.items.map((item, index) => <article className="student-question" key={item.id}>
        <div className="student-question-head"><b>Question {index + 1}</b><span>{item.marks} marks</span></div><p>{item.question.prompt}</p>
        {item.question.question_type === "multiple_choice" && <div className="student-answer-options">{item.question.options.map(option => <label key={option.id}><input type="radio" name={`question-${item.id}`} checked={answers[item.id] === option.id} onChange={() => setAnswers(current => ({...current,[item.id]:option.id}))}/><span>{option.label}</span></label>)}</div>}
        {item.question.question_type === "true_false" && <div className="student-answer-options"><label><input type="radio" name={`question-${item.id}`} checked={answers[item.id] === "true"} onChange={() => setAnswers(current => ({...current,[item.id]:"true"}))}/><span>True</span></label><label><input type="radio" name={`question-${item.id}`} checked={answers[item.id] === "false"} onChange={() => setAnswers(current => ({...current,[item.id]:"false"}))}/><span>False</span></label></div>}
        {item.question.question_type === "short_answer" && <input className="student-short-answer" value={answers[item.id] || ""} onChange={event => setAnswers(current => ({...current,[item.id]:event.target.value}))} placeholder="Type your answer"/>}
        {item.question.question_type === "essay" && <textarea className="student-essay-answer" value={answers[item.id] || ""} onChange={event => setAnswers(current => ({...current,[item.id]:event.target.value}))} placeholder="Write your structured response…"/>}
      </article>)}
      <button className="button student-submit-assessment" disabled={saving} onClick={() => void submit()}><Send size={16}/>{saving ? "Submitting…" : "Submit assessment"}</button>
    </div> : <div className="student-assessment-list">
      {loading ? <p className="table-empty">Loading available assessments…</p> : available.length === 0 ? <p className="table-empty">There are no open assessments for your active classes.</p> : available.map(item => <article className="student-assessment-card" key={item.id}>
        <div className="resource-file-icon"><FileCheck2 size={20}/></div><div className="student-assessment-card-main"><b>{item.title}</b><span>{item.subject} · {item.class_name} · {item.question_count} questions · {item.total_marks} marks</span><small>{item.kind.replace("_", " ")}{item.duration_minutes ? ` · ${item.duration_minutes} minutes` : ""}{item.completed_attempts ? ` · ${item.completed_attempts} attempt(s) used` : ""}</small></div>
        <button className="resource-download-button" disabled={saving} onClick={() => void start(item.id)}>{item.in_progress_attempt_id ? "Resume" : "Start"}</button>
      </article>)}
    </div>}
    <div className="student-results">
      <h3><CheckCircle2 size={17}/> My results</h3>
      {results.length === 0 ? <p className="table-empty">Submitted assessment results will appear here.</p> : results.map(item => <article className="student-result-row" key={item.id}><div><b>{item.assessment_title}</b><small>{item.subject} · Attempt {item.attempt_number}</small></div><span className={`status-pill ${item.status === "marked" ? "approved" : "pending"}`}>{item.status.replace("_", " ")}</span><strong>{item.score === null ? "Awaiting mark" : `${item.score} / ${item.total_marks}`}</strong></article>)}
    </div>
    <div className="resource-library-foot"><Clock3 size={15}/> Objective questions are marked automatically. Essay and structured responses are sent to your teacher for marking.</div>
  </section>;
}

import { useCallback, useEffect, useState } from "react";
import { apiFetch, readApiError } from "./api";

type Role = "teacher" | "student" | "parent";
type Assignment = { id: number; subject_id: number; class_group_id: number; grade_id: number; academic_year_id: number; subject: string; class_name: string; grade: string; academic_year: string };
type Question = { id: number; prompt: string; question_type: string; options: string[]; default_marks: number; subject: number; answer_key?: string; correct_option?: string };
type PaperQuestion = { id: number; sequence: number; marks: number; question: Question };
type Assessment = { id: number; title: string; instructions?: string; status: string; subject_name: string; class_name: string; total_marks: number; duration_minutes: number; questions: PaperQuestion[] };
type ActiveAttempt = { id: number; status: string; assessment: Assessment };
type Result = { attempt_id: number; assessment_title: string; subject: string; student: string; status: string; score: string | null; total_marks: number };

export default function AssessmentWorkspace({ role }: { role: Role }) {
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [questions, setQuestions] = useState<Question[]>([]);
  const [assessments, setAssessments] = useState<Assessment[]>([]);
  const [results, setResults] = useState<Result[]>([]);
  const [activeAttempt, setActiveAttempt] = useState<ActiveAttempt | null>(null);
  const [answers, setAnswers] = useState<Record<number, { answer_text?: string; selected_option?: string }>>({});
  const [questionSubject, setQuestionSubject] = useState("");
  const [questionType, setQuestionType] = useState("mcq");
  const [questionPrompt, setQuestionPrompt] = useState("");
  const [optionsText, setOptionsText] = useState("");
  const [correctOption, setCorrectOption] = useState("0");
  const [answerKey, setAnswerKey] = useState("");
  const [questionMarks, setQuestionMarks] = useState("1");
  const [paperTitle, setPaperTitle] = useState("");
  const [paperAssignment, setPaperAssignment] = useState("");
  const [selectedQuestions, setSelectedQuestions] = useState<number[]>([]);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [markingAttempt, setMarkingAttempt] = useState<any>(null);
  const [markValues, setMarkValues] = useState<Record<number, string>>({});

  const load = useCallback(async () => {
    setError("");
    try {
      if (role === "teacher") {
        const [a, q, p] = await Promise.all([
          apiFetch("/schools/academic/teacher-overview/"),
          apiFetch("/schools/assessments/questions/"),
          apiFetch("/schools/assessments/"),
        ]);
        for (const response of [a, q, p]) if (!response.ok) throw new Error(await readApiError(response, "Unable to load assessment workspace."));
        const [ad, qd, pd] = await Promise.all([a.json(), q.json(), p.json()]);
        setAssignments(Array.isArray(ad.assignments) ? ad.assignments : []);
        setQuestions(Array.isArray(qd) ? qd : []);
        setAssessments(Array.isArray(pd) ? pd : []);
      } else if (role === "student") {
        const response = await apiFetch("/schools/assessments/");
        if (!response.ok) throw new Error(await readApiError(response, "Unable to load available assessments."));
        setAssessments(await response.json());
      } else {
        const response = await apiFetch("/schools/assessments/results/");
        if (!response.ok) throw new Error(await readApiError(response, "Unable to load learner results."));
        setResults(await response.json());
      }
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to load assessment data."); }
  }, [role]);

  useEffect(() => { void load(); }, [load]);

  const submitQuestion = async (event: React.FormEvent) => {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const response = await apiFetch("/schools/assessments/questions/", { method: "POST", body: JSON.stringify({
        subject: Number(questionSubject), question_type: questionType, prompt: questionPrompt,
        options: questionType === "mcq" ? optionsText.split("\n").map(x => x.trim()).filter(Boolean) : [],
        correct_option: correctOption, answer_key: answerKey, default_marks: Number(questionMarks),
      }) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to save question."));
      setQuestionPrompt(""); setOptionsText(""); setAnswerKey("");
      setNotice("Question added to your subject question bank."); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to save question."); }
    finally { setBusy(false); }
  };

  const submitPaper = async (event: React.FormEvent) => {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const allocation = assignments.find(item => String(item.id) === paperAssignment);
      if (!allocation) throw new Error("Choose one of your teaching allocations.");
      const response = await apiFetch("/schools/assessments/", { method: "POST", body: JSON.stringify({
        title: paperTitle, subject: allocation.subject_id, grade: allocation.grade_id,
        class_group: allocation.class_group_id, academic_year: allocation.academic_year_id,
        question_ids: selectedQuestions,
      }) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to create assessment."));
      setPaperTitle(""); setSelectedQuestions([]);
      setNotice("Assessment saved as a draft. Publish it when you are ready."); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to create assessment."); }
    finally { setBusy(false); }
  };

  const publish = async (id: number) => {
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await apiFetch(`/schools/assessments/${id}/publish/`, { method: "POST", body: JSON.stringify({}) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to publish assessment."));
      setNotice("Assessment published for its allocated class."); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to publish assessment."); }
    finally { setBusy(false); }
  };

  const startAttempt = async (id: number) => {
    setBusy(true); setError("");
    try {
      const response = await apiFetch(`/schools/assessments/${id}/attempts/`, { method: "POST", body: JSON.stringify({}) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to start assessment."));
      const data = await response.json(); setActiveAttempt(data); setAnswers(Object.fromEntries((data.responses || []).map((item: any) => [item.item_id, { answer_text: item.answer_text, selected_option: item.selected_option }])));
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to start assessment."); }
    finally { setBusy(false); }
  };

  const saveAnswer = async (itemId: number) => {
    if (!activeAttempt) return;
    const answer = answers[itemId] || {};
    const response = await apiFetch(`/schools/assessments/attempts/${activeAttempt.id}/responses/`, {
      method: "POST", body: JSON.stringify({ item_id: itemId, ...answer }),
    });
    if (!response.ok) throw new Error(await readApiError(response, "Unable to save answer."));
  };

  const submitAttempt = async () => {
    if (!activeAttempt) return;
    setBusy(true); setError("");
    try {
      for (const item of activeAttempt.assessment.questions) await saveAnswer(item.id);
      const response = await apiFetch(`/schools/assessments/attempts/${activeAttempt.id}/submit/`, { method: "POST", body: JSON.stringify({}) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to submit assessment."));
      const data = await response.json(); setNotice(data.message || "Assessment submitted."); setActiveAttempt(null); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to submit assessment."); }
    finally { setBusy(false); }
  };

  const openMarking = async (assessment: Assessment) => {
    try {
      const response = await apiFetch(`/schools/assessments/${assessment.id}/attempts/`);
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load learner attempts."));
      const attempts = await response.json();
      setMarkingAttempt({ assessment, attempts });
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to load attempts."); }
  };

  const loadAttemptForMarking = async (attemptId: number) => {
    const response = await apiFetch(`/schools/assessments/attempts/${attemptId}/`);
    if (!response.ok) throw new Error(await readApiError(response, "Unable to load submitted answers."));
    const data = await response.json(); setMarkingAttempt((current: any) => ({ ...current, selected: data }));
    setMarkValues(Object.fromEntries(data.responses.map((r: any) => [r.id, r.awarded_marks ?? ""])));
  };

  const submitMarks = async () => {
    const selected = markingAttempt?.selected;
    if (!selected) return;
    setBusy(true); setError("");
    try {
      const responses = selected.responses.filter((r: any) => r.question.question_type !== "mcq").map((r: any) => ({
        response_id: r.id, awarded_marks: markValues[r.id], feedback: r.feedback || "",
      })).filter((r: any) => r.awarded_marks !== "");
      const response = await apiFetch(`/schools/assessments/attempts/${selected.id}/mark/`, {
        method: "POST", body: JSON.stringify({ responses }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to save marks."));
      setNotice("Marks saved."); await openMarking(markingAttempt.assessment);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to save marks."); }
    finally { setBusy(false); }
  };

  return <section className="admin-panel assessment-workspace">
    <div className="panel-heading"><div><span className="eyebrow">ASSESSMENTS & EXAMINATIONS</span><h2>{role === "teacher" ? "Assessment workspace" : role === "student" ? "My assessments" : "Learner assessment results"}</h2><p>{role === "teacher" ? "Build question banks, prepare papers and mark written responses." : role === "student" ? "Complete published assessments assigned to your active classes." : "Follow the assessment results of learners linked to your account."}</p></div><button className="admin-refresh" onClick={() => void load()}>Refresh</button></div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {notice && <div className="admin-notice" role="status">{notice}</div>}

    {role === "teacher" && <>
      <form className="assessment-form" onSubmit={submitQuestion}>
        <h3>Add a question to the bank</h3>
        <label>Allocated subject<select required value={questionSubject} onChange={e => setQuestionSubject(e.target.value)}><option value="">Choose subject</option>{assignments.filter((item, i, all) => all.findIndex(x => x.subject_id === item.subject_id) === i).map(item => <option key={item.subject_id} value={item.subject_id}>{item.subject}</option>)}</select></label>
        <label>Question type<select value={questionType} onChange={e => setQuestionType(e.target.value)}><option value="mcq">Multiple choice</option><option value="short">Short answer</option><option value="structured">Structured response</option><option value="essay">Essay</option></select></label>
        <label className="assessment-wide">Question text<textarea required value={questionPrompt} onChange={e => setQuestionPrompt(e.target.value)} /></label>
        {questionType === "mcq" && <><label className="assessment-wide">Options (one per line)<textarea required value={optionsText} onChange={e => setOptionsText(e.target.value)} placeholder={"Option A\nOption B\nOption C"} /></label><label>Correct option index (starting at 0)<input type="number" min="0" value={correctOption} onChange={e => setCorrectOption(e.target.value)} /></label></>}
        <label>Marks<input type="number" min="1" max="1000" value={questionMarks} onChange={e => setQuestionMarks(e.target.value)} /></label>
        <label className="assessment-wide">Marking guide / expected answer<textarea value={answerKey} onChange={e => setAnswerKey(e.target.value)} /></label>
        <button className="button" disabled={busy || !questionSubject || !questionPrompt.trim()}>Add question</button>
      </form>
      <form className="assessment-form" onSubmit={submitPaper}>
        <h3>Create an assessment paper</h3>
        <label>Paper title<input required value={paperTitle} onChange={e => setPaperTitle(e.target.value)} placeholder="e.g. Form 4 Mathematics Test 1" /></label>
        <label>Teaching allocation<select required value={paperAssignment} onChange={e => { setPaperAssignment(e.target.value); setSelectedQuestions([]); }}><option value="">Choose class and subject</option>{assignments.map(item => <option key={item.id} value={item.id}>{item.class_name} · {item.subject}</option>)}</select></label>
        <div className="assessment-wide"><b>Choose questions</b><div className="assessment-question-picker">{questions.filter(q => !paperAssignment || q.subject === assignments.find(a => String(a.id) === paperAssignment)?.subject_id).map(q => <label key={q.id}><input type="checkbox" checked={selectedQuestions.includes(q.id)} onChange={e => setSelectedQuestions(old => e.target.checked ? [...old, q.id] : old.filter(id => id !== q.id))} />{q.prompt.slice(0, 120)} <small>{q.question_type} · {q.default_marks} marks</small></label>)}</div></div>
        <button className="button" disabled={busy || !paperTitle.trim() || !paperAssignment || !selectedQuestions.length}>Save draft</button>
      </form>
      <div className="assessment-card-list">{assessments.map(p => <article className="assessment-card" key={p.id}><div><b>{p.title}</b><span>{p.class_name} · {p.subject_name} · {p.total_marks} marks</span><small>{p.questions.length} questions · {p.duration_minutes} minutes · {p.status}</small></div><div className="assessment-card-actions">{p.status === "draft" && <button disabled={busy} onClick={() => void publish(p.id)}>Publish</button>}<button onClick={() => void openMarking(p)}>Learner attempts</button></div></article>)}</div>
      {markingAttempt && <div className="assessment-marking"><div className="panel-heading"><h3>{markingAttempt.assessment.title} · Attempts</h3><button className="admin-refresh" onClick={() => setMarkingAttempt(null)}>Close</button></div>
        {!markingAttempt.selected ? markingAttempt.attempts.map((a: any) => <button className="assessment-attempt-row" key={a.id} onClick={() => void loadAttemptForMarking(a.id)}>{a.student} · {a.status} · {a.score ?? "Awaiting mark"}</button>) : <>
          <h4>{markingAttempt.selected.assessment.title} — {markingAttempt.selected.status}</h4>
          {markingAttempt.selected.responses.map((r: any) => <div className="assessment-mark-row" key={r.id}><b>{r.question.prompt}</b><p>{r.answer_text || (r.selected_option !== "" ? r.question.options[Number(r.selected_option)] : "No response")}</p><small>Maximum {r.marks} marks</small>{r.question.question_type !== "mcq" && <label>Awarded marks<input type="number" min="0" max={r.marks} step="0.5" value={markValues[r.id] ?? ""} onChange={e => setMarkValues(old => ({ ...old, [r.id]: e.target.value }))} /></label>}</div>)}
          <button className="button" disabled={busy} onClick={() => void submitMarks()}>Save marking</button>
        </>}
      </div>}
    </>}

    {role === "student" && !activeAttempt && <div className="assessment-card-list">{assessments.map(p => <article className="assessment-card" key={p.id}><div><b>{p.title}</b><span>{p.class_name} · {p.subject_name} · {p.total_marks} marks</span><small>{p.questions.length} questions · {p.duration_minutes} minutes</small></div><button disabled={busy} onClick={() => void startAttempt(p.id)}>Start assessment</button></article>)}{assessments.length === 0 && <p className="table-empty">No published assessments are currently assigned to your classes.</p>}</div>}
    {role === "student" && activeAttempt && <div className="assessment-taking"><h3>{activeAttempt.assessment.title}</h3><p>{activeAttempt.assessment.instructions}</p>{activeAttempt.assessment.questions.map(item => <div className="assessment-question" key={item.id}><b>{item.sequence}. {item.question.prompt}</b><small>{item.marks} marks</small>{item.question.question_type === "mcq" ? item.question.options.map((option, index) => <label key={index}><input type="radio" name={String(item.id)} checked={answers[item.id]?.selected_option === String(index)} onChange={() => setAnswers(old => ({ ...old, [item.id]: { selected_option: String(index) } }))} />{option}</label>) : <textarea value={answers[item.id]?.answer_text || ""} onChange={e => setAnswers(old => ({ ...old, [item.id]: { answer_text: e.target.value } }))} placeholder="Write your answer here..." />}</div>)}<button className="button" disabled={busy} onClick={() => void submitAttempt()}>Submit assessment</button></div>}
    {role === "parent" && <div className="assessment-result-list">{results.map(item => <article key={item.attempt_id}><div><b>{item.student}</b><span>{item.assessment_title} · {item.subject}</span></div><strong>{item.status === "marked" ? `${item.score ?? "—"} / ${item.total_marks}` : "Awaiting marking"}</strong></article>)}{results.length === 0 && <p className="table-empty">No assessment results are available for your linked learners yet.</p>}</div>}
  </section>;
}

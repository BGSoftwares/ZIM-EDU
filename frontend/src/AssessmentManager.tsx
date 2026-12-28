import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { BookOpen, CheckCircle2, ClipboardList, Plus, RefreshCw, Send } from "lucide-react";
import { apiFetch, readApiError } from "./api";

type Option = { id: number; name: string };
type Assignment = {
  id: number; subject_id: number; class_group_id: number; grade_id: number; academic_year_id: number;
  subject: string; class_name: string; grade: string; academic_year: string;
};
type Question = {
  id: number; subject_id: number; subject: string; grade_id: number | null; grade: string | null;
  prompt: string; question_type: string; difficulty: string; default_marks: string; status: string;
};
type Assessment = {
  id: number; title: string; kind: string; subject: string; class_name: string;
  total_marks: string; question_count: number; status: string;
};

export default function AssessmentManager({ role }: { role: "teacher" | "school_admin" }) {
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [subjects, setSubjects] = useState<Option[]>([]);
  const [grades, setGrades] = useState<Option[]>([]);
  const [classes, setClasses] = useState<Option[]>([]);
  const [years, setYears] = useState<Option[]>([]);
  const [questions, setQuestions] = useState<Question[]>([]);
  const [assessments, setAssessments] = useState<Assessment[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [gradeId, setGradeId] = useState("");
  const [questionType, setQuestionType] = useState("multiple_choice");
  const [prompt, setPrompt] = useState("");
  const [optionText, setOptionText] = useState("Option A\nOption B");
  const [correctAnswer, setCorrectAnswer] = useState("a");
  const [shortAnswer, setShortAnswer] = useState("");
  const [marks, setMarks] = useState("1");
  const [difficulty, setDifficulty] = useState("standard");
  const [title, setTitle] = useState("");
  const [kind, setKind] = useState("class_test");
  const [classId, setClassId] = useState("");
  const [yearId, setYearId] = useState("");
  const [maxAttempts, setMaxAttempts] = useState("1");
  const [selectedQuestions, setSelectedQuestions] = useState<number[]>([]);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [questionResponse, assessmentResponse] = await Promise.all([
        apiFetch("/schools/assessments/questions/"), apiFetch("/schools/assessments/"),
      ]);
      if (!questionResponse.ok) throw new Error(await readApiError(questionResponse, "Unable to load the question bank."));
      if (!assessmentResponse.ok) throw new Error(await readApiError(assessmentResponse, "Unable to load assessments."));
      const [questionData, assessmentData] = await Promise.all([questionResponse.json(), assessmentResponse.json()]);
      setQuestions(Array.isArray(questionData) ? questionData : []);
      setAssessments(Array.isArray(assessmentData) ? assessmentData : []);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load assessment data."); }
    finally { setLoading(false); }
  }, []);

  const loadConfiguration = useCallback(async () => {
    if (role === "teacher") {
      const response = await apiFetch("/schools/academic/teacher-overview/");
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load your teaching allocations."));
      const data = await response.json() as { assignments?: Assignment[] };
      const rows = Array.isArray(data.assignments) ? data.assignments : [];
      setAssignments(rows);
      const subjectOptions = Array.from(new Map(rows.map(row => [row.subject_id, { id: row.subject_id, name: row.subject }])).values());
      const gradeOptions = Array.from(new Map(rows.map(row => [row.grade_id, { id: row.grade_id, name: row.grade }])).values());
      setSubjects(subjectOptions); setGrades(gradeOptions);
      setClasses(Array.from(new Map(rows.map(row => [row.class_group_id, { id: row.class_group_id, name: row.class_name }])).values()));
      setYears(Array.from(new Map(rows.map(row => [row.academic_year_id, { id: row.academic_year_id, name: row.academic_year }])).values()));
      return;
    }
    const endpoints = [
      ["/schools/academic/subjects/", setSubjects],
      ["/schools/academic/grades/", setGrades],
      ["/schools/academic/classes/", setClasses],
      ["/schools/academic/academic-years/", setYears],
    ] as const;
    await Promise.all(endpoints.map(async ([url, setter]) => {
      const response = await apiFetch(url);
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load school academic configuration."));
      const data: unknown = await response.json();
      if (Array.isArray(data)) setter(data as Option[]);
    }));
  }, [role]);

  useEffect(() => { void Promise.all([load(), loadConfiguration()]).catch(err => setError(err instanceof Error ? err.message : "Unable to load assessment configuration.")); }, [load, loadConfiguration]);

  const filteredQuestions = useMemo(() => questions.filter(q => q.status === "active" && (!subjectId || String(q.subject_id) === subjectId)), [questions, subjectId]);
  const filteredAssignments = useMemo(() => assignments.filter(a => (!subjectId || String(a.subject_id) === subjectId) && (!gradeId || String(a.grade_id) === gradeId)), [assignments, subjectId, gradeId]);

  async function createQuestion(event: FormEvent) {
    event.preventDefault(); setSaving(true); setError(""); setNotice("");
    const options = questionType === "multiple_choice" ? optionText.split("\n").map((label, index) => ({ id: String.fromCharCode(97 + index), label: label.trim() })).filter(item => item.label) : [];
    const payload: Record<string, unknown> = {
      subject: Number(subjectId), grade: gradeId ? Number(gradeId) : null,
      question_type: questionType, difficulty, prompt, default_marks: marks,
      options, answer_key: questionType === "multiple_choice" ? correctAnswer : questionType === "true_false" ? correctAnswer === "true" : questionType === "short_answer" ? shortAnswer : {},
    };
    try {
      const response = await apiFetch("/schools/assessments/questions/", { method: "POST", body: JSON.stringify(payload) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to save this question."));
      setPrompt(""); setShortAnswer(""); setNotice("Question added to your question bank.");
      await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to save this question."); }
    finally { setSaving(false); }
  }

  async function createAssessment(event: FormEvent) {
    event.preventDefault(); setSaving(true); setError(""); setNotice("");
    const assignment = assignments.find(a => String(a.class_group_id) === classId);
    const selectedSubject = role === "teacher" ? assignment?.subject_id : Number(subjectId);
    const selectedGrade = role === "teacher" ? assignment?.grade_id : Number(gradeId);
    const selectedYear = role === "teacher" ? assignment?.academic_year_id : Number(yearId);
    try {
      const response = await apiFetch("/schools/assessments/", {
        method: "POST", body: JSON.stringify({
          title, kind, subject: selectedSubject, grade: selectedGrade,
          class_group: Number(classId), academic_year: selectedYear,
          max_attempts: Number(maxAttempts),
          items: selectedQuestions.map(question_id => ({ question_id })),
        }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to create this assessment."));
      setTitle(""); setSelectedQuestions([]); setNotice("Draft assessment created. Publish it when it is ready for learners.");
      await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to create this assessment."); }
    finally { setSaving(false); }
  }

  async function publish(id: number) {
    setSaving(true); setError(""); setNotice("");
    try {
      const response = await apiFetch(`/schools/assessments/${id}/publish/`, { method: "POST", body: JSON.stringify({}) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to publish this assessment."));
      setNotice("Assessment published to the selected class.");
      await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to publish this assessment."); }
    finally { setSaving(false); }
  }

  const questionOptions = questionType === "multiple_choice" ? optionText.split("\n").filter(value => value.trim()) : [];
  return <section className="admin-panel assessment-manager">
    <div className="panel-heading"><div><span className="eyebrow">EXAMINATIONS & PRACTICE</span><h2>Assessment workspace</h2><p>Create curriculum-aligned questions, build tests and publish them to your classes.</p></div><button className="admin-refresh" onClick={() => { void load(); void loadConfiguration(); }}><RefreshCw size={16}/> Refresh</button></div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {notice && <div className="admin-notice" role="status">{notice}</div>}
    <div className="assessment-builder-grid">
      <form className="assessment-form" onSubmit={createQuestion}>
        <h3><Plus size={16}/> Add to question bank</h3>
        <label>Subject<select required value={subjectId} onChange={event => setSubjectId(event.target.value)}><option value="">Select subject</option>{subjects.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label>Grade / Form<select value={gradeId} onChange={event => setGradeId(event.target.value)}><option value="">Any grade</option>{grades.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label>Question type<select value={questionType} onChange={event => setQuestionType(event.target.value)}><option value="multiple_choice">Multiple choice</option><option value="true_false">True or false</option><option value="short_answer">Short answer</option><option value="essay">Essay / structured response</option></select></label>
        <label>Difficulty<select value={difficulty} onChange={event => setDifficulty(event.target.value)}><option value="foundation">Foundation</option><option value="standard">Standard</option><option value="challenge">Challenge</option></select></label>
        <label className="assessment-full">Question prompt<textarea required value={prompt} onChange={event => setPrompt(event.target.value)} placeholder="Enter a clear examination-style question."/></label>
        {questionType === "multiple_choice" && <label className="assessment-full">Options (one per line)<textarea required value={optionText} onChange={event => setOptionText(event.target.value)}/><small>Option IDs are generated automatically (a, b, c…).</small></label>}
        {questionType === "multiple_choice" && <label>Correct option<select value={correctAnswer} onChange={event => setCorrectAnswer(event.target.value)}>{questionOptions.map((value, index) => <option key={index} value={String.fromCharCode(97 + index)}>{String.fromCharCode(65 + index)} — {value}</option>)}</select></label>}
        {questionType === "true_false" && <label>Correct answer<select value={correctAnswer} onChange={event => setCorrectAnswer(event.target.value)}><option value="true">True</option><option value="false">False</option></select></label>}
        {questionType === "short_answer" && <label className="assessment-full">Accepted answer<input required value={shortAnswer} onChange={event => setShortAnswer(event.target.value)} placeholder="Exact answer (case-insensitive)"/></label>}
        <label>Default marks<input type="number" min="0.5" step="0.5" value={marks} onChange={event => setMarks(event.target.value)}/></label>
        <button className="button assessment-submit" type="submit" disabled={saving || !subjectId}><Plus size={15}/>{saving ? "Saving…" : "Save question"}</button>
      </form>
      <form className="assessment-form" onSubmit={createAssessment}>
        <h3><ClipboardList size={16}/> Build an assessment</h3>
        <label className="assessment-full">Assessment title<input required value={title} onChange={event => setTitle(event.target.value)} placeholder="e.g. Form 4 Computer Science Test"/></label>
        <label>Type<select value={kind} onChange={event => setKind(event.target.value)}><option value="class_test">Class test</option><option value="homework">Homework</option><option value="mock_exam">Mock examination</option><option value="practice">Practice</option><option value="examination">Examination</option></select></label>
        {role === "school_admin" && <>
          <label>Subject<select required value={subjectId} onChange={event => { setSubjectId(event.target.value); setClassId(""); }}><option value="">Select subject</option>{subjects.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          <label>Grade / Form<select required value={gradeId} onChange={event => { setGradeId(event.target.value); setClassId(""); }}><option value="">Select grade</option>{grades.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          <label>Class group<select required value={classId} onChange={event => setClassId(event.target.value)}><option value="">Select class</option>{classes.filter(item => !gradeId || String((item as Option & {grade?: number}).grade) === gradeId).map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
          <label>Academic year<select required value={yearId} onChange={event => setYearId(event.target.value)}><option value="">Select year</option>{years.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        </>}
        {role === "teacher" && <label className="assessment-full">Allocated class and subject<select required value={classId} onChange={event => { const assignment = assignments.find(a => String(a.class_group_id) === event.target.value); setClassId(event.target.value); if (assignment) { setSubjectId(String(assignment.subject_id)); setGradeId(String(assignment.grade_id)); setYearId(String(assignment.academic_year_id)); } }}><option value="">Select your allocation</option>{assignments.map(item => <option key={item.id} value={item.class_group_id}>{item.class_name} · {item.grade} · {item.subject}</option>)}</select></label>}
        <label>Allowed attempts<input type="number" min="1" max="10" value={maxAttempts} onChange={event => setMaxAttempts(event.target.value)}/></label>
        <div className="assessment-question-picker assessment-full"><b>Select questions</b>{filteredQuestions.length === 0 ? <small>Create questions first or select a subject with available questions.</small> : filteredQuestions.map(item => <label key={item.id}><input type="checkbox" checked={selectedQuestions.includes(item.id)} onChange={event => setSelectedQuestions(current => event.target.checked ? [...current, item.id] : current.filter(id => id !== item.id))}/><span>{item.prompt}<small>{item.subject} · {item.question_type.replace("_", " ")} · {item.default_marks} marks</small></span></label>)}</div>
        <button className="button assessment-submit" type="submit" disabled={saving || !classId || selectedQuestions.length === 0}><ClipboardList size={15}/>{saving ? "Creating…" : "Create draft"}</button>
      </form>
    </div>
    <div className="assessment-records"><div className="assessment-records-head"><div><h3>Assessments</h3><small>{assessments.length} records</small></div></div>
      {loading ? <p className="table-empty">Loading assessments…</p> : assessments.length === 0 ? <p className="table-empty">No assessments created yet.</p> : assessments.map(item => <article className="assessment-record" key={item.id}><div className="assessment-record-icon"><ClipboardList size={19}/></div><div><b>{item.title}</b><small>{item.subject} · {item.class_name} · {item.question_count} questions · {item.total_marks} marks</small></div><span className={`status-pill ${item.status === "published" ? "approved" : ""}`}>{item.status}</span>{item.status === "draft" && <button className="admin-refresh" disabled={saving} onClick={() => void publish(item.id)}><Send size={14}/> Publish</button>}{item.status === "published" && <span className="assessment-live"><CheckCircle2 size={15}/> Live</span>}</article>)}
    </div>
  </section>;
}

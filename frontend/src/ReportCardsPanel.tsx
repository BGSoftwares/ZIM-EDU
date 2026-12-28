import { useCallback, useEffect, useState } from "react";
import { API_BASE, apiFetch, readApiError } from "./api";

type Role = "school_admin" | "teacher" | "student" | "parent";
type ClassOption = { id: number; name: string; grade?: { name?: string } | string; academic_year?: number | string };
type TermOption = { id: number; name: string; academic_year: number | string };
type Assignment = { id: number; class_group_id: number; subject_id: number; class_name: string; subject: string };
type SubjectResult = { id: number; subject_id: number; subject: string; marks_obtained: string; maximum_marks: string; percentage: string; teacher_remarks: string };
type Card = {
  id: number; student: string; student_id: number; class_group_id: number; class_name: string;
  grade: string; academic_year: string; term_id: number; term: string; status: "draft" | "published";
  teacher_comment: string; headmaster_comment: string; average_percentage: string | null;
  total_obtained: string; total_maximum: string; subjects: SubjectResult[];
};

export default function ReportCardsPanel({ role }: { role: Role }) {
  const [cards, setCards] = useState<Card[]>([]);
  const [classes, setClasses] = useState<ClassOption[]>([]);
  const [terms, setTerms] = useState<TermOption[]>([]);
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [classId, setClassId] = useState("");
  const [termId, setTermId] = useState("");
  const [selectedCard, setSelectedCard] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [marks, setMarks] = useState("");
  const [maximum, setMaximum] = useState("100");
  const [remarks, setRemarks] = useState("");
  const [comments, setComments] = useState<Record<number, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [signatureStatus, setSignatureStatus] = useState<Record<number, string>>({});

  const load = useCallback(async () => {
    setError("");
    try {
      const response = await apiFetch("/schools/report-cards/");
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load report cards."));
      const data = await response.json();
      setCards(Array.isArray(data) ? data : []);
      if (role === "school_admin") {
        const [c, t] = await Promise.all([apiFetch("/schools/academic/classes/"), apiFetch("/schools/academic/terms/")]);
        if (!c.ok || !t.ok) throw new Error("Unable to load school classes and terms.");
        const [cd, td] = await Promise.all([c.json(), t.json()]);
        setClasses(Array.isArray(cd) ? cd : cd.results || []);
        setTerms(Array.isArray(td) ? td : td.results || []);
      } else if (role === "teacher") {
        const a = await apiFetch("/schools/academic/teacher-overview/");
        if (!a.ok) throw new Error(await readApiError(a, "Unable to load teaching allocations."));
        const ad = await a.json();
        setAssignments(Array.isArray(ad.assignments) ? ad.assignments : []);
      }
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to load report cards."); }
  }, [role]);

  useEffect(() => { void load(); }, [load]);

  const generate = async (event: React.FormEvent) => {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const response = await apiFetch("/schools/report-cards/generate/", { method: "POST", body: JSON.stringify({ class_group_id: Number(classId), term_id: Number(termId) }) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to generate report cards."));
      const data = await response.json(); setNotice(`Drafts ready: ${data.created} created, ${data.existing} already existed.`); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to generate report cards."); }
    finally { setBusy(false); }
  };

  const saveMarks = async (event: React.FormEvent) => {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const response = await apiFetch("/schools/report-cards/subject-results/", { method: "POST", body: JSON.stringify({
        report_card_id: Number(selectedCard), subject_id: Number(subjectId), marks_obtained: marks, maximum_marks: maximum, teacher_remarks: remarks,
      }) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to save subject result."));
      setNotice("Subject result saved."); setMarks(""); setRemarks(""); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to save subject result."); }
    finally { setBusy(false); }
  };

  const saveComments = async (card: Card) => {
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await apiFetch(`/schools/report-cards/${card.id}/comments/`, { method: "POST", body: JSON.stringify({
        headmaster_comment: comments[card.id] ?? card.headmaster_comment, teacher_comment: card.teacher_comment,
      }) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to save headmaster comment."));
      setNotice("Headmaster comment saved."); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to save comment."); }
    finally { setBusy(false); }
  };

  const publish = async (card: Card) => {
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await apiFetch(`/schools/report-cards/${card.id}/publish/`, { method: "POST", body: JSON.stringify({}) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to publish report card."));
      setNotice(`Report card published for ${card.student}.`); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to publish report card."); }
    finally { setBusy(false); }
  };


  const signTranscript = async (card: Card) => {
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await apiFetch(`/schools/report-cards/${card.id}/sign/`, { method: "POST", body: JSON.stringify({}) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to sign transcript."));
      const data = await response.json();
      setNotice(data.message || "Transcript signed.");
      await verifyTranscript(card);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to sign transcript."); }
    finally { setBusy(false); }
  };

  const verifyTranscript = async (card: Card) => {
    try {
      const response = await apiFetch(`/schools/report-cards/${card.id}/signature/`);
      if (!response.ok) throw new Error(await readApiError(response, "Unable to verify transcript."));
      const data = await response.json();
      setSignatureStatus(old => ({ ...old, [card.id]: data.signed ? (data.valid ? "Digitally signed · signature valid" : "Signature invalid · content changed") : "Not digitally signed" }));
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to verify transcript."); }
  };

  const availableAssignments = assignments.filter(item => {
    const card = cards.find(value => String(value.id) === selectedCard);
    return !card || item.class_group_id === card.class_group_id;
  });

  return <section className="admin-panel">
    <div className="panel-heading"><div><span className="eyebrow">ACADEMIC RESULTS</span><h2>{role === "school_admin" ? "Report cards & publishing" : role === "teacher" ? "Term marks entry" : "My report cards"}</h2><p>{role === "school_admin" ? "Generate drafts, review comments and publish approved results." : role === "teacher" ? "Enter subject marks for learners in your allocated classes." : "View report cards released by your school."}</p></div><button className="admin-refresh" onClick={() => void load()}>Refresh</button></div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {notice && <div className="admin-notice" role="status">{notice}</div>}
    {role === "school_admin" && <form className="assessment-form" onSubmit={generate}>
      <h3>Generate class report cards</h3>
      <label>Class<select required value={classId} onChange={e => setClassId(e.target.value)}><option value="">Choose class</option>{classes.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      <label>Term<select required value={termId} onChange={e => setTermId(e.target.value)}><option value="">Choose term</option>{terms.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      <button className="button" disabled={busy || !classId || !termId}>Generate draft report cards</button>
    </form>}
    {role === "teacher" && <form className="assessment-form" onSubmit={saveMarks}>
      <h3>Enter or update subject marks</h3>
      <label>Draft report card<select required value={selectedCard} onChange={e => { setSelectedCard(e.target.value); setSubjectId(""); }}><option value="">Choose learner / class / term</option>{cards.filter(card => card.status === "draft").map(card => <option key={card.id} value={card.id}>{card.student} · {card.class_name} · {card.term}</option>)}</select></label>
      <label>Allocated subject<select required value={subjectId} onChange={e => setSubjectId(e.target.value)}><option value="">Choose subject</option>{availableAssignments.map(item => <option key={item.id} value={item.subject_id}>{item.subject}</option>)}</select></label>
      <label>Marks obtained<input required type="number" min="0" step="0.01" value={marks} onChange={e => setMarks(e.target.value)} /></label>
      <label>Maximum marks<input required type="number" min="0.01" step="0.01" value={maximum} onChange={e => setMaximum(e.target.value)} /></label>
      <label className="assessment-wide">Teacher remarks<textarea value={remarks} maxLength={500} onChange={e => setRemarks(e.target.value)} /></label>
      <button className="button" disabled={busy || !selectedCard || !subjectId || marks === ""}>Save subject result</button>
    </form>}
    <div className="assessment-card-list">
      {cards.map(card => <article className="assessment-card" key={card.id}>
        <div><b>{card.student}</b><span>{card.grade} · {card.class_name} · {card.term} · {card.academic_year}</span>
          <small>{card.status === "published" ? "Published" : "Draft"} · {card.subjects.length} subjects · Average {card.average_percentage === null ? "Pending" : `${card.average_percentage}%`}</small>
          {signatureStatus[card.id] && <small role="status">{signatureStatus[card.id]}</small>}
          {card.subjects.map(subject => <small key={subject.id}>{subject.subject}: {subject.marks_obtained}/{subject.maximum_marks} ({subject.percentage}%) {subject.teacher_remarks ? `· ${subject.teacher_remarks}` : ""}</small>)}
          {card.teacher_comment && <small>Teacher: {card.teacher_comment}</small>}
          {card.headmaster_comment && <small>Headmaster: {card.headmaster_comment}</small>}
          {role === "school_admin" && card.status === "draft" && <label className="assessment-wide">Headmaster comment<textarea value={comments[card.id] ?? card.headmaster_comment} onChange={e => setComments(old => ({ ...old, [card.id]: e.target.value }))} maxLength={4000} /></label>}
        </div>
        <div className="assessment-card-actions"><a className="admin-refresh" href={`${API_BASE}/schools/report-cards/${card.id}/print/`} target="_blank" rel="noreferrer">Print / Save as PDF</a>{card.status === "published" && role === "school_admin" && <button disabled={busy} onClick={() => void signTranscript(card)}>Sign transcript</button>}{card.status === "published" && <button disabled={busy} onClick={() => void verifyTranscript(card)}>Verify signature</button>}{role === "school_admin" && card.status === "draft" && <><button disabled={busy} onClick={() => void saveComments(card)}>Save comment</button><button disabled={busy || card.subjects.length === 0} onClick={() => void publish(card)}>Publish report card</button></>}</div>
      </article>)}
      {cards.length === 0 && <p className="table-empty">No report cards are available for this account and selection yet.</p>}
    </div>
  </section>;
}

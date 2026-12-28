import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { apiFetch, readApiError } from "./api";
import { BookOpen, Check, Download, FileText, RefreshCw, Search, Upload, X } from "lucide-react";

type Resource = {
  id: number; title: string; description: string; category: string; category_label: string;
  subject: string | null; grade: string | null; class_name: string | null;
  original_filename: string; file_size: number; status: string; review_note: string;
  download_count: number; uploaded_by: string; created_at: string;
};
type AcademicOption = { id: number; name: string; grade?: number; academic_year?: number };
const categories = [
  ["textbook", "Textbook"], ["notes", "Study notes"], ["past_paper", "Past examination paper"],
  ["marking_guide", "Marking guide"], ["video", "Video lesson"], ["flashcard", "Flashcards"],
  ["worked_example", "Worked example"], ["other", "Other"],
];

export default function ResourceLibraryPanel() {
  const [resources, setResources] = useState<Resource[]>([]);
  const [subjects, setSubjects] = useState<AcademicOption[]>([]);
  const [grades, setGrades] = useState<AcademicOption[]>([]);
  const [classes, setClasses] = useState<AcademicOption[]>([]);
  const [years, setYears] = useState<AcademicOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("notes");
  const [subject, setSubject] = useState("");
  const [grade, setGrade] = useState("");
  const [classGroup, setClassGroup] = useState("");
  const [academicYear, setAcademicYear] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [filter, setFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [reviewing, setReviewing] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const params = new URLSearchParams();
      if (search.trim()) params.set("search", search.trim());
      if (categoryFilter !== "all") params.set("category", categoryFilter);
      const suffix = params.toString();
      const response = await apiFetch("/schools/resources/" + (suffix ? `?${suffix}` : ""));
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load learning resources."));
      const data: unknown = await response.json();
      if (!Array.isArray(data)) throw new Error("Unexpected resource library response.");
      setResources(data as Resource[]);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load learning resources."); }
    finally { setLoading(false); }
  }, [search, categoryFilter]);

  const loadAcademicOptions = useCallback(async () => {
    const endpoints = [
      ["/schools/academic/subjects/", setSubjects],
      ["/schools/academic/grades/", setGrades],
      ["/schools/academic/classes/", setClasses],
      ["/schools/academic/academic-years/", setYears],
    ] as const;
    await Promise.all(endpoints.map(async ([url, setter]) => {
      try {
        const response = await apiFetch(url);
        if (response.ok) {
          const data: unknown = await response.json();
          if (Array.isArray(data)) setter(data as AcademicOption[]);
        }
      } catch { /* Academic metadata is optional; general resources can still be uploaded. */ }
    }));
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => { void loadAcademicOptions(); }, [loadAcademicOptions]);

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) { setError("Choose a file before uploading."); return; }
    setSaving(true); setError(""); setNotice("");
    try {
      const body = new FormData();
      body.append("title", title); body.append("description", description);
      body.append("category", category); body.append("file", file);
      if (subject) body.append("subject", subject);
      if (grade) body.append("grade", grade);
      if (classGroup) body.append("class_group", classGroup);
      if (academicYear) body.append("academic_year", academicYear);
      const response = await apiFetch("/schools/resources/", { method: "POST", body });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to upload this resource."));
      setTitle(""); setDescription(""); setCategory("notes");
      setSubject(""); setGrade(""); setClassGroup(""); setAcademicYear("");
      setFile(null);
      const picker = document.getElementById("zim-resource-file") as HTMLInputElement | null;
      if (picker) picker.value = "";
      setNotice("Resource uploaded and sent to the moderation queue. Learners will only see it after publication.");
      await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to upload this resource."); }
    finally { setSaving(false); }
  }

  async function review(item: Resource, decision: "publish" | "reject" | "archive") {
    const note = decision === "reject" ? window.prompt("Enter the reason for rejecting this resource:") : "";
    if (decision === "reject" && (note === null || !note.trim())) return;
    setReviewing(item.id); setError(""); setNotice("");
    try {
      const response = await apiFetch(`/schools/resources/${item.id}/review/`, {
        method: "POST", body: JSON.stringify({ decision, note: note || "" }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to update resource status."));
      setNotice(decision === "publish" ? "Resource published to eligible learners." : decision === "reject" ? "Resource rejected with a review reason." : "Resource archived.");
      await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to update resource status."); }
    finally { setReviewing(null); }
  }

  async function download(item: Resource) {
    setError("");
    try {
      const response = await apiFetch(`/schools/resources/${item.id}/download/`);
      if (!response.ok) throw new Error(await readApiError(response, "Unable to download this resource."));
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url; anchor.download = item.original_filename;
      document.body.appendChild(anchor); anchor.click(); anchor.remove();
      window.setTimeout(() => window.URL.revokeObjectURL(url), 1000);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to download this resource."); }
  }

  const visible = useMemo(() => resources.filter(item => filter === "all" || item.status === filter), [resources, filter]);
  const size = (bytes: number) => bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;

  return <section className="admin-panel resource-library-panel">
    <div className="panel-heading"><div><span className="eyebrow">LEARNING CONTENT</span><h2>Digital resource library</h2><p>Upload school learning materials, organise them by subject and Form, then review before publication.</p></div><button className="admin-refresh" onClick={() => { void load(); void loadAcademicOptions(); }}><RefreshCw size={16}/> Refresh</button></div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {notice && <div className="admin-notice" role="status">{notice}</div>}
    <form className="resource-upload-form" onSubmit={upload}>
      <label>Resource title<input required maxLength={200} value={title} onChange={event => setTitle(event.target.value)} placeholder="e.g. Form 4 Biology revision notes"/></label>
      <label>Category<select value={category} onChange={event => setCategory(event.target.value)}>{categories.map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label>
      <label>Subject<select value={subject} onChange={event => setSubject(event.target.value)}><option value="">General / all subjects</option>{subjects.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      <label>Grade / Form<select value={grade} onChange={event => { setGrade(event.target.value); setClassGroup(""); }}><option value="">All grades</option>{grades.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      <label>Class group<select value={classGroup} onChange={event => { const value = event.target.value; setClassGroup(value); const selected = classes.find(item => String(item.id) === value); if (selected?.grade) setGrade(String(selected.grade)); if (selected?.academic_year) setAcademicYear(String(selected.academic_year)); }}><option value="">All classes</option>{classes.filter(item => !grade || String(item.grade) === grade).map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      <label>Academic year<select value={academicYear} onChange={event => setAcademicYear(event.target.value)}><option value="">Any year</option>{years.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      <label className="resource-description">Description<textarea maxLength={5000} value={description} onChange={event => setDescription(event.target.value)} placeholder="Briefly describe the learning material and what learners will gain."/></label>
      <label className="resource-file">Choose file<input id="zim-resource-file" type="file" required accept=".pdf,.doc,.docx,.ppt,.pptx,.xls,.xlsx,.jpg,.jpeg,.png,.mp4" onChange={event => setFile(event.target.files?.[0] || null)}/><small>PDF, Office files, images or MP4. Maximum 50 MB.</small></label>
      <div className="resource-upload-action"><span>Uploads are private and remain pending until approved.</span><button className="button" type="submit" disabled={saving}><Upload size={16}/>{saving ? "Uploading…" : "Upload resource"}</button></div>
    </form>
    <div className="school-toolbar resource-toolbar">
      <div><b>Resource records</b><small>{resources.length} loaded · {visible.length} in this view</small></div>
      <div className="resource-filter-controls"><div className="admin-search"><Search size={15}/><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search title or description"/></div>
        <select value={categoryFilter} onChange={event => setCategoryFilter(event.target.value)}><option value="all">All categories</option>{categories.map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select>
        <select value={filter} onChange={event => setFilter(event.target.value)}><option value="all">All statuses</option><option value="pending">Pending review</option><option value="published">Published</option><option value="rejected">Rejected</option><option value="archived">Archived</option></select>
      </div>
    </div>
    <div className="resource-list">
      {loading ? <p className="table-empty">Loading resources…</p> : visible.length === 0 ? <p className="table-empty">No resources match this view.</p> : visible.map(item => <article className="resource-row" key={item.id}>
        <div className="resource-file-icon"><FileText size={20}/></div>
        <div className="resource-row-main"><b>{item.title}</b><span>{item.category_label} · {item.original_filename} · {size(item.file_size)}</span><small>{item.subject || "General"}{item.grade ? ` · ${item.grade}` : ""}{item.class_name ? ` · ${item.class_name}` : ""} · Uploaded by {item.uploaded_by}</small>{item.review_note && <small>Review note: {item.review_note}</small>}<small>{item.download_count} downloads</small></div>
        <span className={`status-pill resource-status ${item.status === "published" ? "approved" : item.status === "rejected" ? "suspended" : ""}`}>{item.status.replace("_", " ")}</span>
        <div className="resource-actions">
          {item.status === "pending" && <><button title="Publish" disabled={reviewing === item.id} onClick={() => void review(item, "publish")}><Check size={16}/></button><button title="Reject" disabled={reviewing === item.id} onClick={() => void review(item, "reject")}><X size={16}/></button></>}
          {item.status === "published" && <button title="Archive" disabled={reviewing === item.id} onClick={() => void review(item, "archive")}><X size={16}/></button>}
          <button title="Download" onClick={() => void download(item)}><Download size={16}/></button>
        </div>
      </article>)}
    </div>
    <div className="resource-library-foot"><BookOpen size={15}/> Learner downloads use authenticated, school-scoped endpoints. Uploaded files are never exposed as public media URLs.</div>
  </section>;
}

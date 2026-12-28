import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiFetch, readApiError } from "./api";
import { BookOpen, Check, Download, FileText, RefreshCw, Upload, X } from "lucide-react";

type Resource = {
  id: number; title: string; description: string; category: string; category_label: string;
  subject: string | null; grade: string | null; class_name: string | null;
  original_filename: string; file_size: number; status: string; review_note: string;
  download_count: number; uploaded_by: string; created_at: string;
};
const categories = [
  ["textbook", "Textbook"], ["notes", "Study notes"], ["past_paper", "Past examination paper"],
  ["marking_guide", "Marking guide"], ["video", "Video lesson"], ["flashcard", "Flashcards"],
  ["worked_example", "Worked example"], ["other", "Other"],
];

export default function ResourceLibraryPanel() {
  const [resources, setResources] = useState<Resource[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("notes");
  const [file, setFile] = useState<File | null>(null);
  const [filter, setFilter] = useState("all");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await apiFetch("/schools/resources/");
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load learning resources."));
      const data: unknown = await response.json();
      if (!Array.isArray(data)) throw new Error("Unexpected resource library response.");
      setResources(data as Resource[]);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load learning resources."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) { setError("Choose a file before uploading."); return; }
    setSaving(true); setError(""); setNotice("");
    try {
      const body = new FormData();
      body.append("title", title); body.append("description", description);
      body.append("category", category); body.append("file", file);
      const response = await apiFetch("/schools/resources/", { method: "POST", body });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to upload this resource."));
      setTitle(""); setDescription(""); setFile(null);
      const picker = document.getElementById("zim-resource-file") as HTMLInputElement | null;
      if (picker) picker.value = "";
      setNotice("Resource uploaded and sent to the moderation queue. It will not be visible to learners until published.");
      await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to upload this resource."); }
    finally { setSaving(false); }
  }

  async function review(item: Resource, decision: "publish" | "reject" | "archive") {
    setError(""); setNotice("");
    try {
      const response = await apiFetch(`/schools/resources/${item.id}/review/`, { method: "POST", body: JSON.stringify({ decision }) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to update resource status."));
      setNotice(decision === "publish" ? "Resource published to eligible learners." : decision === "reject" ? "Resource rejected." : "Resource archived.");
      await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to update resource status."); }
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
      window.URL.revokeObjectURL(url);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to download this resource."); }
  }

  const visible = resources.filter(item => filter === "all" || item.status === filter);
  const size = (bytes: number) => bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;

  return <section className="admin-panel resource-library-panel">
    <div className="panel-heading"><div><span className="eyebrow">LEARNING CONTENT</span><h2>Digital resource library</h2><p>Upload school learning materials and review them before learners can access them.</p></div><button className="admin-refresh" onClick={() => void load()}><RefreshCw size={16}/> Refresh</button></div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {notice && <div className="admin-notice" role="status">{notice}</div>}
    <form className="resource-upload-form" onSubmit={upload}>
      <label>Resource title<input required maxLength={200} value={title} onChange={event => setTitle(event.target.value)} placeholder="e.g. Form 4 Biology revision notes"/></label>
      <label>Category<select value={category} onChange={event => setCategory(event.target.value)}>{categories.map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label>
      <label className="resource-description">Description<textarea maxLength={5000} value={description} onChange={event => setDescription(event.target.value)} placeholder="Briefly describe the learning material."/></label>
      <label className="resource-file">Choose file<input id="zim-resource-file" type="file" required accept=".pdf,.doc,.docx,.ppt,.pptx,.xls,.xlsx,.jpg,.jpeg,.png,.mp4" onChange={event => setFile(event.target.files?.[0] || null)}/><small>PDF, Office files, images or MP4. Maximum 50 MB.</small></label>
      <div className="resource-upload-action"><span>New uploads enter pending review.</span><button className="button" type="submit" disabled={saving}><Upload size={16}/>{saving ? "Uploading…" : "Upload resource"}</button></div>
    </form>
    <div className="school-toolbar resource-toolbar"><div><b>Resource records</b><small>{resources.length} total</small></div><select value={filter} onChange={event => setFilter(event.target.value)}><option value="all">All statuses</option><option value="pending">Pending review</option><option value="published">Published</option><option value="rejected">Rejected</option><option value="archived">Archived</option></select></div>
    <div className="resource-list">
      {loading ? <p className="table-empty">Loading resources…</p> : visible.length === 0 ? <p className="table-empty">No resources in this view yet.</p> : visible.map(item => <article className="resource-row" key={item.id}>
        <div className="resource-file-icon"><FileText size={20}/></div>
        <div className="resource-row-main"><b>{item.title}</b><span>{item.category_label} · {item.original_filename} · {size(item.file_size)}</span><small>{item.subject || "General"}{item.class_name ? ` · ${item.class_name}` : ""} · Uploaded by {item.uploaded_by}</small>{item.review_note && <small>Review note: {item.review_note}</small>}</div>
        <span className={`status-pill resource-status ${item.status === "published" ? "approved" : item.status === "rejected" ? "suspended" : ""}`}>{item.status.replace("_", " ")}</span>
        <div className="resource-actions">
          {item.status === "pending" && <><button title="Publish" onClick={() => void review(item, "publish")}><Check size={16}/></button><button title="Reject" onClick={() => void review(item, "reject")}><X size={16}/></button></>}
          {item.status === "published" && <button title="Archive" onClick={() => void review(item, "archive")}><X size={16}/></button>}
          <button title="Download" onClick={() => void download(item)}><Download size={16}/></button>
        </div>
      </article>)}
    </div>
    <div className="resource-library-foot"><BookOpen size={15}/> Learner downloads are served through authenticated, school-scoped endpoints. Uploaded files are not exposed as public media URLs.</div>
  </section>;
}

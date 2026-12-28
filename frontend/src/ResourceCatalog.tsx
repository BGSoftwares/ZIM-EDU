import { useCallback, useEffect, useState } from "react";
import { apiFetch, readApiError } from "./api";
import { Download, FileText, RefreshCw } from "lucide-react";

type Resource = {
  id: number; title: string; description: string; category_label: string;
  subject: string | null; grade: string | null; class_name: string | null;
  original_filename: string; file_size: number; status: string;
};

export default function ResourceCatalog() {
  const [items, setItems] = useState<Resource[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [downloading, setDownloading] = useState<number | null>(null);
  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const response = await apiFetch("/schools/resources/");
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load learning resources."));
      const data: unknown = await response.json();
      if (!Array.isArray(data)) throw new Error("Unexpected resource library response.");
      setItems(data as Resource[]);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load learning resources."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function download(item: Resource) {
    setDownloading(item.id); setError("");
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
    finally { setDownloading(null); }
  }

  const size = (bytes: number) => bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return <section className="admin-panel resource-catalog-panel">
    <div className="panel-heading"><div><span className="eyebrow">STUDY MATERIALS</span><h2>Learning resource library</h2><p>Resources published for your classes by your school.</p></div><button className="admin-refresh" onClick={() => void load()}><RefreshCw size={16}/> Refresh</button></div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    <div className="resource-list">
      {loading ? <p className="table-empty">Loading study materials…</p> : items.length === 0 ? <p className="table-empty">No published resources are available to your account yet.</p> : items.map(item => <article className="resource-row" key={item.id}>
        <div className="resource-file-icon"><FileText size={20}/></div>
        <div className="resource-row-main"><b>{item.title}</b><span>{item.category_label} · {item.original_filename} · {size(item.file_size)}</span><small>{item.subject || "General"}{item.grade ? ` · ${item.grade}` : ""}{item.class_name ? ` · ${item.class_name}` : ""}</small>{item.description && <small>{item.description}</small>}</div>
        <button className="resource-download-button" onClick={() => void download(item)} disabled={downloading === item.id}><Download size={16}/>{downloading === item.id ? "Preparing…" : "Download"}</button>
      </article>)}
    </div>
  </section>;
}

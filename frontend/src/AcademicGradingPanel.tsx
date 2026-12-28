import { useCallback, useEffect, useState } from "react";
import { apiFetch, readApiError } from "./api";

type Band = { id: number; label: string; minimum_percentage: string; maximum_percentage: string; description: string; is_passing: boolean };
type Scale = { id: number; name: string; is_default: boolean; bands: Band[] };
type ClassSummary = { class_name: string; term: string; learners: number; average_percentage: string; highest_percentage: string; lowest_percentage: string };

const sampleBands = [
  { label: "A", minimum_percentage: 80, maximum_percentage: 100, description: "Excellent", is_passing: true },
  { label: "B", minimum_percentage: 60, maximum_percentage: 79.99, description: "Good", is_passing: true },
  { label: "C", minimum_percentage: 50, maximum_percentage: 59.99, description: "Satisfactory", is_passing: true },
  { label: "D", minimum_percentage: 0, maximum_percentage: 49.99, description: "Needs improvement", is_passing: false }
];

export default function AcademicGradingPanel() {
  const [scales, setScales] = useState<Scale[]>([]);
  const [classes, setClasses] = useState<ClassSummary[]>([]);
  const [name, setName] = useState("");
  const [bandsJson, setBandsJson] = useState(JSON.stringify(sampleBands, null, 2));
  const [makeDefault, setMakeDefault] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      const [scaleResponse, analyticsResponse] = await Promise.all([
        apiFetch("/schools/grading-scales/"),
        apiFetch("/schools/academic/performance-analytics/")
      ]);
      if (!scaleResponse.ok) throw new Error(await readApiError(scaleResponse, "Unable to load grading scales."));
      if (!analyticsResponse.ok) throw new Error(await readApiError(analyticsResponse, "Unable to load academic analytics."));
      const [scaleData, analyticsData] = await Promise.all([scaleResponse.json(), analyticsResponse.json()]);
      setScales(Array.isArray(scaleData) ? scaleData : []);
      setClasses(Array.isArray(analyticsData.classes) ? analyticsData.classes : []);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to load academic grading data."); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const createScale = async (event: React.FormEvent) => {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      let bands: unknown;
      try { bands = JSON.parse(bandsJson); } catch { throw new Error("Grading bands must be valid JSON."); }
      if (!Array.isArray(bands)) throw new Error("Grading bands must be a JSON array.");
      const response = await apiFetch("/schools/grading-scales/", {
        method: "POST",
        body: JSON.stringify({ name, is_default: makeDefault, bands })
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to save grading scale."));
      setName(""); setNotice("Grading scale created."); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to save grading scale."); }
    finally { setBusy(false); }
  };

  return <section className="admin-panel">
    <div className="panel-heading"><div><span className="eyebrow">ACADEMIC INSIGHTS</span><h2>Grading scales & performance</h2><p>Set your school's own percentage bands. These rules are not imposed by ZIM EDU.</p></div><button className="admin-refresh" onClick={() => void load()}>Refresh</button></div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {notice && <div className="admin-notice" role="status">{notice}</div>}
    <form className="assessment-form" onSubmit={createScale}>
      <h3>Create a grading scale</h3>
      <label>Scale name<input required maxLength={100} value={name} onChange={e => setName(e.target.value)} placeholder="e.g. Junior School grading" /></label>
      <label className="assessment-wide">Percentage bands (JSON)<textarea required rows={9} value={bandsJson} onChange={e => setBandsJson(e.target.value)} /></label>
      <label><input type="checkbox" checked={makeDefault} onChange={e => setMakeDefault(e.target.checked)} /> Set as school's default scale</label>
      <p className="assessment-wide">Each band needs label, minimum_percentage, maximum_percentage, description and is_passing. Ranges are inclusive, from 0 to 100, and must not overlap. The displayed sample is editable and is not an official examination grading policy.</p>
      <button className="button" disabled={busy || !name.trim()}>{busy ? "Saving…" : "Save grading scale"}</button>
    </form>
    <div className="assessment-card-list">
      {scales.map(scale => <article className="assessment-card" key={scale.id}>
        <div><b>{scale.name}</b><small>{scale.is_default ? "Default scale" : "Additional scale"}</small>
          {scale.bands.map(band => <small key={band.id}>{band.label}: {band.minimum_percentage}%–{band.maximum_percentage}% · {band.description} · {band.is_passing ? "Pass" : "Not pass"}</small>)}
        </div>
      </article>)}
      {scales.length === 0 && <p className="table-empty">No grading scales configured yet.</p>}
    </div>
    <div className="panel-heading"><div><span className="eyebrow">PUBLISHED RESULTS</span><h3>Class performance summary</h3><p>Calculated from published report cards only. Draft results are excluded.</p></div></div>
    <div className="school-table-wrap"><table className="school-table"><thead><tr><th>CLASS</th><th>TERM</th><th>LEARNERS</th><th>AVERAGE</th><th>HIGHEST</th><th>LOWEST</th></tr></thead><tbody>
      {classes.map((item, index) => <tr key={item.class_name + item.term + index}><td>{item.class_name}</td><td>{item.term}</td><td>{item.learners}</td><td>{item.average_percentage}%</td><td>{item.highest_percentage}%</td><td>{item.lowest_percentage}%</td></tr>)}
      {classes.length === 0 && <tr><td colSpan={6} className="table-empty">No published class results are available yet.</td></tr>}
    </tbody></table></div>
  </section>;
}

import { useEffect, useState } from "react";
import { Award, RefreshCw } from "lucide-react";
import { apiFetch, readApiError } from "./api";

type Result = { id:number; assessment_title:string; subject:string; student_name:string; status:string; score:string|null; total_marks:string; attempt_number:number; submitted_at:string|null };
export default function FamilyAssessmentResults() {
  const [results,setResults]=useState<Result[]>([]);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState("");
  async function load() {
    setLoading(true);setError("");
    try {
      const response=await apiFetch("/schools/assessments/results/");
      if(!response.ok) throw new Error(await readApiError(response,"Unable to load linked learner results."));
      const data:unknown=await response.json();setResults(Array.isArray(data)?data as Result[]:[]);
    } catch(err) {setError(err instanceof Error?err.message:"Unable to load learner results.");}
    finally {setLoading(false);}
  }
  useEffect(()=>{void load();},[]);
  return <section className="admin-panel family-assessment-results">
    <div className="panel-heading"><div><span className="eyebrow">ACADEMIC PROGRESS</span><h2>Assessment results</h2><p>Marks and feedback released for learners linked to your account.</p></div><button className="admin-refresh" onClick={()=>void load()}><RefreshCw size={16}/> Refresh</button></div>
    {error&&<div className="admin-error" role="alert">{error}</div>}
    {loading?<p className="table-empty">Loading assessment results…</p>:results.length===0?<p className="table-empty">No assessment results are available for your linked learners yet.</p>:results.map(result=><article className="student-result-row" key={result.id}><div><b>{result.assessment_title}</b><small>{result.student_name} · {result.subject} · Attempt {result.attempt_number}</small></div><span className={`status-pill ${result.status==="marked"?"approved":"pending"}`}>{result.status.replace("_"," ")}</span><strong>{result.score===null?"Awaiting marking":`${result.score} / ${result.total_marks}`}</strong></article>)}
    <div className="resource-library-foot"><Award size={15}/> Results become visible when teachers complete marking.</div>
  </section>;
}

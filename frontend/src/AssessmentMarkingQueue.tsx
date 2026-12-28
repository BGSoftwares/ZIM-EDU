import { useCallback, useEffect, useState } from "react";
import { ClipboardCheck, RefreshCw, Save } from "lucide-react";
import { apiFetch, readApiError } from "./api";

type Assessment = { id:number; title:string; status:string; subject:string; class_name:string };
type MarkResponse = { id:number; question:string; answer:unknown; awarded_marks:string|null; maximum_marks:string; feedback:string; auto_marked:boolean };
type Attempt = { id:number; assessment_title:string; student_name:string; status:string; score:string|null; total_marks:string; attempt_number:number; responses:MarkResponse[] };
export default function AssessmentMarkingQueue() {
  const [assessments,setAssessments]=useState<Assessment[]>([]);
  const [selected,setSelected]=useState<number|null>(null);
  const [attempts,setAttempts]=useState<Attempt[]>([]);
  const [marks,setMarks]=useState<Record<number,string>>({});
  const [feedback,setFeedback]=useState<Record<number,string>>({});
  const [loading,setLoading]=useState(true);
  const [saving,setSaving]=useState<number|null>(null);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const load=useCallback(async()=>{
    setLoading(true);setError("");
    try{
      const response=await apiFetch("/schools/assessments/");
      if(!response.ok)throw new Error(await readApiError(response,"Unable to load assessments."));
      const data:unknown=await response.json();setAssessments(Array.isArray(data)?data as Assessment[]:[]);
    }catch(err){setError(err instanceof Error?err.message:"Unable to load assessments.");}
    finally{setLoading(false);}
  },[]);
  useEffect(()=>{void load();},[load]);
  async function open(id:number){
    setSelected(id);setError("");setNotice("");setAttempts([]);
    try{
      const response=await apiFetch(`/schools/assessments/${id}/results/`);
      if(!response.ok)throw new Error(await readApiError(response,"Unable to load assessment submissions."));
      const data:unknown=await response.json();setAttempts(Array.isArray(data)?data as Attempt[]:[]);
    }catch(err){setError(err instanceof Error?err.message:"Unable to load assessment submissions.");}
  }
  async function save(attempt:Attempt){
    const pending=attempt.responses.filter(row=>row.awarded_marks===null);
    if(!pending.length)return;
    setSaving(attempt.id);setError("");setNotice("");
    try{
      const payload=pending.map(row=>({response_id:row.id,awarded_marks:marks[row.id]??"",feedback:feedback[row.id]??""}));
      const response=await apiFetch(`/schools/assessments/attempts/${attempt.id}/mark/`,{method:"POST",body:JSON.stringify({responses:payload})});
      if(!response.ok)throw new Error(await readApiError(response,"Unable to save marks."));
      setNotice("Marks saved successfully.");
      if(selected!==null)await open(selected);
    }catch(err){setError(err instanceof Error?err.message:"Unable to save marks.");}
    finally{setSaving(null);}
  }
  return <section className="admin-panel assessment-marking-queue">
    <div className="panel-heading"><div><span className="eyebrow">TEACHER MARKING</span><h2>Submitted assessments</h2><p>Review written answers and complete pending marks.</p></div><button className="admin-refresh" onClick={()=>{void load();if(selected!==null)void open(selected);}}><RefreshCw size={16}/> Refresh</button></div>
    {error&&<div className="admin-error" role="alert">{error}</div>}{notice&&<div className="admin-notice" role="status">{notice}</div>}
    <div className="marking-assessment-list">{loading?<p className="table-empty">Loading assessments…</p>:assessments.filter(a=>a.status==="published"||a.status==="closed").length===0?<p className="table-empty">Published assessments will appear here.</p>:assessments.filter(a=>a.status==="published"||a.status==="closed").map(item=><button className={`marking-assessment-choice ${selected===item.id?"selected":""}`} key={item.id} onClick={()=>void open(item.id)}><span><b>{item.title}</b><small>{item.subject} · {item.class_name}</small></span><ClipboardCheck size={16}/></button>)}</div>
    {selected!==null&&<div className="marking-attempts">
      <h3>Submitted learner attempts</h3>
      {attempts.length===0?<p className="table-empty">No attempts have been submitted for this assessment yet.</p>:attempts.map(attempt=><article className="marking-attempt" key={attempt.id}>
        <div className="marking-attempt-head"><div><b>{attempt.student_name}</b><small>Attempt {attempt.attempt_number} · {attempt.status.replace("_"," ")}</small></div><strong>{attempt.score===null?"Awaiting marks":`${attempt.score} / ${attempt.total_marks}`}</strong></div>
        {attempt.responses.map(row=><div className="marking-response" key={row.id}><b>{row.question}</b><p>{typeof row.answer==="string"?row.answer:JSON.stringify(row.answer)}</p>{row.awarded_marks===null?<div className="marking-inputs"><label>Marks (max {row.maximum_marks})<input type="number" min="0" max={row.maximum_marks} step="0.5" value={marks[row.id]??""} onChange={event=>setMarks(current=>({...current,[row.id]:event.target.value}))}/></label><label>Feedback<input value={feedback[row.id]??""} onChange={event=>setFeedback(current=>({...current,[row.id]:event.target.value}))} placeholder="Optional feedback"/></label></div>:<small className="marking-saved">{row.awarded_marks} / {row.maximum_marks} marks{row.feedback? ` · ${row.feedback}`:""}</small>}</div>)}
        {attempt.responses.some(row=>row.awarded_marks===null)&&<button className="button marking-save" disabled={saving===attempt.id||attempt.responses.some(row=>row.awarded_marks===null&&(!marks[row.id]||Number(marks[row.id])<0||Number(marks[row.id])>Number(row.maximum_marks)))} onClick={()=>void save(attempt)}><Save size={15}/>{saving===attempt.id?"Saving marks…":"Save marks"}</button>}
      </article>)}
    </div>}
  </section>;
}

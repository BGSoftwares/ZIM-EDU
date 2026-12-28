import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { CalendarDays, ClipboardCheck, RefreshCw } from "lucide-react";
import { apiFetch, readApiError } from "./api";

type Role = "school_admin"|"teacher"|"student"|"parent";
type Option = {id:number;name:string};
type Slot = {id:number;class_group_id:number;class_name:string;grade:string;subject:string;teacher:string;weekday:number;start_time:string;end_time:string;room:string};
type Register = {id:number;class_group_id:number;class_name:string;session_date:string;period_label:string;subject:string;records:{student_id:number;student:string;status:string;note:string}[]};
type Roster = {student_id:number;name:string};
const days=["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"];

export default function AcademicOperationsPanel({role}:{role:Role}){
 const [slots,setSlots]=useState<Slot[]>([]),[sessions,setSessions]=useState<Register[]>([]);
 const [classes,setClasses]=useState<Option[]>([]),[subjects,setSubjects]=useState<Option[]>([]),[teachers,setTeachers]=useState<Option[]>([]);
 const [roster,setRoster]=useState<Roster[]>([]),[marks,setMarks]=useState<Record<number,string>>({});
 const [classId,setClassId]=useState(""),[loading,setLoading]=useState(false),[saving,setSaving]=useState(false),[error,setError]=useState(""),[notice,setNotice]=useState("");
 const [slot,setSlot]=useState({class_group:"",subject:"",teacher:"",weekday:"0",start_time:"08:00",end_time:"08:40",room:""});
 const [attendance,setAttendance]=useState({session_date:new Date().toISOString().slice(0,10),period_label:"Daily register",subject:"",notes:""});
 const load=useCallback(async()=>{
  setLoading(true);setError("");
  try{
   const [t,a]=await Promise.all([apiFetch("/schools/academic/timetable/"),apiFetch("/schools/academic/attendance/")]);
   if(!t.ok)throw new Error(await readApiError(t,"Unable to load the timetable."));
   if(!a.ok)throw new Error(await readApiError(a,"Unable to load attendance records."));
   const td=await t.json(),ad=await a.json();setSlots(Array.isArray(td.entries)?td.entries:[]);setSessions(Array.isArray(ad.sessions)?ad.sessions:[]);
   if(role==="school_admin"){
    const [c,s,m]=await Promise.all([apiFetch("/schools/academic/classes/"),apiFetch("/schools/academic/subjects/"),apiFetch("/schools/members/")]);
    if(!c.ok||!s.ok||!m.ok)throw new Error("Unable to load academic configuration for timetable management.");
    const cd=await c.json(),sd=await s.json(),md=await m.json();
    setClasses((cd||[]).filter((x:any)=>x.is_active).map((x:any)=>({id:x.id,name:x.name})));setSubjects((sd||[]).filter((x:any)=>x.is_active).map((x:any)=>({id:x.id,name:x.name})));
    setTeachers((md||[]).filter((x:any)=>x.role==="teacher"&&x.is_active).map((x:any)=>({id:x.id,name:[x.first_name,x.last_name].filter(Boolean).join(" ")||x.username})));
   }else if(role==="teacher"){
    const r=await apiFetch("/schools/academic/teacher-overview/");if(!r.ok)throw new Error(await readApiError(r,"Unable to load your teaching allocations."));
    const d=await r.json();setClasses((d.assignments||[]).map((x:any)=>({id:x.class_group_id,name:x.class_name})).filter((x:any,i:number,arr:any[])=>arr.findIndex(y=>y.id===x.id)===i));
    setSubjects((d.assignments||[]).map((x:any)=>({id:x.subject_id,name:x.subject})).filter((x:any,i:number,arr:any[])=>arr.findIndex(y=>y.id===x.id)===i));
   }
  }catch(e){setError(e instanceof Error?e.message:"Unable to load academic operations.");}
  finally{setLoading(false);}
 },[role]);
 useEffect(()=>{void load();},[load]);
 async function loadRoster(id:string){
  setClassId(id);setRoster([]);setMarks({});
  if(!id)return;
  try{const r=await apiFetch("/schools/academic/attendance/?class_group="+encodeURIComponent(id)+"&roster=1");if(!r.ok)throw new Error(await readApiError(r,"Unable to load class register."));const d=await r.json();const list=d.roster||[];setRoster(list);setMarks(Object.fromEntries(list.map((x:Roster)=>[x.student_id,"present"])));}
  catch(e){setError(e instanceof Error?e.message:"Unable to load class register.");}
 }
 useEffect(()=>{
  if(!classId||!roster.length||(role!=="school_admin"&&role!=="teacher"))return;
  let active=true;
  const params=new URLSearchParams({class_group:classId,from:attendance.session_date,to:attendance.session_date});
  apiFetch("/schools/academic/attendance/?"+params.toString()).then(async response=>{
   if(!response.ok)return;
   const data=await response.json();
   const existing=(data.sessions||[]).find((item:Register)=>item.period_label===attendance.period_label);
   if(active)setMarks(existing?Object.fromEntries(existing.records.map((item:{student_id:number;status:string})=>[item.student_id,item.status])):Object.fromEntries(roster.map(item=>[item.student_id,"present"])));
  }).catch(()=>{});
  return()=>{active=false;};
 },[classId,roster,attendance.session_date,attendance.period_label,role]);
 async function saveSlot(event:FormEvent<HTMLFormElement>){
  event.preventDefault();setSaving(true);setError("");setNotice("");
  try{const r=await apiFetch("/schools/academic/timetable/",{method:"POST",body:JSON.stringify(slot)});if(!r.ok)throw new Error(await readApiError(r,"Unable to save timetable slot."));setNotice("Timetable lesson saved.");await load();}
  catch(e){setError(e instanceof Error?e.message:"Unable to save timetable slot.");}finally{setSaving(false);}
 }
 async function removeSlot(id:number){
  if(!window.confirm("Remove this timetable entry?"))return;
  setError("");try{const r=await apiFetch("/schools/academic/timetable/?id="+id,{method:"DELETE"});if(!r.ok)throw new Error(await readApiError(r,"Unable to remove timetable entry."));setNotice("Timetable entry removed.");await load();}
  catch(e){setError(e instanceof Error?e.message:"Unable to remove timetable entry.");}
 }
 async function saveAttendance(event:FormEvent<HTMLFormElement>){
  event.preventDefault();setSaving(true);setError("");setNotice("");
  try{const r=await apiFetch("/schools/academic/attendance/",{method:"POST",body:JSON.stringify({class_group:classId,...attendance,records:roster.map(x=>({student_id:x.student_id,status:marks[x.student_id]||"present"}))})});if(!r.ok)throw new Error(await readApiError(r,"Unable to save attendance."));setNotice("Attendance register saved.");await load();}
  catch(e){setError(e instanceof Error?e.message:"Unable to save attendance.");}finally{setSaving(false);}
 }
 return <section className="admin-panel">
  <div className="panel-heading"><div><span className="eyebrow">ACADEMIC ADMINISTRATION</span><h2><CalendarDays size={18}/> Timetables & attendance</h2><p>Manage lesson schedules and maintain daily class registers.</p></div><button className="admin-refresh" onClick={()=>void load()} disabled={loading}><RefreshCw size={15}/> Refresh</button></div>
  {error&&<div className="admin-error" role="alert">{error}</div>}{notice&&<div className="admin-notice" role="status">{notice}</div>}
  {role==="school_admin"&&<><h3>Create timetable lesson</h3><form className="member-form" onSubmit={saveSlot}>
   <label>Class<select required value={slot.class_group} onChange={e=>setSlot({...slot,class_group:e.target.value})}><option value="">Select class</option>{classes.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
   <label>Subject<select required value={slot.subject} onChange={e=>setSlot({...slot,subject:e.target.value})}><option value="">Select subject</option>{subjects.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
   <label>Teacher allocation<select required value={slot.teacher} onChange={e=>setSlot({...slot,teacher:e.target.value})}><option value="">Select teacher</option>{teachers.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
   <label>Day<select value={slot.weekday} onChange={e=>setSlot({...slot,weekday:e.target.value})}>{days.map((x,i)=><option key={x} value={i}>{x}</option>)}</select></label>
   <label>Start time<input type="time" required value={slot.start_time} onChange={e=>setSlot({...slot,start_time:e.target.value})}/></label>
   <label>End time<input type="time" required value={slot.end_time} onChange={e=>setSlot({...slot,end_time:e.target.value})}/></label>
   <label>Room / venue<input maxLength={80} value={slot.room} onChange={e=>setSlot({...slot,room:e.target.value})}/></label>
   <div className="member-form-actions"><small>Teacher must already be allocated to this class and subject. Overlapping class or teacher slots are rejected.</small><button className="button" disabled={saving}>{saving?"Saving…":"Add lesson"}</button></div>
  </form></>}
  <h3>Weekly timetable</h3><div className="school-table-wrap"><table className="school-table"><thead><tr><th>DAY / TIME</th><th>CLASS</th><th>SUBJECT</th><th>TEACHER</th><th>ROOM</th>{role==="school_admin"&&<th>ACTION</th>}</tr></thead><tbody>{slots.map(x=><tr key={x.id}><td>{days[x.weekday]}<small>{x.start_time}–{x.end_time}</small></td><td>{x.class_name}</td><td>{x.subject}</td><td>{x.teacher}</td><td>{x.room||"—"}</td>{role==="school_admin"&&<td><button className="admin-refresh" onClick={()=>void removeSlot(x.id)}>Remove</button></td>}</tr>)}{!slots.length&&<tr><td colSpan={role==="school_admin"?6:5} className="table-empty">{loading?"Loading timetable…":"No timetable lessons have been published."}</td></tr>}</tbody></table></div>
  {(role==="school_admin"||role==="teacher")&&<><h3><ClipboardCheck size={17}/> Take class attendance</h3><form className="member-form" onSubmit={saveAttendance}>
   <label>Class<select required value={classId} onChange={e=>void loadRoster(e.target.value)}><option value="">Select class</option>{classes.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
   <label>Date<input type="date" required value={attendance.session_date} onChange={e=>setAttendance({...attendance,session_date:e.target.value})}/></label>
   <label>Register / period<input maxLength={60} required value={attendance.period_label} onChange={e=>setAttendance({...attendance,period_label:e.target.value})}/></label>
   <label>Subject (optional)<select value={attendance.subject} onChange={e=>setAttendance({...attendance,subject:e.target.value})}><option value="">Daily register</option>{subjects.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
   <label className="member-password">Notes<input maxLength={500} value={attendance.notes} onChange={e=>setAttendance({...attendance,notes:e.target.value})}/></label>
   {roster.length>0&&<div className="school-table-wrap"><table className="school-table"><thead><tr><th>LEARNER</th><th>STATUS</th></tr></thead><tbody>{roster.map(x=><tr key={x.student_id}><td>{x.name}</td><td><select value={marks[x.student_id]||"present"} onChange={e=>setMarks(v=>({...v,[x.student_id]:e.target.value}))}><option value="present">Present</option><option value="absent">Absent</option><option value="late">Late</option><option value="excused">Excused</option></select></td></tr>)}</tbody></table></div>}
   <div className="member-form-actions"><small>{roster.length} active learners loaded. Every active learner must receive a status.</small><button className="button" disabled={saving||!classId||!roster.length}>{saving?"Saving…":"Save attendance register"}</button></div>
  </form></>}
  <h3>Recent attendance</h3><div className="school-table-wrap"><table className="school-table"><thead><tr><th>DATE</th><th>CLASS</th><th>REGISTER</th><th>SUBJECT</th><th>MARKED</th><th>SUMMARY</th></tr></thead><tbody>{sessions.map(x=><tr key={x.id}><td>{x.session_date}</td><td>{x.class_name}</td><td>{x.period_label}</td><td>{x.subject}</td><td>{x.records.length}</td><td>{x.records.filter(y=>y.status==="present").length} present · {x.records.filter(y=>y.status==="absent").length} absent · {x.records.filter(y=>y.status==="late").length} late</td></tr>)}{!sessions.length&&<tr><td colSpan={6} className="table-empty">No attendance registers have been recorded.</td></tr>}</tbody></table></div>
 </section>;
}

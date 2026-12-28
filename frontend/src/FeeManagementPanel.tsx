import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiFetch, readApiError } from "./api";

type Role = "school_admin" | "finance_officer" | "parent" | "student";
type Option = { id: number; name: string; academic_year?: number };
type FeeInvoice = {
  id:number; number:string; currency:string; total:string; paid:string; pending:string; balance:string;
  status:string; due_at:string|null; term:string; academic_year:string; class_name:string;
  student?:{id:number;name:string}; items:{description:string;amount:string}[];
  payments:{id:number;provider:string;reference:string;amount:string;status:string}[];
};
type PendingPayment = {id:number;invoice_number:string;learner:string;provider:string;reference:string;amount:string;currency:string;submitted_by:string;submitted_at:string};

export default function FeeManagementPanel({role}:{role:Role}) {
  const finance = role === "school_admin" || role === "finance_officer";
  const [invoices,setInvoices]=useState<FeeInvoice[]>([]);
  const [schedules,setSchedules]=useState<{id:number;name:string;class_group:string;term:string;currency:string;items:{description:string;amount:string}[]}[]>([]);
  const [years,setYears]=useState<Option[]>([]);
  const [terms,setTerms]=useState<Option[]>([]);
  const [classes,setClasses]=useState<Option[]>([]);
  const [pending,setPending]=useState<PendingPayment[]>([]);
  const [receiver,setReceiver]=useState("");
  const [scheduleForm,setScheduleForm]=useState({name:"Term fees",academic_year:"",term:"",class_group:"",currency:"USD",items:'[\n  {"description":"Tuition fees","amount":"100.00"}\n]'});
  const [generate,setGenerate]=useState({schedule:"",due_at:""});
  const [paymentForms,setPaymentForms]=useState<Record<number,{provider_reference:string;amount:string;provider:string}>>({});
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");

  const load=useCallback(async()=>{
    setBusy(true);setError("");
    try{
      const invoiceResponse=await apiFetch("/schools/billing/fees/invoices/");
      if(!invoiceResponse.ok)throw new Error(await readApiError(invoiceResponse,"Unable to load learner fee invoices."));
      const invoiceData=await invoiceResponse.json();
      setInvoices(Array.isArray(invoiceData.invoices)?invoiceData.invoices:[]);
      if(finance){
        const [scheduleResponse,pendingResponse,reportResponse]=await Promise.all([
          apiFetch("/schools/billing/fees/schedules/"),apiFetch("/schools/billing/fees/payments/pending/"),apiFetch("/schools/billing/fees/reports/")
        ]);
        if(!scheduleResponse.ok)throw new Error(await readApiError(scheduleResponse,"Unable to load fee schedules."));
        if(!pendingResponse.ok)throw new Error(await readApiError(pendingResponse,"Unable to load pending payments."));
        const [scheduleData,pendingData]=await Promise.all([scheduleResponse.json(),pendingResponse.json()]);
        setSchedules(scheduleData.schedules||[]);setYears(scheduleData.academic_years||[]);setTerms(scheduleData.terms||[]);setClasses(scheduleData.classes||[]);
        setPending(Array.isArray(pendingData)?pendingData:[]);
      }else{
        const instructionResponse=await apiFetch("/schools/billing/ecocash/instructions/");
        if(instructionResponse.ok){const instructionData=await instructionResponse.json();setReceiver(instructionData.receiver_number||"");}
      }
    }catch(e){setError(e instanceof Error?e.message:"Unable to load fee information.");}
    finally{setBusy(false);}
  },[finance]);
  useEffect(()=>{void load();},[load]);

  async function createSchedule(event:FormEvent){
    event.preventDefault();setBusy(true);setError("");setNotice("");
    try{
      let items:unknown;try{items=JSON.parse(scheduleForm.items);}catch{throw new Error("Fee items must be valid JSON.");}
      const response=await apiFetch("/schools/billing/fees/schedules/",{method:"POST",body:JSON.stringify({...scheduleForm,items})});
      if(!response.ok)throw new Error(await readApiError(response,"Unable to create fee schedule."));
      setNotice("Fee schedule created.");await load();
    }catch(e){setError(e instanceof Error?e.message:"Unable to create fee schedule.");}
    finally{setBusy(false);}
  }

  async function generateInvoices(event:FormEvent){
    event.preventDefault();setBusy(true);setError("");setNotice("");
    try{
      const response=await apiFetch("/schools/billing/fees/invoices/",{method:"POST",body:JSON.stringify(generate)});
      if(!response.ok)throw new Error(await readApiError(response,"Unable to generate learner invoices."));
      const result=await response.json();setNotice(`Invoices generated: ${result.created}; already invoiced: ${result.already_invoiced}.`);await load();
    }catch(e){setError(e instanceof Error?e.message:"Unable to generate invoices.");}
    finally{setBusy(false);}
  }

  async function submitPayment(invoice:FeeInvoice){
    const form=paymentForms[invoice.id];if(!form)return;setBusy(true);setError("");setNotice("");
    try{
      const response=await apiFetch(`/schools/billing/fees/invoices/${invoice.id}/payments/`,{method:"POST",body:JSON.stringify(form)});
      if(!response.ok)throw new Error(await readApiError(response,"Unable to submit payment."));
      setNotice("Payment reference submitted. The school finance office must verify it before your balance changes.");
      setPaymentForms(current=>({...current,[invoice.id]:{provider_reference:"",amount:"",provider:"ecocash"}}));await load();
    }catch(e){setError(e instanceof Error?e.message:"Unable to submit payment.");}
    finally{setBusy(false);}
  }

  async function reviewPayment(payment:PendingPayment,decision:"verify"|"reject"){
    setBusy(true);setError("");setNotice("");
    try{
      const response=await apiFetch(`/schools/billing/fees/payments/${payment.id}/review/`,{method:"POST",body:JSON.stringify({decision})});
      if(!response.ok)throw new Error(await readApiError(response,"Unable to review payment."));
      setNotice(`Payment ${decision==="verify"?"verified":"rejected"}.`);await load();
    }catch(e){setError(e instanceof Error?e.message:"Unable to review payment.");}
    finally{setBusy(false);}
  }

  async function openReceipt(invoice:FeeInvoice){
    const popup=window.open("","_blank");if(!popup){setError("Allow pop-ups to view the receipt.");return;}
    try{const response=await apiFetch(`/schools/billing/fees/invoices/${invoice.id}/receipt/`);if(!response.ok)throw new Error(await readApiError(response,"Receipt is not available until payment is verified."));popup.document.open();popup.document.write(await response.text());popup.document.close();}
    catch(e){popup.close();setError(e instanceof Error?e.message:"Unable to open receipt.");}
  }

  const availableTerms=terms.filter(item=>!scheduleForm.academic_year||item.academic_year===Number(scheduleForm.academic_year));
  const availableClasses=classes.filter(item=>!scheduleForm.academic_year||item.academic_year===Number(scheduleForm.academic_year));
  return <section className="admin-panel">
    <div className="panel-heading"><div><span className="eyebrow">SCHOOL FINANCE / LEARNER ACCOUNTS</span><h2>School fees and payments</h2><p>Term fee schedules, learner invoices and verified payment balances. Currency totals remain separate.</p></div><button className="admin-refresh" onClick={()=>void load()} disabled={busy}>Refresh</button></div>
    {error&&<div className="admin-error" role="alert">{error}</div>}{notice&&<div className="admin-notice" role="status">{notice}</div>}
    {finance&&<>
      {role==="school_admin"&&<form className="member-form" onSubmit={createSchedule}>
        <h3>Create a term fee schedule</h3>
        <label>Schedule name<input required maxLength={140} value={scheduleForm.name} onChange={e=>setScheduleForm({...scheduleForm,name:e.target.value})}/></label>
        <label>Academic year<select required value={scheduleForm.academic_year} onChange={e=>setScheduleForm({...scheduleForm,academic_year:e.target.value,term:"",class_group:""})}><option value="">Select year</option>{years.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
        <label>Term<select required value={scheduleForm.term} onChange={e=>setScheduleForm({...scheduleForm,term:e.target.value})}><option value="">Select term</option>{availableTerms.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
        <label>Class<select required value={scheduleForm.class_group} onChange={e=>setScheduleForm({...scheduleForm,class_group:e.target.value})}><option value="">Select class</option>{availableClasses.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
        <label>Currency<select value={scheduleForm.currency} onChange={e=>setScheduleForm({...scheduleForm,currency:e.target.value})}><option>USD</option><option>ZWG</option><option>ZAR</option><option>GBP</option></select></label>
        <label className="member-password">Fee items (JSON)<textarea rows={5} value={scheduleForm.items} onChange={e=>setScheduleForm({...scheduleForm,items:e.target.value})}/></label>
        <div className="member-form-actions"><small>Amounts must be positive. Schedule items are copied onto invoices when generated.</small><button className="button" disabled={busy}>Save fee schedule</button></div>
      </form>}
      <div className="panel-heading"><div><h3>Fee schedules</h3></div></div>
      <div className="teacher-assignment-grid">{schedules.map(item=><article className="teacher-assignment-card" key={item.id}><div className="teacher-assignment-main"><b>{item.name}</b><span>{item.class_group} · {item.term}</span>{item.items.map((line,i)=><small key={i}>{line.description}: {item.currency} {line.amount}</small>)}</div></article>)}{schedules.length===0&&<p className="table-empty">No fee schedules have been created.</p>}</div>
      {role==="school_admin"&&<form className="member-form" onSubmit={generateInvoices}>
        <h3>Generate learner invoices</h3>
        <label>Fee schedule<select required value={generate.schedule} onChange={e=>setGenerate({...generate,schedule:e.target.value})}><option value="">Select schedule</option>{schedules.map(x=><option key={x.id} value={x.id}>{x.name} · {x.class_group} · {x.term}</option>)}</select></label>
        <label>Due date<input type="date" value={generate.due_at} onChange={e=>setGenerate({...generate,due_at:e.target.value})}/></label>
        <div className="member-form-actions"><small>Creates one invoice for each active learner. Re-running is safe and skips learners already invoiced for that term.</small><button className="button" disabled={busy||!generate.schedule}>Generate invoices</button></div>
      </form>}
      <h3>Pending payment verification</h3>
      <div className="school-table-wrap"><table className="school-table"><thead><tr><th>LEARNER / INVOICE</th><th>METHOD / REFERENCE</th><th>AMOUNT</th><th>ACTION</th></tr></thead><tbody>
        {pending.map(p=><tr key={p.id}><td><b>{p.learner}</b><small>{p.invoice_number}</small></td><td>{p.provider.toUpperCase()}<small>{p.reference}</small></td><td>{p.currency} {p.amount}</td><td><button className="admin-refresh" disabled={busy} onClick={()=>void reviewPayment(p,"verify")}>Verify</button> <button className="admin-refresh" disabled={busy} onClick={()=>void reviewPayment(p,"reject")}>Reject</button></td></tr>)}
        {pending.length===0&&<tr><td colSpan={4} className="table-empty">No pending fee payments.</td></tr>}
      </tbody></table></div>
      <h3>Fee balances</h3>
    </>}
    {!finance&&<div className="admin-notice">EcoCash recipient: <b>{receiver||"Contact your school for payment instructions"}</b>. Submit the transaction reference only after completing payment. Your balance changes after school verification.</div>}
    <div className="school-table-wrap"><table className="school-table"><thead><tr><th>INVOICE / LEARNER</th><th>TERM</th><th>TOTAL</th><th>PAID</th><th>BALANCE</th><th>STATUS</th><th>ACTION</th></tr></thead><tbody>
      {invoices.map(invoice=><tr key={invoice.id}><td><b>{invoice.number}</b>{invoice.student&&<small>{invoice.student.name}</small>}</td><td>{invoice.term} · {invoice.academic_year}</td><td>{invoice.currency} {invoice.total}</td><td>{invoice.paid}</td><td><b>{invoice.balance}</b></td><td>{invoice.status.replace("_"," ")}</td><td>
        {invoice.payments.some(p=>p.status==="verified")&&<button className="admin-refresh" onClick={()=>void openReceipt(invoice)}>Receipt</button>}
        {!finance&&Number(invoice.balance)>0&&<details><summary>Submit payment</summary><div className="member-form"><label>Method<select value={paymentForms[invoice.id]?.provider||"ecocash"} onChange={e=>setPaymentForms(c=>({...c,[invoice.id]:{provider:e.target.value,provider_reference:c[invoice.id]?.provider_reference||"",amount:c[invoice.id]?.amount||""}}))}><option value="ecocash">EcoCash</option><option value="bank">Bank transfer</option><option value="cash">Cash at school</option></select></label><label>Amount<input type="number" min="0.01" max={invoice.balance} step="0.01" value={paymentForms[invoice.id]?.amount||""} onChange={e=>setPaymentForms(c=>({...c,[invoice.id]:{provider:c[invoice.id]?.provider||"ecocash",provider_reference:c[invoice.id]?.provider_reference||"",amount:e.target.value}}))}/></label><label>Transaction reference<input required maxLength={120} value={paymentForms[invoice.id]?.provider_reference||""} onChange={e=>setPaymentForms(c=>({...c,[invoice.id]:{provider:c[invoice.id]?.provider||"ecocash",amount:c[invoice.id]?.amount||"",provider_reference:e.target.value}}))}/></label><button className="button" disabled={busy||!paymentForms[invoice.id]?.amount||!paymentForms[invoice.id]?.provider_reference} onClick={()=>void submitPayment(invoice)}>Submit reference</button></div></details>}
      </td></tr>)}
      {invoices.length===0&&<tr><td colSpan={7} className="table-empty">No learner fee invoices are available.</td></tr>}
    </tbody></table></div>
  </section>;
}

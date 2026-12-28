import { FormEvent, useCallback, useEffect, useState } from "react";
import { Download, PlusCircle, RefreshCw, Wallet } from "lucide-react";
import { API_BASE, apiFetch, readApiError } from "./api";

type Entry = { id:number; direction:"income"|"expense"; category:string; amount:string; currency:string; transaction_date:string; reference:string; description:string; reversal_of:number|null; recorded_by:string };
type Summary = { currency:string; income:string; expenses:string; net:string };

const initial = { direction:"income" as "income"|"expense", category:"School fees", amount:"", currency:"USD", transaction_date:new Date().toISOString().slice(0,10), reference:"", description:"" };

export default function SchoolCashbookPanel() {
  const [entries,setEntries]=useState<Entry[]>([]);
  const [summaries,setSummaries]=useState<Summary[]>([]);
  const [form,setForm]=useState(initial);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const load=useCallback(async()=>{
    setBusy(true);setError("");
    try { const response=await apiFetch("/schools/billing/cashbook/"); if(!response.ok) throw new Error(await readApiError(response,"Unable to load the school cashbook.")); const data=await response.json(); setEntries(Array.isArray(data.entries)?data.entries:[]);setSummaries(Array.isArray(data.currency_summaries)?data.currency_summaries:[]); }
    catch(e){setError(e instanceof Error?e.message:"Unable to load the cashbook.");}
    finally{setBusy(false);}
  },[]);
  useEffect(()=>{void load();},[load]);
  async function submit(event:FormEvent<HTMLFormElement>){
    event.preventDefault();setBusy(true);setError("");setNotice("");
    try { const response=await apiFetch("/schools/billing/cashbook/",{method:"POST",body:JSON.stringify(form)}); if(!response.ok) throw new Error(await readApiError(response,"Unable to record this transaction.")); setForm(initial);setNotice("Transaction recorded in the immutable school cashbook.");await load(); }
    catch(e){setError(e instanceof Error?e.message:"Unable to record this transaction.");}
    finally{setBusy(false);}
  }
  return <section className="admin-panel">
    <div className="panel-heading"><div><span className="eyebrow">SCHOOL FINANCE / ACCOUNTING</span><h2><Wallet size={18}/> School cashbook</h2><p>Record income and operating expenses. Entries cannot be edited or deleted; corrections are made through reversals.</p></div><div className="row-actions"><a className="admin-refresh" href={`${API_BASE}/schools/billing/cashbook/export/`}><Download size={15}/> Export CSV</a><button className="admin-refresh" onClick={()=>void load()} disabled={busy}><RefreshCw size={15}/> Refresh</button></div></div>
    {error&&<div className="admin-error" role="alert">{error}</div>}{notice&&<div className="admin-notice" role="status">{notice}</div>}
    <div className="admin-stats">{summaries.map(item=><article key={item.currency}><small>{item.currency} · Income</small><strong>{item.income}</strong><em>Expenses: {item.expenses}</em><em>Net: {item.net}</em></article>)}{summaries.length===0&&<article><small>Cashbook balance</small><strong>—</strong><em>No entries recorded yet</em></article>}</div>
    <h3>Record transaction</h3>
    <form className="member-form" onSubmit={submit}>
      <label>Transaction type<select value={form.direction} onChange={e=>setForm({...form,direction:e.target.value as "income"|"expense"})}><option value="income">Income received</option><option value="expense">Expense paid</option></select></label>
      <label>Category<input required maxLength={40} value={form.category} onChange={e=>setForm({...form,category:e.target.value})}/></label>
      <label>Amount<input required type="number" min="0.01" step="0.01" value={form.amount} onChange={e=>setForm({...form,amount:e.target.value})}/></label>
      <label>Currency<select value={form.currency} onChange={e=>setForm({...form,currency:e.target.value})}><option>USD</option><option>ZWG</option><option>ZAR</option><option>GBP</option></select></label>
      <label>Date<input required type="date" value={form.transaction_date} onChange={e=>setForm({...form,transaction_date:e.target.value})}/></label>
      <label>Reference<input maxLength={100} value={form.reference} onChange={e=>setForm({...form,reference:e.target.value})}/></label>
      <label className="member-password">Description<input required maxLength={500} value={form.description} onChange={e=>setForm({...form,description:e.target.value})}/></label>
      <div className="member-form-actions"><small>Use the currency actually received or paid. Do not combine USD and ZWG totals.</small><button className="button" type="submit" disabled={busy||!form.amount}>{busy?"Saving…":<><PlusCircle size={15}/> Record transaction</>}</button></div>
    </form>
    <h3>Recent transactions</h3><div className="school-table-wrap"><table className="school-table"><thead><tr><th>DATE / CATEGORY</th><th>TYPE</th><th>AMOUNT</th><th>REFERENCE</th><th>DESCRIPTION</th><th>RECORDED BY</th></tr></thead><tbody>{entries.map(item=><tr key={item.id}><td>{item.transaction_date}<small>{item.category}</small></td><td><span className={"status-pill "+(item.direction==="income"?"approved":"pending")}>{item.direction}</span></td><td><b>{item.currency} {item.amount}</b></td><td>{item.reference||"—"}</td><td>{item.description}{item.reversal_of&&<small>Reversal of entry #{item.reversal_of}</small>}</td><td>{item.recorded_by}</td></tr>)}{entries.length===0&&<tr><td colSpan={6} className="table-empty">{busy?"Loading cashbook…":"No school transactions recorded yet."}</td></tr>}</tbody></table></div>
  </section>;
}

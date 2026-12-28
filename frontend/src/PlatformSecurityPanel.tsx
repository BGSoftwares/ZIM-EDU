import { FormEvent, useEffect, useState } from "react";
import { AlertTriangle, RefreshCw, ShieldCheck, UserRoundCog } from "lucide-react";
import { apiFetch, readApiError } from "./api";

type SecurityEvent = { id:number; action:string; actor:string; target_type:string; target_id:string; ip_address:string|null; created_at:string; metadata:Record<string,string> };
type SecurityData = { events:SecurityEvent[]; suspicious_sources:{ip_address:string;failed_attempts_15m:number}[]; window_days:number };

export default function PlatformSecurityPanel() {
  const [data,setData]=useState<SecurityData|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState("");
  const [username,setUsername]=useState("");
  const [reason,setReason]=useState("");
  const [busy,setBusy]=useState(false);
  const [notice,setNotice]=useState("");

  async function load(){
    setLoading(true);setError("");
    try{const response=await apiFetch("/auth/platform/security/audit/");if(!response.ok)throw new Error(await readApiError(response,"Unable to load security activity."));setData(await response.json());}
    catch(e){setError(e instanceof Error?e.message:"Unable to load security activity.");}
    finally{setLoading(false);}
  }
  useEffect(()=>{void load();},[]);
  async function reset(event:FormEvent<HTMLFormElement>){
    event.preventDefault();setBusy(true);setError("");setNotice("");
    try{const response=await apiFetch("/auth/platform/security/mfa-reset/",{method:"POST",body:JSON.stringify({username,reason})});if(!response.ok)throw new Error(await readApiError(response,"Unable to reset administrator MFA."));const result=await response.json();setNotice(result.detail||"MFA reset recorded.");setUsername("");setReason("");await load();}
    catch(e){setError(e instanceof Error?e.message:"Unable to reset administrator MFA.");}
    finally{setBusy(false);}
  }
  return <section className="admin-panel" aria-labelledby="platform-security-title">
    <div className="panel-heading"><div><span className="eyebrow">PLATFORM GOVERNANCE</span><h2 id="platform-security-title">Security activity</h2><p>Authentication events from the last 30 days and repeated failed sign-ins.</p></div><button className="admin-refresh" type="button" onClick={load}><RefreshCw size={15}/> Refresh</button></div>
    {error&&<p className="admin-error" role="alert">{error}</p>}{notice&&<p className="admin-notice" role="status">{notice}</p>}
    <div className="admin-stats">
      <article><span className="stat-icon"><ShieldCheck/></span><small>Recent authentication events</small><strong>{data?.events.length??"—"}</strong><em>Latest 100 records</em></article>
      <article><span className="stat-icon amber"><AlertTriangle/></span><small>Sources requiring review</small><strong>{data?.suspicious_sources.length??"—"}</strong><em>5+ failures in 15 minutes</em></article>
    </div>
    <h3>Suspicious sign-in signals</h3>
    {loading?<p>Loading security events…</p>:!data?.suspicious_sources.length?<p>No source currently meets the failed-login review threshold.</p>:<div className="school-table-wrap"><table className="school-table"><thead><tr><th>Source IP</th><th>Failed attempts (15 min)</th></tr></thead><tbody>{data.suspicious_sources.map(item=><tr key={item.ip_address}><td>{item.ip_address}</td><td>{item.failed_attempts_15m}</td></tr>)}</tbody></table></div>}
    <h3>Authentication audit trail</h3>
    {loading?<p>Loading…</p>:<div className="school-table-wrap"><table className="school-table"><thead><tr><th>Time</th><th>Event</th><th>Actor</th><th>Target</th><th>Source IP</th></tr></thead><tbody>{data?.events.length?data.events.map(item=><tr key={item.id}><td>{new Date(item.created_at).toLocaleString()}</td><td>{item.action}</td><td>{item.actor}</td><td>{item.target_id||"—"}</td><td>{item.ip_address||"—"}</td></tr>):<tr><td colSpan={5} className="table-empty">No authentication events recorded in this period.</td></tr>}</tbody></table></div>}
    <div className="mfa-recovery-codes"><h3><UserRoundCog size={17}/> Administrator-assisted MFA reset</h3><p>Restricted to the primary platform superuser. The reset removes existing authenticator material and recovery-code hashes; it never reveals them. The reason is retained in the audit trail.</p><form className="auth-form" onSubmit={reset}><label>Platform administrator username<input value={username} onChange={e=>setUsername(e.target.value)} autoComplete="off" required/></label><label>Reason for reset<textarea value={reason} onChange={e=>setReason(e.target.value)} minLength={12} maxLength={500} required/></label><button className="button button-outline" type="submit" disabled={busy||reason.trim().length<12}>{busy?"Recording reset…":"Reset administrator MFA"}</button></form></div>
  </section>;
}

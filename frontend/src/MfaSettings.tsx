import { FormEvent, useEffect, useState } from "react";
import { CheckCircle2, Copy, KeyRound, ShieldCheck } from "lucide-react";
import { apiFetch, readApiError } from "./api";

export default function MfaSettings() {
  const [enabled, setEnabled] = useState(false);
  const [required, setRequired] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [secret, setSecret] = useState("");
  const [setupMessage, setSetupMessage] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [recoveryCodes, setRecoveryCodes] = useState<string[]>([]);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function loadStatus() {
    try {
      const response = await apiFetch("/auth/mfa/status/");
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load MFA status."));
      const data = await response.json();
      setEnabled(Boolean(data.enabled));
      setRequired(Boolean(data.required));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load MFA status.");
    } finally { setLoading(false); }
  }
  useEffect(() => { void loadStatus(); }, []);

  async function startSetup() {
    setBusy(true); setError(""); setNotice(""); setRecoveryCodes([]);
    try {
      const response = await apiFetch("/auth/mfa/setup/", { method: "POST", body: JSON.stringify({}) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to start authenticator setup."));
      const data = await response.json();
      setSecret(data.secret);
      setSetupMessage(data.detail || "Add the secret to your authenticator app.");
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to start authenticator setup."); }
    finally { setBusy(false); }
  }

  async function enable(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const response = await apiFetch("/auth/mfa/enable/", { method: "POST", body: JSON.stringify({ code }) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to enable MFA."));
      const data = await response.json();
      setRecoveryCodes(data.recovery_codes || []);
      setEnabled(true); setSecret(""); setCode("");
      setNotice(data.detail || "MFA enabled.");
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to enable MFA."); }
    finally { setBusy(false); }
  }

  async function disable(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    try {
      const response = await apiFetch("/auth/mfa/disable/", { method: "POST", body: JSON.stringify({ password, code }) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to disable MFA."));
      const data = await response.json();
      setEnabled(false); setPassword(""); setCode(""); setRecoveryCodes([]);
      setNotice(data.detail || "MFA disabled.");
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to disable MFA."); }
    finally { setBusy(false); }
  }

  async function copyRecoveryCodes() {
    try { await navigator.clipboard.writeText(recoveryCodes.join("\n")); setNotice("Recovery codes copied. Store them in a secure place."); }
    catch { setError("Copy was unavailable. Select and copy the recovery codes manually."); }
  }

  return <section className="admin-panel mfa-settings-panel" aria-labelledby="mfa-settings-title">
    <div className="panel-heading"><div><span className="eyebrow">ACCOUNT PROTECTION</span><h2 id="mfa-settings-title">Multi-factor authentication</h2><p>Use an authenticator app for an extra sign-in check.</p></div><span className="result-count">{loading ? "Checking…" : enabled ? "Enabled" : "Not enabled"}</span></div>
    {error && <p className="admin-error" role="alert">{error}</p>}
    {notice && <p className="admin-notice" role="status">{notice}</p>}
    {required && !enabled && <p className="admin-error" role="alert">Platform policy requires authenticator MFA. Complete setup below before using protected platform functions.</p>}
    {loading ? <p>Checking your security settings…</p> : enabled ? <>
      <p><ShieldCheck size={16}/> Authenticator verification is required when you sign in.</p>
      <form className="auth-form" onSubmit={disable}>
        <label>Current password<input type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} required/></label>
        <label>Authenticator code or unused recovery code<input inputMode="text" autoComplete="one-time-code" value={code} onChange={e => setCode(e.target.value)} required/></label>
        <button className="button button-outline" type="submit" disabled={busy}>{busy ? "Please wait…" : "Disable MFA"}</button>
      </form>
    </> : secret ? <>
      <p>{setupMessage}</p>
      <p><b>Manual setup key</b></p>
      <code className="mfa-secret">{secret}</code>
      <form className="auth-form" onSubmit={enable}>
        <label>Six-digit authenticator code<input inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={code} onChange={e => setCode(e.target.value.replace(/\D/g, "").slice(0,6))} required/></label>
        <button className="button" type="submit" disabled={busy || code.length !== 6}>{busy ? "Verifying…" : "Confirm and enable MFA"}</button>
      </form>
    </> : <button className="button" type="button" onClick={startSetup} disabled={busy}><KeyRound size={16}/>{busy ? "Preparing…" : "Set up authenticator app"}</button>}
    {recoveryCodes.length > 0 && <div className="mfa-recovery-codes"><h3><CheckCircle2 size={17}/> Save your recovery codes</h3><p>Each code works once. They are displayed only now. Store them somewhere private and secure.</p><div className="mfa-code-grid">{recoveryCodes.map(value => <code key={value}>{value}</code>)}</div><button className="button button-outline" type="button" onClick={copyRecoveryCodes}><Copy size={15}/> Copy recovery codes</button></div>}
  </section>;
}

import { FormEvent, useState } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, LockKeyhole, School, X } from "lucide-react";
import { apiFetch, readApiError } from "./api";

type Props = { mode: "request" | "reset"; uid?: string; token?: string; onClose: () => void; onBackToLogin: () => void };
export default function PasswordRecoveryDialog({ mode, uid = "", token = "", onClose, onBackToLogin }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setMessage("");
    const values = Object.fromEntries(new FormData(event.currentTarget).entries());
    try {
      const response = mode === "request"
        ? await apiFetch("/auth/password-reset/request/", { method: "POST", body: JSON.stringify(values) })
        : await apiFetch("/auth/password-reset/confirm/", { method: "POST", body: JSON.stringify({ uid, token, new_password: values.new_password }) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to complete password recovery."));
      const data = await response.json();
      setMessage(data.detail || (mode === "request" ? "If an active account matches that email, instructions will be sent." : "Your password has been reset."));
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to complete password recovery."); }
    finally { setBusy(false); }
  }

  return <div className="auth-backdrop" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <section className="auth-dialog" role="dialog" aria-modal="true" aria-labelledby="recovery-title">
      <button className="auth-close" onClick={onClose} aria-label="Close"><X size={20}/></button>
      <span className="auth-mark"><School size={23}/></span>
      {message ? <div className="auth-result"><CheckCircle2 size={38}/><h2 id="recovery-title">{mode === "request" ? "Check your inbox" : "Password reset complete"}</h2><p>{message}</p><button className="button auth-submit" onClick={onBackToLogin}>{mode === "request" ? "Back to sign in" : "Sign in with new password"} <ArrowRight size={16}/></button></div> :
        <>
          <span className="eyebrow">ACCOUNT RECOVERY</span>
          <h2 id="recovery-title">{mode === "request" ? "Forgot your password?" : "Choose a new password."}</h2>
          <p className="auth-intro">{mode === "request" ? "Enter the email address linked to your account. If it matches an active account, we will send a secure reset link." : "Create a new password to secure your ZIM EDU account."}</p>
          <form className="auth-form" onSubmit={submit}>
            {mode === "request" ? <label>Email address<input name="email" type="email" required autoComplete="email" placeholder="you@example.com"/></label> :
              <label>New password<div className="password-field"><input name="new_password" type="password" required minLength={10} autoComplete="new-password" placeholder="At least 10 characters"/><LockKeyhole size={16}/></div></label>}
            {error && <p className="auth-error" role="alert">{error}</p>}
            <button className="button auth-submit" type="submit" disabled={busy}>{busy ? "Please wait..." : mode === "request" ? "Send reset link" : "Reset password"} <ArrowRight size={16}/></button>
          </form>
          <p className="auth-switch"><button onClick={onBackToLogin}><ArrowLeft size={14}/> Back to sign in</button></p>
        </>
      }
    </section>
  </div>;
}

import { FormEvent, useState } from "react";
import { ArrowRight, CheckCircle2, Eye, EyeOff, LockKeyhole, School, X } from "lucide-react";
import { apiFetch, readApiError } from "./api";

type Mode = "login" | "register";
type AuthUser = { username: string; first_name?: string; role_label?: string; must_change_password?: boolean };
type Props = {
  mode: Mode;
  onClose: () => void;
  onModeChange: (mode: Mode) => void;
  onAuthenticated: (user: AuthUser) => void;
  onForgotPassword: () => void;
};

export default function AuthDialog({ mode, onClose, onModeChange, onAuthenticated, onForgotPassword }: Props) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [forcePasswordChange, setForcePasswordChange] = useState(false);
  const [pendingUser, setPendingUser] = useState<AuthUser | null>(null);
  const [showVerificationResend, setShowVerificationResend] = useState(false);
  const [verificationEmail, setVerificationEmail] = useState("");
  const [verificationNotice, setVerificationNotice] = useState("");
  const [mfaChallengeToken, setMfaChallengeToken] = useState("");
  const [mfaCode, setMfaCode] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError(""); setMessage("");
    const values = Object.fromEntries(new FormData(event.currentTarget).entries());
    const endpoint = mode === "login" ? "/auth/login/" : "/schools/register/";
    try {
      const response = await apiFetch(endpoint, { method: "POST", body: JSON.stringify(values) });
      if (!response.ok) throw new Error(await readApiError(response, "Please check the information and try again."));
      const data = await response.json();
      if (mode === "login" && data.mfa_required) {
        setMfaChallengeToken(data.challenge_token);
        setMfaCode("");
      } else if (mode === "login") {
        setPendingUser(data.user);
        if (data.user.must_change_password) setForcePasswordChange(true);
        else setMessage(`Welcome back, ${data.user.first_name || data.user.username}. You are signed in as ${data.user.role_label}.`);
      } else {
        setMessage("Your school registration has been submitted. A ZIM EDU platform administrator must approve it before the school administrator can sign in.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to connect. Please try again.");
    } finally { setBusy(false); }
  }

  async function verifyMfa(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const response = await apiFetch("/auth/mfa/challenge/", {
        method: "POST",
        body: JSON.stringify({ challenge_token: mfaChallengeToken, code: mfaCode.trim() }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "The authenticator code is incorrect or the challenge expired."));
      const data = await response.json();
      onAuthenticated(data.user);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to verify your sign-in code.");
    } finally { setBusy(false); }
  }

  async function resendVerification() {
    setBusy(true); setError(""); setVerificationNotice("");
    try {
      const response = await apiFetch("/auth/email-verification/resend/", {
        method: "POST", body: JSON.stringify({ email: verificationEmail }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to request a verification email."));
      const data = await response.json();
      setVerificationNotice(data.detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to request a verification email.");
    } finally { setBusy(false); }
  }

  async function changePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    const values = Object.fromEntries(new FormData(event.currentTarget).entries());
    try {
      const response = await apiFetch("/auth/change-password/", { method: "POST", body: JSON.stringify(values) });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to update your password."));
      const data = await response.json();
      onAuthenticated(data.user);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update your password.");
    } finally { setBusy(false); }
  }

  return (
    <div className="auth-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="auth-dialog" role="dialog" aria-modal="true" aria-labelledby="auth-title">
        <button className="auth-close" onClick={onClose} aria-label="Close"><X size={20}/></button>
        <span className="auth-mark"><School size={23}/></span>
        {mfaChallengeToken ? (
          <>
            <span className="eyebrow">SECOND-STEP SIGN-IN</span>
            <h2 id="auth-title">Verify it's you.</h2>
            <p className="auth-intro">Enter the six-digit code from your authenticator app, or use one of your unused recovery codes.</p>
            <form className="auth-form" onSubmit={verifyMfa}>
              <label>Authenticator or recovery code<input value={mfaCode} onChange={event => setMfaCode(event.target.value.replaceAll(" ", "").slice(0, 16))} autoComplete="one-time-code" autoFocus required placeholder="Enter your code"/></label>
              {error && <p className="auth-error" role="alert">{error}</p>}
              <button className="button auth-submit" type="submit" disabled={busy || !mfaCode.trim()}>{busy ? "Verifying…" : "Verify and sign in"} <ArrowRight size={16}/></button>
              <button className="auth-forgot-link" type="button" onClick={() => { setMfaChallengeToken(""); setMfaCode(""); setError(""); }}>Return to sign in</button>
            </form>
            <p className="auth-security"><LockKeyhole size={13}/> This sign-in challenge expires after five minutes.</p>
          </>
        ) : forcePasswordChange ? (
          <>
            <span className="eyebrow">FIRST-SIGN-IN SECURITY</span>
            <h2 id="auth-title">Create your own password.</h2>
            <p className="auth-intro">Your school administrator created a temporary password. Change it before continuing.</p>
            <form className="auth-form" onSubmit={changePassword}>
              <label>Current temporary password<input name="current_password" type="password" required autoComplete="current-password"/></label>
              <label>New password<input name="new_password" type="password" required minLength={10} autoComplete="new-password" placeholder="At least 10 characters"/></label>
              {error && <p className="auth-error" role="alert">{error}</p>}
              <button className="button auth-submit" type="submit" disabled={busy}>{busy ? "Updating..." : "Change password"} <ArrowRight size={16}/></button>
            </form>
          </>
        ) : message ? (
          <div className="auth-result">
            <CheckCircle2 size={38}/>
            <h2 id="auth-title">{mode === "login" ? "You're signed in" : "Registration received"}</h2>
            <p>{message}</p>
            <button className="button auth-submit" onClick={() => { if (pendingUser) onAuthenticated(pendingUser); onClose(); }}>Continue <ArrowRight size={16}/></button>
          </div>
        ) : (
          <>
            <span className="eyebrow">{mode === "login" ? "WELCOME BACK" : "JOIN THE ZIM EDU NETWORK"}</span>
            <h2 id="auth-title">{mode === "login" ? "Sign in to learn." : "Register your school."}</h2>
            <p className="auth-intro">{mode === "login" ? "Access your learning space, school tools and resources." : "Create your school's profile. Our platform team will review it before access is activated."}</p>
            <form onSubmit={submit} className="auth-form">
              {mode === "login" ? (
                <label>Email or username<input name="identifier" autoComplete="username" required placeholder="Enter email or username"/></label>
              ) : (
                <>
                  <div className="auth-form-grid">
                    <label>School name<input name="school_name" required maxLength={180} placeholder="School name"/></label>
                    <label>Registration number<input name="registration_number" placeholder="Optional"/></label>
                    <label>School email<input name="contact_email" type="email" required placeholder="office@school.co.zw"/></label>
                    <label>Phone number<input name="contact_phone" placeholder="+263..."/></label>
                  </div>
                  <label>School address<input name="address" placeholder="Town, district, province"/></label>
                  <div className="auth-form-grid">
                    <label>Administrator first name<input name="admin_first_name" required/></label>
                    <label>Administrator surname<input name="admin_last_name" required/></label>
                    <label>Administrator email<input name="admin_email" type="email" required/></label>
                    <label>Administrator username<input name="admin_username" required autoComplete="username"/></label>
                  </div>
                </>
              )}
              <label>Password<div className="password-field"><input name={mode === "login" ? "password" : "admin_password"} type={showPassword ? "text" : "password"} required minLength={mode === "login" ? 1 : 10} autoComplete={mode === "login" ? "current-password" : "new-password"} placeholder={mode === "login" ? "Your password" : "At least 10 characters"}/><button type="button" onClick={() => setShowPassword(!showPassword)} aria-label={showPassword ? "Hide password" : "Show password"}>{showPassword ? <EyeOff size={17}/> : <Eye size={17}/>}</button></div></label>
              {mode === "login" && <button className="auth-forgot-link" type="button" onClick={onForgotPassword}>Forgot password?</button>}
              {error && <p className="auth-error" role="alert">{error}</p>}
              {mode === "login" && (error.toLowerCase().includes("verify your email") || showVerificationResend || Boolean(verificationNotice)) && (
                <div className="auth-verification-resend">
                  {!showVerificationResend ? <button className="auth-forgot-link" type="button" onClick={() => setShowVerificationResend(true)}>Resend verification email</button> : <>
                    <label>Email address<input type="email" value={verificationEmail} onChange={event => setVerificationEmail(event.target.value)} required placeholder="you@example.com"/></label>
                    <button className="button auth-submit" type="button" onClick={resendVerification} disabled={busy || !verificationEmail.includes("@")}>{busy ? "Sending…" : "Send verification link"}</button>
                  </>}
                  {verificationNotice && <p className="auth-security" role="status">{verificationNotice}</p>}
                </div>
              )}
              <button className="button auth-submit" type="submit" disabled={busy}>{busy ? "Please wait..." : mode === "login" ? "Sign in" : "Submit school registration"} {!busy && <ArrowRight size={16}/>}</button>
            </form>
            <p className="auth-switch">{mode === "login" ? "Represent a school?" : "Already have an account?"} <button onClick={() => { setError(""); setMessage(""); onModeChange(mode === "login" ? "register" : "login"); }}>{mode === "login" ? "Register your school" : "Sign in"}</button></p>
            <p className="auth-security"><LockKeyhole size={13}/> Your account is protected by secure authentication.</p>
          </>
        )}
      </section>
    </div>
  );
}

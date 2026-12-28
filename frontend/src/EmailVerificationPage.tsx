import { useState } from "react";
import { ArrowRight, CheckCircle2, LoaderCircle, LockKeyhole, School, XCircle } from "lucide-react";
import { apiFetch, readApiError } from "./api";

type Props = { token: string; onBackToLogin: () => void };

export default function EmailVerificationPage({ token, onBackToLogin }: Props) {
  const [status, setStatus] = useState<"ready" | "loading" | "success" | "error">("ready");
  const [message, setMessage] = useState("Confirm that you own this email address to activate email verification for your ZIM EDU account.");

  async function verifyEmail() {
    setStatus("loading");
    try {
      const response = await apiFetch("/auth/email-verification/confirm/", {
        method: "POST",
        body: JSON.stringify({ token }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "This verification link is invalid or has expired."));
      const data = await response.json();
      setMessage(data.detail || "Your email address has been verified.");
      setStatus("success");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Unable to verify this email address.");
      setStatus("error");
    }
  }

  return <div className="auth-backdrop">
    <section className="auth-dialog" role="status" aria-live="polite" aria-labelledby="verification-title">
      <span className="auth-mark"><School size={23}/></span>
      {status === "loading" ? <LoaderCircle size={38} className="auth-verification-loader"/> :
        status === "success" ? <CheckCircle2 size={38}/> :
        status === "error" ? <XCircle size={38}/> : <LockKeyhole size={38}/>}
      <span className="eyebrow">ZIM EDU ACCOUNT SECURITY</span>
      <h2 id="verification-title">{status === "loading" ? "Verifying your email…" : status === "success" ? "Email verified" : status === "error" ? "Verification unsuccessful" : "Verify your email address"}</h2>
      <p className="auth-intro">{message}</p>
      {status === "ready" && <button className="button auth-submit" onClick={verifyEmail}>Verify email address <ArrowRight size={16}/></button>}
      {status === "error" && <button className="button auth-submit" onClick={verifyEmail}>Try verification again <ArrowRight size={16}/></button>}
      {status === "success" && <button className="button auth-submit" onClick={onBackToLogin}>Continue to sign in <ArrowRight size={16}/></button>}
      <p className="auth-security"><LockKeyhole size={13}/> Verification links expire after 24 hours.</p>
    </section>
  </div>;
}

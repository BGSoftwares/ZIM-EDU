import { useEffect, useState } from "react";
import { ArrowRight, CheckCircle2, LoaderCircle, LockKeyhole, School, XCircle } from "lucide-react";
import { apiFetch, readApiError } from "./api";

type Props = { token: string; onBackToLogin: () => void };

export default function EmailVerificationPage({ token, onBackToLogin }: Props) {
  const [status, setStatus] = useState<"loading" | "success" | "error">("loading");
  const [message, setMessage] = useState("Checking your secure verification link…");

  useEffect(() => {
    let active = true;
    apiFetch("/auth/email-verification/confirm/", {
      method: "POST",
      body: JSON.stringify({ token }),
    }).then(async response => {
      if (!response.ok) throw new Error(await readApiError(response, "This verification link is invalid or has expired."));
      const data = await response.json();
      if (active) {
        setMessage(data.detail || "Your email address has been verified.");
        setStatus("success");
      }
    }).catch(err => {
      if (active) {
        setMessage(err instanceof Error ? err.message : "Unable to verify this email address.");
        setStatus("error");
      }
    });
    return () => { active = false; };
  }, [token]);

  return <div className="auth-backdrop">
    <section className="auth-dialog" role="status" aria-live="polite" aria-labelledby="verification-title">
      <span className="auth-mark"><School size={23}/></span>
      {status === "loading" ? <LoaderCircle size={38} className="auth-verification-loader"/> :
        status === "success" ? <CheckCircle2 size={38}/> : <XCircle size={38}/>}
      <span className="eyebrow">ZIM EDU ACCOUNT SECURITY</span>
      <h2 id="verification-title">{status === "loading" ? "Verifying your email…" : status === "success" ? "Email verified" : "Verification unsuccessful"}</h2>
      <p className="auth-intro">{message}</p>
      {status !== "loading" && <button className="button auth-submit" onClick={onBackToLogin}>{status === "success" ? "Continue to sign in" : "Back to sign in"} <ArrowRight size={16}/></button>}
      <p className="auth-security"><LockKeyhole size={13}/> Verification links expire after 24 hours.</p>
    </section>
  </div>;
}

import { useEffect, useState } from "react";
import { Alert } from "./ui.jsx";

/**
 * One OTP widget for every flow (lost report, claim, collection request).
 * onVerify(code) / onResend() are async and throw ApiError on failure.
 */
export default function OtpBox({ sentTo, onVerify, onResend, cooldown = 60 }) {
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [wait, setWait] = useState(cooldown);

  useEffect(() => {
    if (wait <= 0) return undefined;
    const t = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(t);
  }, [wait]);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setInfo("");
    try {
      await onVerify(code);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function resend() {
    setError("");
    setInfo("");
    try {
      await onResend();
      setInfo("A new code was sent. Older codes no longer work.");
      setWait(cooldown);
      setCode("");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form onSubmit={submit} className="card max-w-md space-y-4">
      <div>
        <h3 className="text-lg font-semibold">Enter the 6-digit code</h3>
        <p className="text-sm text-slate-500">
          We emailed a verification code{sentTo ? <> to <b>{sentTo}</b></> : ""}. It expires in 10 minutes.
        </p>
      </div>
      <input
        className="input text-center text-2xl tracking-[0.5em]"
        inputMode="numeric"
        autoComplete="one-time-code"
        maxLength={6}
        placeholder="••••••"
        value={code}
        onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
        autoFocus
      />
      <Alert>{error}</Alert>
      <Alert kind="info">{info}</Alert>
      <div className="flex items-center justify-between">
        <button type="button" className="text-sm text-indigo-600 hover:underline disabled:text-slate-400 disabled:no-underline" disabled={wait > 0} onClick={resend}>
          {wait > 0 ? `Resend code in ${wait}s` : "Resend code"}
        </button>
        <button className="btn btn-primary" disabled={busy || code.length !== 6}>{busy ? "Verifying…" : "Verify"}</button>
      </div>
    </form>
  );
}

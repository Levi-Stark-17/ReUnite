import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { useFetch } from "../hooks";
import { Alert, Field, PageHeader, Spinner, StatusBadge, fmt } from "../components/ui.jsx";
import OtpBox from "../components/OtpBox.jsx";

export default function Claim() {
  const { code } = useParams();
  const nav = useNavigate();
  const [input, setInput] = useState(code || "");
  const rep = useFetch(code ? `/api/reports/track/${encodeURIComponent(code)}` : null);
  const claim = useFetch(code ? `/api/claims/${encodeURIComponent(code)}` : null); // 404 = no claim yet
  const [form, setForm] = useState({ claimant_name: "", claimant_phone: "", proof_description: "" });
  const [otpTo, setOtpTo] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  function search(e) {
    e.preventDefault();
    if (input.trim()) nav(`/claim/${input.trim().toUpperCase()}`);
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res = await api.post("/api/claims", {
        tracking_code: code,
        claimant_name: form.claimant_name,
        claimant_phone: form.claimant_phone || null,
        proof_description: form.proof_description,
      });
      setOtpTo(res.otp_sent_to);
      claim.reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const r = rep.data;
  const c = claim.data;
  let body = null;

  if (code && (rep.loading || claim.loading)) {
    body = <Spinner />;
  } else if (code && rep.error) {
    body = <Alert>{rep.error}</Alert>;
  } else if (r && r.type !== "LOST") {
    body = <Alert kind="info">Claims are made with the tracking code of a LOST report.</Alert>;
  } else if (c && c.status === "PENDING_OTP") {
    body = (
      <OtpBox
        sentTo={otpTo || r?.reporter_email_masked}
        onVerify={async (otp) => {
          await api.post(`/api/claims/${code}/otp/verify`, { code: otp });
          claim.reload();
        }}
        onResend={() => api.post(`/api/claims/${code}/otp/resend`)}
      />
    );
  } else if (c && ["PENDING", "APPROVED"].includes(c.status)) {
    body = (
      <div className="card space-y-3">
        <p className="font-semibold">Your claim is {c.status === "PENDING" ? "under review" : "approved"} <StatusBadge value={c.status} /></p>
        <p className="text-sm text-slate-600">
          {c.status === "PENDING"
            ? "Staff are comparing your proof with the found item. You will get an email."
            : "Visit the Lost & Found office with a valid photo ID to collect your item."}
        </p>
        <p className="text-xs text-slate-500">Submitted {fmt(c.created_at)}</p>
      </div>
    );
  } else if (c && c.handed_over_at) {
    body = <Alert kind="success">Your item was handed over on {fmt(c.handed_over_at)}. Case closed.</Alert>;
  } else if (r && r.status === "MATCHED") {
    body = (
      <form onSubmit={submit} className="card space-y-4">
        {c?.status === "REJECTED" && <Alert>Your previous claim was not approved: {c.rejection_reason}. You may try again with more detail.</Alert>}
        <Alert kind="info">Good news: staff confirmed a possible match for “{r.item_name}”. Prove it is yours. An OTP goes to {r.reporter_email_masked}.</Alert>
        <Field label="Your full name *">
          <input className="input" required minLength={2} value={form.claimant_name} onChange={set("claimant_name")} />
        </Field>
        <Field label="Phone"><input className="input" pattern="[0-9+\-\s]{7,20}" value={form.claimant_phone} onChange={set("claimant_phone")} /></Field>
        <Field label="Proof of ownership *" hint="At least 20 characters. Describe things only the owner knows: contents, marks, serial number, lock-screen…">
          <textarea className="input" rows={5} required minLength={20} maxLength={2000} value={form.proof_description} onChange={set("proof_description")} />
        </Field>
        <Alert>{error}</Alert>
        <button className="btn btn-primary w-full" disabled={busy}>{busy ? "Submitting…" : "Submit claim & send OTP"}</button>
      </form>
    );
  } else if (r) {
    body = (
      <Alert kind="info">
        This report is <b>{r.status.replaceAll("_", " ")}</b>. You can claim once staff confirm a match. <Link className="underline" to={`/track/${r.tracking_code}`}>Track it</Link>.
      </Alert>
    );
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <PageHeader title="Claim your item" subtitle="Use the tracking code of your LOST report." />
      <form onSubmit={search} className="flex gap-2">
        <input className="input font-mono uppercase" placeholder="LF-XXXXXXXX" value={input} onChange={(e) => setInput(e.target.value)} />
        <button className="btn btn-primary">Continue</button>
      </form>
      {body}
    </div>
  );
}

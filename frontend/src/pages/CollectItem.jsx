import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { useFetch } from "../hooks";
import { Alert, Field, Info, PageHeader, Spinner, fmtDate } from "../components/ui.jsx";
import OtpBox from "../components/OtpBox.jsx";
import TrackingCode from "../components/TrackingCode.jsx";

export default function CollectItem() {
  const { code } = useParams();
  const item = useFetch(`/api/collection/items/${encodeURIComponent(code)}`);
  const [f, setF] = useState({ requester_name: "", requester_email: "", requester_phone: "", reason: "" });
  const [step, setStep] = useState("form"); // form -> otp -> done
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res = await api.post("/api/collection/requests", {
        tracking_code: code,
        requester_name: f.requester_name,
        requester_email: f.requester_email,
        requester_phone: f.requester_phone || null,
        reason: f.reason,
      });
      setResult(res);
      setStep("otp");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (item.loading) return <Spinner />;
  if (item.error) {
    return (
      <div className="mx-auto max-w-lg space-y-4">
        <Alert>{item.error}</Alert>
        <Link to="/collect" className="text-indigo-600 hover:underline">← Back to unclaimed items</Link>
      </div>
    );
  }
  const i = item.data;

  if (step === "otp") {
    const ref = result.reference;
    return (
      <div className="space-y-6">
        <PageHeader title="Verify your email" subtitle="Your request is saved but not submitted until you verify." />
        <TrackingCode label="Your request reference" code={ref} />
        <OtpBox
          sentTo={result.otp_sent_to}
          onVerify={async (otp) => {
            await api.post(`/api/collection/requests/${ref}/otp/verify`, { code: otp });
            setStep("done");
          }}
          onResend={() => api.post(`/api/collection/requests/${ref}/otp/resend`)}
        />
      </div>
    );
  }

  if (step === "done") {
    return (
      <div className="mx-auto max-w-md space-y-6">
        <PageHeader title="Request submitted ✅" subtitle="Staff will review it and email you." />
        <TrackingCode label="Keep this reference" code={result.reference} />
        <Link to={`/collect/requests/${result.reference}`} className="btn btn-primary w-full">Track this request</Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <PageHeader title={i.item_name} subtitle="Open for collection" />
      <div className="card">
        <dl className="grid grid-cols-2 gap-4">
          <Info label="Category">{i.category}</Info>
          <Info label="Colour">{i.color}</Info>
          <Info label="Found at">{i.location}</Info>
          <Info label="Found on">{fmtDate(i.found_date)}</Info>
        </dl>
        <p className="mt-3 text-xs text-slate-500">Other details are hidden on purpose. Only the real owner can describe them.</p>
      </div>

      <form onSubmit={submit} className="card space-y-4">
        <h2 className="text-lg font-semibold">This is mine. Request it.</h2>
        <Field label="Your full name *"><input className="input" required minLength={2} value={f.requester_name} onChange={set("requester_name")} /></Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Email *" hint="We send an OTP here."><input type="email" className="input" required value={f.requester_email} onChange={set("requester_email")} /></Field>
          <Field label="Phone"><input className="input" pattern="[0-9+\-\s]{7,20}" value={f.requester_phone} onChange={set("requester_phone")} /></Field>
        </div>
        <Field label="Why is it yours? *" hint="At least 20 characters. Describe brand, contents, marks, anything only the owner knows.">
          <textarea className="input" rows={5} required minLength={20} maxLength={2000} value={f.reason} onChange={set("reason")} />
        </Field>
        <Alert>{error}</Alert>
        <button className="btn btn-primary w-full" disabled={busy}>{busy ? "Submitting…" : "Submit request & send OTP"}</button>
      </form>
    </div>
  );
}

import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useFetch } from "../hooks";
import { Alert, Field, PageHeader, Spinner } from "../components/ui.jsx";
import OtpBox from "../components/OtpBox.jsx";
import TrackingCode from "../components/TrackingCode.jsx";

const MAX_IMAGE_MB = 5;

export default function ReportPage({ type }) {
  const isLost = type === "LOST";
  const cats = useFetch("/api/categories");
  const today = new Date().toISOString().slice(0, 10);
  const [f, setF] = useState({
    item_name: "", description: "", category_id: "", color: "", brand: "", location: "",
    event_date: today, reporter_name: "", reporter_email: "", reporter_phone: "",
  });
  const [image, setImage] = useState(null);
  const [step, setStep] = useState("form"); // form -> otp (lost only) -> done
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  function pickImage(e) {
    const file = e.target.files?.[0];
    setError("");
    if (file && file.size > MAX_IMAGE_MB * 1024 * 1024) {
      setError(`Image is larger than ${MAX_IMAGE_MB} MB.`);
      e.target.value = "";
      return;
    }
    setImage(file || null);
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const fd = new FormData();
      Object.entries(f).forEach(([k, v]) => v !== "" && fd.append(k, v));
      if (image) fd.append("image", image);
      const res = await api.postForm(isLost ? "/api/reports/lost" : "/api/reports/found", fd);
      setResult(res);
      setStep(isLost ? "otp" : "done");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (step === "otp") {
    const code = result.tracking_code;
    return (
      <div className="space-y-6">
        <PageHeader title="Verify your email" subtitle="Your report is saved but not submitted until you verify." />
        <TrackingCode label="Your tracking code" code={code} />
        <OtpBox
          sentTo={result.otp_sent_to}
          onVerify={async (otp) => {
            await api.post(`/api/reports/lost/${code}/otp/verify`, { code: otp });
            setStep("done");
          }}
          onResend={() => api.post(`/api/reports/lost/${code}/otp/resend`)}
        />
      </div>
    );
  }

  if (step === "done") {
    return (
      <div className="mx-auto max-w-md space-y-6">
        <PageHeader title="Report submitted ✅" subtitle="Staff will review it shortly. We email you when something changes." />
        <TrackingCode label="Keep this tracking code" code={result.tracking_code} />
        <Link to={`/track/${result.tracking_code}`} className="btn btn-primary w-full">Track this report</Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader
        title={isLost ? "Report a lost item" : "Report a found item"}
        subtitle={isLost ? "We will email a code to verify it is you." : "Thank you for handing it in. No OTP needed."}
      />
      {cats.loading ? <Spinner /> : (
        <form onSubmit={submit} className="card space-y-4">
          <Field label="Item name *">
            <input className="input" required minLength={2} maxLength={120} value={f.item_name} onChange={set("item_name")} placeholder="Black leather wallet" />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Category *">
              <select className="input" required value={f.category_id} onChange={set("category_id")}>
                <option value="">Select…</option>
                {(cats.data || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </Field>
            <Field label={isLost ? "Date lost *" : "Date found *"}>
              <input type="date" className="input" required max={today} value={f.event_date} onChange={set("event_date")} />
            </Field>
            <Field label="Colour"><input className="input" maxLength={40} value={f.color} onChange={set("color")} /></Field>
            <Field label="Brand"><input className="input" maxLength={60} value={f.brand} onChange={set("brand")} /></Field>
          </div>
          <Field label={isLost ? "Where did you lose it? *" : "Where did you find it? *"}>
            <input className="input" required minLength={2} maxLength={160} value={f.location} onChange={set("location")} placeholder="Central Library, 2nd floor" />
          </Field>
          <Field
            label="Description"
            hint={isLost ? "Add details only the owner would know (marks, contents). Staff compare them with your proof." : "Mention identifying details. They are shown to staff only, not to the public."}
          >
            <textarea className="input" rows={4} maxLength={2000} value={f.description} onChange={set("description")} />
          </Field>
          <Field label="Photo (optional)" hint={`JPG, PNG or WEBP, up to ${MAX_IMAGE_MB} MB`}>
            <input type="file" accept="image/jpeg,image/png,image/webp" onChange={pickImage} className="block w-full text-sm" />
          </Field>
          <hr />
          <p className="text-sm font-semibold">Your contact details</p>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Full name *"><input className="input" required minLength={2} maxLength={100} value={f.reporter_name} onChange={set("reporter_name")} /></Field>
            <Field label="Email *" hint={isLost ? "The OTP and all updates go here." : undefined}>
              <input type="email" className="input" required value={f.reporter_email} onChange={set("reporter_email")} />
            </Field>
            <Field label="Phone"><input className="input" pattern="[0-9]{10}" value={f.reporter_phone} onChange={set("reporter_phone")} /></Field>
          </div>
          <Alert>{error}</Alert>
          <button className="btn btn-primary w-full" disabled={busy}>{busy ? "Submitting…" : isLost ? "Submit & send OTP" : "Submit report"}</button>
        </form>
      )}
    </div>
  );
}

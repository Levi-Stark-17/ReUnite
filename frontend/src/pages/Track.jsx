import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { useFetch } from "../hooks";
import { Alert, Info, PageHeader, Spinner, StatusBadge, fmt, fmtDate } from "../components/ui.jsx";
import OtpBox from "../components/OtpBox.jsx";

const HELP = {
  PENDING_OTP: "Verify the OTP we emailed to submit this report.",
  PENDING_REVIEW: "Waiting for staff review.",
  APPROVED: "Approved. We are looking for matches.",
  MATCHED: "A match was confirmed by staff. You can now submit a claim.",
  REJECTED: "This report was not approved.",
  CLOSED: "This case is closed.",
};

export default function Track() {
  const { code } = useParams();
  const nav = useNavigate();
  const [input, setInput] = useState(code || "");
  const rep = useFetch(code ? `/api/reports/track/${encodeURIComponent(code)}` : null);
  const r = rep.data;
  const isLost = r?.type === "LOST";
  const claim = useFetch(code ? `/api/claims/${encodeURIComponent(code)}` : null, undefined,
    Boolean(isLost && (r.status === "MATCHED" || r.status === "CLOSED")));

  function search(e) {
    e.preventDefault();
    if (input.trim()) nav(`/track/${input.trim().toUpperCase()}`);
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <PageHeader title="Track a report" subtitle="Enter the tracking code you received (e.g. LF-1A2B3C4D)." />
      <form onSubmit={search} className="flex gap-2">
        <input className="input font-mono uppercase" placeholder="LF-XXXXXXXX" value={input} onChange={(e) => setInput(e.target.value)} />
        <button className="btn btn-primary">Track</button>
      </form>

      {code && rep.loading && <Spinner />}
      {code && <Alert>{rep.error}</Alert>}

      {r && (
        <div className="card space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="font-mono text-sm text-slate-500">{r.tracking_code}</p>
              <h2 className="text-xl font-semibold">{r.item_name}</h2>
            </div>
            <div className="flex gap-2"><StatusBadge value={r.type} /><StatusBadge value={r.status} /></div>
          </div>
          <Alert kind={r.status === "REJECTED" ? "error" : "info"}>{HELP[r.status]}</Alert>
          {r.rejection_reason && <Alert>Reason: {r.rejection_reason}</Alert>}
          <dl className="grid grid-cols-2 gap-4">
            <Info label="Category">{r.category}</Info>
            <Info label={isLost ? "Date lost" : "Date found"}>{fmtDate(r.event_date)}</Info>
            <Info label="Location">{r.location}</Info>
            <Info label="Reporter">{r.reporter_email_masked}</Info>
            <Info label="Submitted">{fmt(r.created_at)}</Info>
            <Info label="Last update">{fmt(r.updated_at)}</Info>
          </dl>
          {r.image_url && <img src={r.image_url} alt="" className="h-40 rounded-lg object-cover" />}

          {isLost && r.status === "MATCHED" && !claim.data && (
            <Link to={`/claim/${r.tracking_code}`} className="btn btn-primary">Claim your item →</Link>
          )}
          {claim.data && (
            <div className="rounded-lg border border-slate-200 p-3 text-sm">
              <p className="mb-1 font-semibold">Claim status: <StatusBadge value={claim.data.status} /></p>
              {claim.data.rejection_reason && <p>Reason: {claim.data.rejection_reason}</p>}
              {claim.data.handed_over_at && <p>Handed over on {fmt(claim.data.handed_over_at)}.</p>}
              {!["PENDING", "APPROVED"].includes(claim.data.status) && r.status === "MATCHED" && (
                <Link to={`/claim/${r.tracking_code}`} className="mt-2 inline-block text-indigo-600 hover:underline">Open claim page →</Link>
              )}
            </div>
          )}
        </div>
      )}

      {isLost && r.status === "PENDING_OTP" && (
        <OtpBox
          sentTo={r.reporter_email_masked}
          onVerify={async (otp) => {
            await api.post(`/api/reports/lost/${r.tracking_code}/otp/verify`, { code: otp });
            rep.reload();
          }}
          onResend={() => api.post(`/api/reports/lost/${r.tracking_code}/otp/resend`)}
        />
      )}
    </div>
  );
}

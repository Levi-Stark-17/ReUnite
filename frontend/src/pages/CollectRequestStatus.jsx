import { useParams, Link } from "react-router-dom";
import { api } from "../api";
import { useFetch } from "../hooks";
import { Alert, Info, PageHeader, Spinner, StatusBadge, fmt } from "../components/ui.jsx";
import OtpBox from "../components/OtpBox.jsx";

const HELP = {
  PENDING_OTP: "Verify the OTP we emailed to submit this request.",
  PENDING: "Staff are reviewing your request.",
  APPROVED: "Approved. Visit the Lost & Found office with a valid photo ID.",
  REJECTED: "Your request was not approved.",
  COLLECTED: "Item collected. Case closed.",
  CANCELLED: "This request was cancelled (replaced by a newer one, or the item is gone).",
};

export default function CollectRequestStatus() {
  const { ref } = useParams();
  const req = useFetch(`/api/collection/requests/${encodeURIComponent(ref)}`);
  const r = req.data;

  return (
    <div className="mx-auto max-w-xl space-y-6">
      <PageHeader title="Collection request" subtitle={ref} />
      {req.loading && <Spinner />}
      <Alert>{req.error}</Alert>
      {r && (
        <div className="card space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold">{r.item_name}</h2>
            <StatusBadge value={r.status} />
          </div>
          <Alert kind={r.status === "REJECTED" ? "error" : "info"}>{HELP[r.status]}</Alert>
          {r.rejection_reason && <Alert>Reason: {r.rejection_reason}</Alert>}
          <dl className="grid grid-cols-2 gap-4">
            <Info label="Submitted">{fmt(r.created_at)}</Info>
            <Info label="Decision">{fmt(r.decided_at)}</Info>
            {r.collected_at && <Info label="Collected">{fmt(r.collected_at)}</Info>}
          </dl>
        </div>
      )}
      {r?.status === "PENDING_OTP" && (
        <OtpBox
          onVerify={async (otp) => {
            await api.post(`/api/collection/requests/${ref}/otp/verify`, { code: otp });
            req.reload();
          }}
          onResend={() => api.post(`/api/collection/requests/${ref}/otp/resend`)}
        />
      )}
      <Link to="/collect" className="text-sm text-indigo-600 hover:underline">← Unclaimed items</Link>
    </div>
  );
}

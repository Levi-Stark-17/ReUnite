import { useState } from "react";
import { api } from "../../api";
import { useFetch } from "../../hooks";
import { Alert, BriefCard, Empty, HandoverModal, Info, PageHeader, Pagination, ReasonModal, Spinner, StatusBadge, fmt } from "../../components/ui.jsx";

const STATUSES = ["PENDING", "APPROVED", "REJECTED", "PENDING_OTP", "CANCELLED"];

export default function Claims() {
  const [status, setStatus] = useState("PENDING");
  const [page, setPage] = useState(1);
  const list = useFetch("/api/admin/claims", { status, page, page_size: 10 });
  const [modal, setModal] = useState(null); // {kind: approve|reject|handover, claim}
  const [error, setError] = useState("");

  const finish = () => { setModal(null); list.reload(); };

  return (
    <div className="space-y-4">
      <PageHeader title="Claims" subtitle="Compare the claimant's proof with the lost report and the found item." />
      <select className="input max-w-[12rem]" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
        {STATUSES.map((s) => <option key={s} value={s}>{s.replaceAll("_", " ")}</option>)}
      </select>
      <Alert>{error || list.error}</Alert>
      {list.loading && <Spinner />}
      {list.data && list.data.items.length === 0 && <Empty>No {status.replaceAll("_", " ").toLowerCase()} claims.</Empty>}

      {(list.data?.items || []).map((c) => (
        <div key={c.id} className="card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold">Claim #{c.id} by {c.claimant_name}</h2>
            <StatusBadge value={c.status} />
          </div>
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Info label="Email (registered owner)">{c.claimant_email}</Info>
            <Info label="Phone">{c.claimant_phone}</Info>
            <Info label="Match score">{c.match_score}%</Info>
            <Info label="Stored at">{c.storage_location}</Info>
          </dl>
          <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-3">
            <p className="text-xs font-semibold uppercase text-indigo-700">Claimant's proof</p>
            <p className="whitespace-pre-wrap text-sm">{c.proof_description}</p>
          </div>
          <div className="grid gap-3 md:grid-cols-2"><BriefCard title="LOST report" b={c.lost} /><BriefCard title="FOUND item" b={c.found} /></div>
          {c.remarks && <p className="text-sm text-slate-600">Remarks: {c.remarks}</p>}
          {c.handover && (
            <Alert kind="success">
              Handed over to {c.handover.received_by_name} ({c.handover.id_proof_type.replaceAll("_", " ")} …{c.handover.id_proof_last4 || "n/a"}) on {fmt(c.handover.handed_over_at)}.
            </Alert>
          )}
          <div className="flex gap-2">
            {c.status === "PENDING" && (<>
              <button className="btn btn-success" onClick={() => setModal({ kind: "approve", claim: c })}>Approve</button>
              <button className="btn btn-danger" onClick={() => setModal({ kind: "reject", claim: c })}>Reject</button>
            </>)}
            {c.status === "APPROVED" && !c.handover && (
              <button className="btn btn-primary" onClick={() => setModal({ kind: "handover", claim: c })}>Record handover</button>
            )}
          </div>
        </div>
      ))}
      {list.data && <Pagination page={page} pageSize={10} total={list.data.total} onChange={setPage} />}

      {modal?.kind === "approve" && (
        <ReasonModal title="Approve claim" label="Remarks (optional)" minLength={0} confirmText="Approve" onClose={() => setModal(null)}
          onConfirm={async (remarks) => { await api.post(`/api/admin/claims/${modal.claim.id}/approve`, { remarks: remarks || null }); finish(); }} />
      )}
      {modal?.kind === "reject" && (
        <ReasonModal title="Reject claim" label="Reason (sent to the claimant)" confirmText="Reject" danger onClose={() => setModal(null)}
          onConfirm={async (reason) => { await api.post(`/api/admin/claims/${modal.claim.id}/reject`, { reason }); finish(); }} />
      )}
      {modal?.kind === "handover" && (
        <HandoverModal onClose={() => setModal(null)}
          onSubmit={async (data) => { setError(""); await api.post(`/api/admin/claims/${modal.claim.id}/handover`, data); finish(); }} />
      )}
    </div>
  );
}

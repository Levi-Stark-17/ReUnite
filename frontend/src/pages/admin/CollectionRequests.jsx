import { useState } from "react";
import { api } from "../../api";
import { useFetch } from "../../hooks";
import { Alert, BriefCard, Empty, HandoverModal, Info, PageHeader, Pagination, ReasonModal, Spinner, StatusBadge, fmt } from "../../components/ui.jsx";

const STATUSES = ["PENDING", "APPROVED", "REJECTED", "COLLECTED", "PENDING_OTP", "CANCELLED"];

export default function CollectionRequests() {
  const [status, setStatus] = useState("PENDING");
  const [page, setPage] = useState(1);
  const list = useFetch("/api/admin/collection-requests", { status, page, page_size: 10 });
  const [modal, setModal] = useState(null);
  const finish = () => { setModal(null); list.reload(); };
  const base = (r) => `/api/admin/collection-requests/${r.id}`;

  return (
    <div className="space-y-4">
      <PageHeader title="Collection requests" subtitle="Public requests for items opened for collection. The requester's description is the only proof." />
      <select className="input max-w-[12rem]" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
        {STATUSES.map((s) => <option key={s} value={s}>{s.replaceAll("_", " ")}</option>)}
      </select>
      <Alert>{list.error}</Alert>
      {list.loading && <Spinner />}
      {list.data && list.data.items.length === 0 && <Empty>No {status.replaceAll("_", " ").toLowerCase()} requests.</Empty>}

      {(list.data?.items || []).map((r) => (
        <div key={r.id} className="card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold">{r.reference} · {r.requester_name}</h2>
            <StatusBadge value={r.status} />
          </div>
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Info label="Email (OTP verified)">{r.requester_email}</Info>
            <Info label="Phone">{r.requester_phone}</Info>
            <Info label="Stored at">{r.storage_location}</Info>
            <Info label="Requested">{fmt(r.created_at)}</Info>
          </dl>
          <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-3">
            <p className="text-xs font-semibold uppercase text-indigo-700">Why they say it is theirs</p>
            <p className="whitespace-pre-wrap text-sm">{r.reason}</p>
          </div>
          <BriefCard title="FOUND item (full details, compare with the request)" b={r.found} />
          {r.remarks && <p className="text-sm text-slate-600">Remarks: {r.remarks}</p>}
          {r.handover && (
            <Alert kind="success">
              Handed over to {r.handover.received_by_name} ({r.handover.id_proof_type.replaceAll("_", " ")} …{r.handover.id_proof_last4 || "n/a"}) on {fmt(r.handover.handed_over_at)}.
            </Alert>
          )}
          <div className="flex gap-2">
            {r.status === "PENDING" && (<>
              <button className="btn btn-success" onClick={() => setModal({ kind: "approve", r })}>Approve</button>
              <button className="btn btn-danger" onClick={() => setModal({ kind: "reject", r })}>Reject</button>
            </>)}
            {r.status === "APPROVED" && !r.handover && (
              <button className="btn btn-primary" onClick={() => setModal({ kind: "handover", r })}>Record handover</button>
            )}
          </div>
        </div>
      ))}
      {list.data && <Pagination page={page} pageSize={10} total={list.data.total} onChange={setPage} />}

      {modal?.kind === "approve" && (
        <ReasonModal title="Approve request" label="Remarks (optional)" minLength={0} confirmText="Approve" onClose={() => setModal(null)}
          onConfirm={async (remarks) => { await api.post(`${base(modal.r)}/approve`, { remarks: remarks || null }); finish(); }} />
      )}
      {modal?.kind === "reject" && (
        <ReasonModal title="Reject request" label="Reason (sent to the requester)" confirmText="Reject" danger onClose={() => setModal(null)}
          onConfirm={async (reason) => { await api.post(`${base(modal.r)}/reject`, { reason }); finish(); }} />
      )}
      {modal?.kind === "handover" && (
        <HandoverModal onClose={() => setModal(null)}
          onSubmit={async (data) => { await api.post(`${base(modal.r)}/handover`, data); finish(); }} />
      )}
    </div>
  );
}

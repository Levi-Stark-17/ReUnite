import { useState } from "react";
import { api } from "../../api";
import { useFetch } from "../../hooks";
import { Alert, Empty, Field, Info, Modal, PageHeader, Pagination, ReasonModal, Spinner, StatusBadge, fmt, fmtDate } from "../../components/ui.jsx";

const STATUSES = ["PENDING_OTP", "PENDING_REVIEW", "APPROVED", "REJECTED", "MATCHED", "CLOSED"];

export default function Reports() {
  const [f, setF] = useState({ status: "PENDING_REVIEW", type: "", q: "" });
  const [page, setPage] = useState(1);
  const list = useFetch("/api/admin/reports", { ...f, page, page_size: 15 });
  const [sel, setSel] = useState(null);
  const [modal, setModal] = useState(null); // "reject" | "close"
  const [storage, setStorage] = useState("");
  const [error, setError] = useState("");

  const setFilter = (k) => (e) => { setF({ ...f, [k]: e.target.value }); setPage(1); };

  function done() {
    setSel(null);
    setModal(null);
    setStorage("");
    list.reload();
  }

  async function approve() {
    setError("");
    try {
      await api.post(`/api/admin/reports/${sel.id}/approve`, { storage_location: storage.trim() || null });
      done();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div className="space-y-4">
      <PageHeader title="Reports" subtitle="Review reports. Approving a found report puts the item in custody." />
      <div className="flex flex-wrap gap-2">
        <select className="input max-w-[12rem]" value={f.status} onChange={setFilter("status")}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{s.replaceAll("_", " ")}</option>)}
        </select>
        <select className="input max-w-[10rem]" value={f.type} onChange={setFilter("type")}>
          <option value="">Lost + found</option><option value="LOST">Lost</option><option value="FOUND">Found</option>
        </select>
        <input className="input max-w-xs" placeholder="Search name or code…" value={f.q} onChange={setFilter("q")} />
      </div>

      {list.loading && <Spinner />}
      <Alert>{list.error}</Alert>
      {list.data && list.data.items.length === 0 && <Empty>No reports match these filters.</Empty>}
      {list.data && list.data.items.length > 0 && (
        <div className="card overflow-x-auto p-0">
          <table className="w-full text-left text-sm">
            <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
              <tr><th className="p-3">Code</th><th>Type</th><th>Item</th><th>Location</th><th>Reporter</th><th>Status</th><th>Created</th></tr>
            </thead>
            <tbody>
              {list.data.items.map((r) => (
                <tr key={r.id} className="cursor-pointer border-b last:border-0 hover:bg-slate-50" onClick={() => { setSel(r); setError(""); }}>
                  <td className="p-3 font-mono text-xs">{r.tracking_code}</td>
                  <td><StatusBadge value={r.type} /></td>
                  <td>{r.item_name}</td>
                  <td>{r.location}</td>
                  <td>{r.reporter_name}</td>
                  <td><StatusBadge value={r.status} /></td>
                  <td className="text-xs text-slate-500">{fmt(r.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {list.data && <Pagination page={page} pageSize={15} total={list.data.total} onChange={setPage} />}

      {sel && !modal && (
        <Modal title={`${sel.item_name} (${sel.tracking_code})`} onClose={() => setSel(null)} wide>
          <div className="space-y-4">
            <div className="flex gap-2"><StatusBadge value={sel.type} /><StatusBadge value={sel.status} /></div>
            <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3">
              <Info label="Category">{sel.category}</Info>
              <Info label="Date">{fmtDate(sel.event_date)}</Info>
              <Info label="Location">{sel.location}</Info>
              <Info label="Colour">{sel.color}</Info>
              <Info label="Brand">{sel.brand}</Info>
              <Info label="Item id">{sel.item_id}</Info>
              <Info label="Reporter">{sel.reporter_name}</Info>
              <Info label="Email">{sel.reporter_email}</Info>
              <Info label="Phone">{sel.reporter_phone}</Info>
            </dl>
            <Info label="Description"><span className="whitespace-pre-wrap">{sel.description}</span></Info>
            {sel.rejection_reason && <Alert>Rejected: {sel.rejection_reason}</Alert>}
            {sel.image_url && <img src={sel.image_url} alt="" className="max-h-60 rounded-lg" />}
            <Alert>{error}</Alert>

            {sel.status === "PENDING_REVIEW" && (
              <div className="space-y-3 border-t pt-4">
                {sel.type === "FOUND" && (
                  <Field label="Storage location (optional)" hint="Where the item is kept, e.g. Security office, shelf B2">
                    <input className="input" maxLength={120} value={storage} onChange={(e) => setStorage(e.target.value)} />
                  </Field>
                )}
                <div className="flex gap-2">
                  <button className="btn btn-success" onClick={approve}>Approve</button>
                  <button className="btn btn-danger" onClick={() => setModal("reject")}>Reject</button>
                </div>
              </div>
            )}
            {sel.type === "LOST" && ["APPROVED", "MATCHED"].includes(sel.status) && (
              <div className="border-t pt-4">
                <button className="btn btn-secondary" onClick={() => setModal("close")}>Close report (owner found it)</button>
              </div>
            )}
          </div>
        </Modal>
      )}

      {sel && modal && (
        <ReasonModal
          title={modal === "reject" ? "Reject report" : "Close report"}
          label={modal === "reject" ? "Reason (sent to the reporter)" : "Reason"}
          confirmText={modal === "reject" ? "Reject" : "Close"}
          danger={modal === "reject"}
          onClose={() => setModal(null)}
          onConfirm={async (reason) => {
            await api.post(`/api/admin/reports/${sel.id}/${modal}`, { reason });
            done();
          }}
        />
      )}
    </div>
  );
}

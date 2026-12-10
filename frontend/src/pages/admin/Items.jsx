import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../../api";
import { useFetch } from "../../hooks";
import { Alert, Empty, PageHeader, Pagination, ReasonModal, Spinner, StatusBadge, fmtDate } from "../../components/ui.jsx";

const STATUSES = ["IN_CUSTODY", "UNCLAIMED", "MATCHED", "OPEN_FOR_COLLECTION", "HANDED_OVER"];

export default function Items() {
  const [sp] = useSearchParams();
  const [status, setStatus] = useState(sp.get("status") || "UNCLAIMED");
  const [page, setPage] = useState(1);
  const list = useFetch("/api/admin/items", { status, page, page_size: 15 });
  const [open, setOpen] = useState(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");

  async function sweep() {
    setError("");
    try {
      const r = await api.post("/api/admin/items/sweep-unclaimed");
      setNote(`${r.flagged} item(s) flagged as unclaimed.`);
      list.reload();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div className="space-y-4">
      <PageHeader title="Items in custody" subtitle="Oldest first. Unclaimed items can be opened for collection by anyone.">
        <button className="btn btn-secondary" onClick={sweep}>Flag old items now</button>
      </PageHeader>
      <select className="input max-w-[14rem]" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
        <option value="">All statuses</option>
        {STATUSES.map((s) => <option key={s} value={s}>{s.replaceAll("_", " ")}</option>)}
      </select>
      <Alert kind="success">{note}</Alert>
      <Alert>{error || list.error}</Alert>
      {list.loading && <Spinner />}
      {list.data && list.data.items.length === 0 && <Empty>No items with this status.</Empty>}
      {list.data && list.data.items.length > 0 && (
        <div className="card overflow-x-auto p-0">
          <table className="w-full text-left text-sm">
            <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
              <tr><th className="p-3">Code</th><th>Item</th><th>Category</th><th>Stored at</th><th>Found</th><th>Age</th><th>Status</th><th /></tr>
            </thead>
            <tbody>
              {list.data.items.map((i) => (
                <tr key={i.id} className="border-b last:border-0">
                  <td className="p-3 font-mono text-xs">{i.found.tracking_code}</td>
                  <td>{i.found.item_name}</td>
                  <td>{i.found.category}</td>
                  <td>{i.storage_location || "—"}</td>
                  <td>{fmtDate(i.found.event_date)}</td>
                  <td>{i.age_days} d</td>
                  <td><StatusBadge value={i.status} /></td>
                  <td className="pr-3 text-right">
                    {i.status === "UNCLAIMED" && <button className="btn btn-primary !py-1" onClick={() => setOpen(i)}>Open for collection</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {list.data && <Pagination page={page} pageSize={15} total={list.data.total} onChange={setPage} />}

      {open && (
        <ReasonModal
          title={`Open “${open.found.item_name}” for collection`}
          label="Reason (kept in the audit log)"
          confirmText="Open for collection"
          onClose={() => setOpen(null)}
          onConfirm={async (reason) => {
            await api.post(`/api/admin/items/${open.id}/open-for-collection`, { reason });
            setOpen(null);
            list.reload();
          }}
        />
      )}
    </div>
  );
}

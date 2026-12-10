import { useState } from "react";
import { useFetch } from "../../hooks";
import { Alert, Empty, PageHeader, Pagination, Spinner, StatusBadge, fmt } from "../../components/ui.jsx";

export default function Handovers() {
  const [page, setPage] = useState(1);
  const list = useFetch("/api/admin/handovers", { page, page_size: 20 });
  return (
    <div className="space-y-4">
      <PageHeader title="Handovers" subtitle="Every item that left the office. Only the last 4 characters of the ID are stored." />
      {list.loading && <Spinner />}
      <Alert>{list.error}</Alert>
      {list.data && list.data.items.length === 0 && <Empty>No handovers yet.</Empty>}
      {list.data && list.data.items.length > 0 && (
        <div className="card overflow-x-auto p-0">
          <table className="w-full text-left text-sm">
            <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
              <tr><th className="p-3">When</th><th>Via</th><th>Received by</th><th>ID shown</th><th>Lost report</th><th>Found report</th><th>Notes</th></tr>
            </thead>
            <tbody>
              {list.data.items.map((h) => (
                <tr key={h.id} className="border-b last:border-0">
                  <td className="p-3 text-xs">{fmt(h.handed_over_at)}</td>
                  <td><StatusBadge value={h.kind} /></td>
                  <td>{h.received_by_name}</td>
                  <td>{h.id_proof_type.replaceAll("_", " ")} …{h.id_proof_last4 || "n/a"}</td>
                  <td className="font-mono text-xs">{h.lost_tracking_code || "—"}</td>
                  <td className="font-mono text-xs">{h.found_tracking_code}</td>
                  <td>{h.notes || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {list.data && <Pagination page={page} pageSize={20} total={list.data.total} onChange={setPage} />}
    </div>
  );
}

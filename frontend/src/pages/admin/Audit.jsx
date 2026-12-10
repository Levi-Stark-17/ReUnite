import { useState } from "react";
import { useFetch } from "../../hooks";
import { Alert, Empty, PageHeader, Pagination, Spinner, fmt } from "../../components/ui.jsx";

export default function Audit() {
  const [action, setAction] = useState("");
  const [page, setPage] = useState(1);
  const list = useFetch("/api/admin/audit-logs", { action, page, page_size: 25 });
  return (
    <div className="space-y-4">
      <PageHeader title="Audit log" subtitle="Every admin action and login, newest first." />
      <input className="input max-w-xs font-mono text-xs uppercase" placeholder="Filter by exact action, e.g. REPORT_APPROVED" value={action}
        onChange={(e) => { setAction(e.target.value.trim().toUpperCase()); setPage(1); }} />
      {list.loading && <Spinner />}
      <Alert>{list.error}</Alert>
      {list.data && list.data.items.length === 0 && <Empty>No log entries.</Empty>}
      {list.data && list.data.items.length > 0 && (
        <div className="card overflow-x-auto p-0">
          <table className="w-full text-left text-sm">
            <thead className="border-b bg-slate-50 text-xs uppercase text-slate-500">
              <tr><th className="p-3">When</th><th>Admin</th><th>Action</th><th>Entity</th><th>Details</th></tr>
            </thead>
            <tbody>
              {list.data.items.map((l) => (
                <tr key={l.id} className="border-b align-top last:border-0">
                  <td className="p-3 text-xs">{fmt(l.created_at)}</td>
                  <td>{l.admin_id ?? "system"}</td>
                  <td className="font-mono text-xs">{l.action}</td>
                  <td className="text-xs">{l.entity_type}{l.entity_id ? ` #${l.entity_id}` : ""}</td>
                  <td className="max-w-md break-words font-mono text-xs text-slate-600">{JSON.stringify(l.details)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {list.data && <Pagination page={page} pageSize={25} total={list.data.total} onChange={setPage} />}
    </div>
  );
}

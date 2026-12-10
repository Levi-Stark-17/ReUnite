import { useState } from "react";
import { api } from "../../api";
import { useFetch } from "../../hooks";
import { Alert, BriefCard, Empty, PageHeader, Pagination, ReasonModal, Spinner, StatusBadge } from "../../components/ui.jsx";

function Breakdown({ data }) {
  return (
    <table className="mt-3 w-full text-sm">
      <thead className="text-xs uppercase text-slate-500"><tr><th className="text-left">Field</th><th className="text-right">Similarity</th><th className="text-right">Points</th></tr></thead>
      <tbody>
        {Object.entries(data).map(([k, v]) => (
          <tr key={k} className="border-t"><td className="py-1 capitalize">{k.replace("_", " ")}</td>
            <td className="text-right">{Math.round(v.similarity * 100)}%</td>
            <td className="text-right">{v.points} / {v.weight}</td></tr>
        ))}
      </tbody>
    </table>
  );
}

export default function Matches() {
  const [status, setStatus] = useState("SUGGESTED");
  const [page, setPage] = useState(1);
  const list = useFetch("/api/admin/matches", { status, page, page_size: 10 });
  const [open, setOpen] = useState(null);
  const [dismiss, setDismiss] = useState(null);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");

  async function confirm(m) {
    setError("");
    try {
      await api.post(`/api/admin/matches/${m.id}/confirm`);
      list.reload();
    } catch (e) {
      setError(e.message);
    }
  }

  async function rescan() {
    setError("");
    try {
      const r = await api.post("/api/admin/matches/rescan");
      setNote(`Rescan finished: ${r.created} new suggestion(s).`);
      list.reload();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div className="space-y-4">
      <PageHeader title="Matches" subtitle="Suggested lost ↔ found pairs, best score first. Confirming emails the owner.">
        <button className="btn btn-secondary" onClick={rescan}>Rescan</button>
      </PageHeader>
      <select className="input max-w-[12rem]" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
        {["SUGGESTED", "CONFIRMED", "DISMISSED"].map((s) => <option key={s} value={s}>{s}</option>)}
      </select>
      <Alert kind="success">{note}</Alert>
      <Alert>{error || list.error}</Alert>
      {list.loading && <Spinner />}
      {list.data && list.data.items.length === 0 && <Empty>No {status.toLowerCase()} matches.</Empty>}

      {(list.data?.items || []).map((m) => (
        <div key={m.id} className="card space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <span className="text-2xl font-bold">{m.score}%</span>
              <StatusBadge value={m.status} />
            </div>
            <button className="text-sm text-indigo-600 hover:underline" onClick={() => setOpen(open === m.id ? null : m.id)}>
              {open === m.id ? "Hide" : "Show"} score breakdown
            </button>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full bg-indigo-500" style={{ width: `${m.score}%` }} /></div>
          <div className="grid gap-3 md:grid-cols-2"><BriefCard title="LOST" b={m.lost} /><BriefCard title="FOUND" b={m.found} /></div>
          {open === m.id && <Breakdown data={m.breakdown} />}
          {m.status === "SUGGESTED" && (
            <div className="flex gap-2">
              <button className="btn btn-success" onClick={() => confirm(m)}>Confirm match</button>
              <button className="btn btn-secondary" onClick={() => setDismiss(m)}>Dismiss</button>
            </div>
          )}
        </div>
      ))}
      {list.data && <Pagination page={page} pageSize={10} total={list.data.total} onChange={setPage} />}

      {dismiss && (
        <ReasonModal
          title="Dismiss match"
          confirmText="Dismiss"
          onClose={() => setDismiss(null)}
          onConfirm={async (reason) => {
            await api.post(`/api/admin/matches/${dismiss.id}/dismiss`, { reason });
            setDismiss(null);
            list.reload();
          }}
        />
      )}
    </div>
  );
}

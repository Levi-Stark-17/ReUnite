import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useFetch } from "../hooks";
import { Alert, Empty, PageHeader, Pagination, Spinner, fmtDate } from "../components/ui.jsx";

export default function Collect() {
  const nav = useNavigate();
  const cats = useFetch("/api/categories");
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);
  const [ref, setRef] = useState("");
  const list = useFetch("/api/collection/items", { q, category_id: category, page, page_size: 12 });

  return (
    <div className="space-y-6">
      <PageHeader title="Unclaimed items" subtitle="Nobody claimed these. If one is yours, request it. Staff will verify before handing it over." />
      <div className="flex flex-wrap gap-2">
        <input className="input max-w-xs" placeholder="Search items…" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        <select className="input max-w-xs" value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }}>
          <option value="">All categories</option>
          {(cats.data || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <form className="ml-auto flex gap-2" onSubmit={(e) => { e.preventDefault(); ref.trim() && nav(`/collect/requests/${ref.trim().toUpperCase()}`); }}>
          <input className="input font-mono uppercase" placeholder="Request ref CR-…" value={ref} onChange={(e) => setRef(e.target.value)} />
          <button className="btn btn-secondary">Track request</button>
        </form>
      </div>

      {list.loading && <Spinner />}
      <Alert>{list.error}</Alert>
      {list.data && list.data.items.length === 0 && <Empty>No items are open for collection right now.</Empty>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {(list.data?.items || []).map((i) => (
          <Link key={i.tracking_code} to={`/collect/${i.tracking_code}`} className="card transition hover:border-indigo-300 hover:shadow-md">
            <h3 className="font-semibold">{i.item_name}</h3>
            <p className="text-sm text-slate-500">{i.category}{i.color ? ` · ${i.color}` : ""}</p>
            <p className="mt-2 text-sm">Found at {i.location}</p>
            <p className="text-xs text-slate-500">on {fmtDate(i.found_date)}</p>
          </Link>
        ))}
      </div>
      {list.data && <Pagination page={page} pageSize={12} total={list.data.total} onChange={setPage} />}
    </div>
  );
}

import { Link } from "react-router-dom";
import { useFetch } from "../../hooks";
import { Alert, PageHeader, Spinner, StatusBadge } from "../../components/ui.jsx";

const TODO = [
  ["reports_to_review", "Reports to review", "/admin/reports"],
  ["matches_to_review", "Matches to review", "/admin/matches"],
  ["claims_to_review", "Claims to verify", "/admin/claims"],
  ["collection_requests_to_review", "Collection requests", "/admin/collection"],
  ["unclaimed_items", "Unclaimed items", "/admin/items?status=UNCLAIMED"],
  ["items_due_for_flagging", "Items due to be flagged unclaimed", "/admin/items?status=IN_CUSTODY"],
];

function Counts({ title, data }) {
  const entries = Object.entries(data || {});
  return (
    <div className="card">
      <h2 className="mb-3 font-semibold">{title}</h2>
      {entries.length === 0 && <p className="text-sm text-slate-500">Nothing yet.</p>}
      <ul className="space-y-2">
        {entries.map(([k, n]) => (
          <li key={k} className="flex items-center justify-between text-sm"><StatusBadge value={k} /><b>{n}</b></li>
        ))}
      </ul>
    </div>
  );
}

export default function Dashboard() {
  const d = useFetch("/api/admin/dashboard");
  return (
    <div className="space-y-6">
      <PageHeader title="Dashboard" subtitle="Everything waiting for you." />
      {d.loading && <Spinner />}
      <Alert>{d.error}</Alert>
      {d.data && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {TODO.map(([key, label, to]) => (
              <Link key={key} to={to} className={`card transition hover:shadow-md ${d.data.pending[key] > 0 ? "border-amber-300 bg-amber-50" : ""}`}>
                <p className="text-3xl font-bold">{d.data.pending[key]}</p>
                <p className="text-sm text-slate-600">{label}</p>
              </Link>
            ))}
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <Counts title="Reports by status" data={d.data.reports} />
            <Counts title="Items by status" data={d.data.items} />
          </div>
        </>
      )}
    </div>
  );
}

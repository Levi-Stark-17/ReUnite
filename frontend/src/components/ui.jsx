import { useState } from "react";

// ---------- formatting ----------
export function fmt(s) {
  if (!s) return "—";
  // SQLite returns naive timestamps; the backend stores UTC, so mark them as UTC.
  const iso = /(Z|[+-]\d\d:\d\d)$/.test(s) ? s : `${s}Z`;
  return new Date(iso).toLocaleString();
}
export const fmtDate = (s) => (s ? new Date(`${s}T00:00:00`).toLocaleDateString() : "—");

// ---------- badges ----------
const COLORS = {
  green: "bg-green-100 text-green-800",
  amber: "bg-amber-100 text-amber-800",
  red: "bg-red-100 text-red-800",
  indigo: "bg-indigo-100 text-indigo-800",
  slate: "bg-slate-100 text-slate-700",
  sky: "bg-sky-100 text-sky-800",
  orange: "bg-orange-100 text-orange-800",
};
const STATUS_COLOR = {
  PENDING_OTP: "amber", PENDING_REVIEW: "amber", PENDING: "amber", SUGGESTED: "amber",
  APPROVED: "green", COLLECTED: "green", HANDED_OVER: "green", FOUND: "green",
  MATCHED: "indigo", CONFIRMED: "indigo", OPEN_FOR_COLLECTION: "indigo",
  IN_CUSTODY: "sky", UNCLAIMED: "orange",
  REJECTED: "red", LOST: "red",
  CLOSED: "slate", DISMISSED: "slate", CANCELLED: "slate",
};
export function StatusBadge({ value }) {
  const cls = COLORS[STATUS_COLOR[value] || "slate"];
  return (
    <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold ${cls}`}>
      {String(value).replaceAll("_", " ")}
    </span>
  );
}

// ---------- small pieces ----------
export function Alert({ kind = "error", children }) {
  if (!children) return null;
  const styles = {
    error: "border-red-200 bg-red-50 text-red-800",
    success: "border-green-200 bg-green-50 text-green-800",
    info: "border-sky-200 bg-sky-50 text-sky-800",
  };
  return <div className={`rounded-lg border px-4 py-3 text-sm ${styles[kind]}`}>{children}</div>;
}

export function Spinner({ label = "Loading…" }) {
  return <p className="py-6 text-center text-sm text-slate-500">{label}</p>;
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      <div className="flex gap-2">{children}</div>
    </div>
  );
}

export function Field({ label, hint, children }) {
  return (
    <div>
      <label className="label">{label}</label>
      {children}
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

export function Info({ label, children }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-sm">{children || "—"}</dd>
    </div>
  );
}

export function Pagination({ page, pageSize, total, onChange }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (total <= pageSize) return null;
  return (
    <div className="mt-4 flex items-center justify-between text-sm">
      <span className="text-slate-500">{total} results</span>
      <div className="flex items-center gap-2">
        <button className="btn btn-secondary" disabled={page <= 1} onClick={() => onChange(page - 1)}>Prev</button>
        <span>Page {page} / {pages}</span>
        <button className="btn btn-secondary" disabled={page >= pages} onClick={() => onChange(page + 1)}>Next</button>
      </div>
    </div>
  );
}

export function Empty({ children = "Nothing here." }) {
  return <div className="card text-center text-sm text-slate-500">{children}</div>;
}

export function BriefCard({ title, b }) {
  return (
    <div className="rounded-lg border border-slate-200 p-3">
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">{title} · {b.tracking_code}</p>
      <p className="font-medium">{b.item_name}</p>
      <dl className="mt-2 grid grid-cols-2 gap-2">
        <Info label="Category">{b.category}</Info>
        <Info label="Date">{fmtDate(b.event_date)}</Info>
        <Info label="Colour">{b.color}</Info>
        <Info label="Brand">{b.brand}</Info>
        <Info label="Location">{b.location}</Info>
      </dl>
      <p className="mt-2 text-xs uppercase tracking-wide text-slate-500">Description</p>
      <p className="whitespace-pre-wrap text-sm">{b.description || "—"}</p>
      {b.image_url && <img src={b.image_url} alt="" className="mt-2 h-32 rounded-lg object-cover" />}
    </div>
  );
}

// ---------- modals ----------
export function Modal({ title, onClose, children, wide }) {
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-slate-900/50 p-4" onClick={onClose}>
      <div
        className={`mt-8 w-full ${wide ? "max-w-3xl" : "max-w-md"} rounded-xl bg-white p-6 shadow-xl`}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-start justify-between gap-4">
          <h3 className="text-lg font-semibold">{title}</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-700" aria-label="Close">✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}

/** Asks for a text (reason / remarks), then calls onConfirm(text). Closing is the parent's job. */
export function ReasonModal({ title, label = "Reason", confirmText = "Confirm", minLength = 5, danger, onConfirm, onClose }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    if (text.trim().length < minLength) {
      setError(`Please enter at least ${minLength} characters.`);
      return;
    }
    setBusy(true);
    setError("");
    try {
      await onConfirm(text.trim());
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <Modal title={title} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label={label}>
          <textarea className="input" rows={3} value={text} onChange={(e) => setText(e.target.value)} autoFocus />
        </Field>
        <Alert>{error}</Alert>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button className={`btn ${danger ? "btn-danger" : "btn-primary"}`} disabled={busy}>{busy ? "Please wait…" : confirmText}</button>
        </div>
      </form>
    </Modal>
  );
}

const ID_TYPES = ["AADHAAR", "PAN", "DRIVING_LICENCE", "PASSPORT", "VOTER_ID", "COLLEGE_ID", "OTHER"];

/** Handover form: stores only the last 4 characters of the ID, never the full number. */
export function HandoverModal({ onSubmit, onClose }) {
  const [f, setF] = useState({ received_by_name: "", id_proof_type: "COLLEGE_ID", id_proof_last4: "", notes: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await onSubmit({
        received_by_name: f.received_by_name,
        id_proof_type: f.id_proof_type,
        id_proof_last4: f.id_proof_last4 || null,
        notes: f.notes || null,
      });
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <Modal title="Record handover" onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Received by (full name)">
          <input className="input" required minLength={2} value={f.received_by_name} onChange={set("received_by_name")} />
        </Field>
        <Field label="ID shown">
          <select className="input" value={f.id_proof_type} onChange={set("id_proof_type")}>
            {ID_TYPES.map((t) => <option key={t} value={t}>{t.replaceAll("_", " ")}</option>)}
          </select>
        </Field>
        <Field label="Last 4 characters of ID number" hint="Only these 4 are stored. Never type the full number.">
          <input className="input" maxLength={4} pattern="[A-Za-z0-9]{4}" value={f.id_proof_last4} onChange={set("id_proof_last4")} />
        </Field>
        <Field label="Notes (optional)">
          <textarea className="input" rows={2} value={f.notes} onChange={set("notes")} />
        </Field>
        <Alert>{error}</Alert>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn btn-success" disabled={busy}>{busy ? "Saving…" : "Confirm handover"}</button>
        </div>
      </form>
    </Modal>
  );
}

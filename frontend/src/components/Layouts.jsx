import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth.jsx";

const link = ({ isActive }) =>
  `rounded-lg px-3 py-2 text-sm font-medium transition ${
    isActive ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
  }`;

const adminPill = ({ isActive }) =>
  `ml-1 rounded-full px-4 py-2 text-sm font-semibold transition ${
    isActive ? "bg-indigo-700 text-white" : "bg-slate-900 text-white hover:bg-indigo-600"
  }`;

/** Brand: two overlapping circles (two things coming back together) + the name "ReUnite". */
function Logo() {
  return (
    <span className="inline-flex items-center gap-3">
      <span className="grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br from-indigo-500 via-violet-500 to-fuchsia-500 text-white shadow-glow">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="h-6 w-6">
          <circle cx="8.5" cy="12" r="5" />
          <circle cx="15.5" cy="12" r="5" />
        </svg>
      </span>
      <span className="flex flex-col leading-none">
        <span className="text-xl font-extrabold tracking-tight text-gradient">ReUnite</span>
        <span className="mt-1 text-[11px] font-medium text-slate-500">Smart Lost &amp; Found</span>
      </span>
    </span>
  );
}

export function PublicLayout() {
  const { pathname } = useLocation();
  const isHome = pathname === "/";
  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-40 border-b border-slate-200/70 bg-white/75 backdrop-blur-lg">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-2.5">
          <Link to="/" aria-label="ReUnite home"><Logo /></Link>
          <nav className="flex flex-wrap items-center gap-1">
            <NavLink to="/report/lost" className={link}>Report lost</NavLink>
            <NavLink to="/report/found" className={link}>Report found</NavLink>
            <NavLink to="/track" className={link}>Track</NavLink>
            <NavLink to="/claim" className={link}>Claim</NavLink>
            <NavLink to="/collect" className={link}>Collect</NavLink>
            <NavLink to="/admin" className={adminPill}>Admin</NavLink>
          </nav>
        </div>
      </header>

      {/* Home is full-bleed (its sections fill the window); other pages keep a centred column */}
      <main className={isHome ? "flex-1" : "mx-auto w-full max-w-5xl flex-1 animate-fade-up px-4 py-8"}>
        <Outlet />
      </main>

      <footer className="border-t border-slate-200/70 bg-white py-5 text-center text-xs text-slate-400">
        ReUnite · Smart Lost &amp; Found · Advanced Software Engineering project
      </footer>
    </div>
  );
}

const ADMIN_LINKS = [
  ["/admin", "Dashboard", true],
  ["/admin/reports", "Reports"],
  ["/admin/matches", "Matches"],
  ["/admin/claims", "Claims"],
  ["/admin/items", "Items"],
  ["/admin/collection", "Collection requests"],
  ["/admin/handovers", "Handovers"],
  ["/admin/audit", "Audit log"],
];

export function AdminLayout() {
  const { admin, logout } = useAuth();
  const nav = useNavigate();
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col border-r border-slate-200/80 bg-white p-4">
        <Link to="/admin" className="mb-6 block"><Logo /></Link>
        <p className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Admin panel</p>
        <nav className="flex flex-col gap-1">
          {ADMIN_LINKS.map(([to, label, end]) => (
            <NavLink key={to} to={to} end={end} className={link}>{label}</NavLink>
          ))}
        </nav>
        <div className="mt-auto rounded-xl bg-slate-50 p-3 text-sm">
          <p className="text-slate-500">Signed in as <b className="text-slate-800">{admin?.username || "…"}</b></p>
          <button className="mt-2 font-medium text-indigo-600 hover:underline" onClick={() => { logout(); nav("/admin/login"); }}>Log out</button>
          <Link to="/" className="mt-1 block text-slate-500 hover:text-slate-800">← Public site</Link>
        </div>
      </aside>
      <main className="min-w-0 flex-1 p-6 lg:p-8"><Outlet /></main>
    </div>
  );
}

import { Link } from "react-router-dom";

function Icon({ paths }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="h-7 w-7">
      {paths.map((d) => <path key={d} d={d} />)}
    </svg>
  );
}

const ACTIONS = [
  {
    to: "/track",
    title: "Track a report",
    text: "Check the progress of your lost or found report with your tracking code.",
    cta: "Track now",
    tone: "from-sky-500 to-cyan-400",
    paths: [
      "M15 10.5a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z",
      "M19.5 10.5c0 7.142-7.5 11.25-7.5 11.25S4.5 17.642 4.5 10.5a7.5 7.5 0 1 1 15 0Z",
    ],
  },
  {
    to: "/claim",
    title: "Claim my item",
    text: "A match was confirmed? Prove it is yours with a quick OTP check and collect it.",
    cta: "Start a claim",
    tone: "from-amber-500 to-orange-400",
    paths: [
      "M21 11.25v8.25a1.5 1.5 0 0 1-1.5 1.5H5.25a1.5 1.5 0 0 1-1.5-1.5v-8.25M12 4.875A2.625 2.625 0 1 0 9.375 7.5H12m0-2.625V7.5m0-2.625A2.625 2.625 0 1 1 14.625 7.5H12m0 0V21m-8.625-9.75h18c.621 0 1.125-.504 1.125-1.125v-1.5c0-.621-.504-1.125-1.125-1.125h-18c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125Z",
    ],
  },
  {
    to: "/collect",
    title: "Browse unclaimed items",
    text: "Items nobody claimed are open for anyone to request. See what is waiting.",
    cta: "Browse items",
    tone: "from-violet-500 to-fuchsia-400",
    paths: [
      "m20.25 7.5-.625 10.632a2.25 2.25 0 0 1-2.247 2.118H6.622a2.25 2.25 0 0 1-2.247-2.118L3.75 7.5M10 11.25h4M3.375 7.5h17.25c.621 0 1.125-.504 1.125-1.125v-1.5c0-.621-.504-1.125-1.125-1.125H3.375c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125Z",
    ],
  },
];

const STEPS = [
  ["Report", "Report a lost or found item. Lost reports are verified with an email OTP."],
  ["Match", "Staff review each report, then the system suggests matches with a score."],
  ["Claim", "When staff confirm a match you get an email and can submit a claim (another OTP)."],
  ["Handover", "Staff verify your proof and hand the item over. Unclaimed items are later opened to everyone."],
];

// Each section fills the window below the 61px sticky navbar.
const SCREEN = "min-h-[calc(100svh-61px)]";

export default function Home() {
  return (
    <div>
      {/* ---------- screen 1: hero + quick actions ---------- */}
      <section className={`relative flex ${SCREEN} flex-col justify-center overflow-hidden px-4 py-10 sm:px-8`}>
        <div className="pointer-events-none absolute inset-x-0 -top-32 -z-10 mx-auto h-96 max-w-4xl rounded-full bg-gradient-to-r from-indigo-300/40 via-violet-300/40 to-sky-300/40 blur-3xl" />

        <div className="mx-auto w-full max-w-6xl text-center">
          <span className="inline-flex items-center gap-2 rounded-full border border-indigo-100 bg-white px-3 py-1 text-xs font-semibold text-indigo-700 shadow-sm">
            <span className="h-1.5 w-1.5 rounded-full bg-indigo-500" /> Matched automatically · Verified by staff
          </span>

          <h1 className="mt-5 text-3xl font-extrabold leading-tight md:whitespace-nowrap md:text-4xl lg:text-5xl xl:text-6xl">
            Lost something? <span className="text-gradient">Found something?</span>
          </h1>

          <p className="mx-auto mt-4 max-w-2xl text-base text-slate-600 sm:text-lg">
            Reports are matched automatically, verified by staff, and handed over with a full audit trail.
          </p>

          <div className="mt-7 flex flex-wrap items-center justify-center gap-3">
            <Link to="/report/lost" className="btn btn-primary px-7 py-3 text-base">I lost something</Link>
            <Link to="/report/found" className="btn btn-secondary px-7 py-3 text-base">I found something</Link>
          </div>

          <div className="mt-12 grid gap-6 text-left md:grid-cols-3">
            {ACTIONS.map((a, i) => (
              <Link
                key={a.to}
                to={a.to}
                style={{ animationDelay: `${i * 80}ms` }}
                className="card card-hover group flex animate-fade-up flex-col p-7"
              >
                <span className={`grid h-14 w-14 place-items-center rounded-2xl bg-gradient-to-br ${a.tone} text-white shadow-soft`}>
                  <Icon paths={a.paths} />
                </span>
                <h2 className="mt-5 text-xl font-bold">{a.title}</h2>
                <p className="mt-2 flex-1 text-sm leading-relaxed text-slate-600">{a.text}</p>
                <span className="mt-5 inline-flex items-center gap-1 text-sm font-semibold text-indigo-600">
                  {a.cta}
                  <span className="transition group-hover:translate-x-1">→</span>
                </span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* ---------- screen 2: how it works (full window) ---------- */}
      <section className={`flex ${SCREEN} flex-col justify-center border-y border-slate-200/70 bg-white px-4 py-14 sm:px-8`}>
        <div className="mx-auto w-full max-w-6xl">
          <div className="text-center">
            <p className="text-sm font-semibold uppercase tracking-widest text-indigo-600">Simple &amp; transparent</p>
            <h2 className="mt-2 text-3xl font-extrabold sm:text-4xl lg:text-5xl">How it works</h2>
            <p className="mx-auto mt-3 max-w-xl text-slate-500">Four steps from report to handover, with every action recorded.</p>
          </div>

          <ol className="mt-12 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map(([title, text], i) => (
              <li key={title} className="relative rounded-2xl border border-slate-200/80 bg-slate-50 p-7 transition duration-200 hover:-translate-y-1 hover:shadow-lift">
                <span className="text-gradient text-5xl font-extrabold">0{i + 1}</span>
                <h3 className="mt-3 text-xl font-bold">{title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{text}</p>
              </li>
            ))}
          </ol>

          <div className="mt-12 text-center">
            <Link to="/report/lost" className="btn btn-primary px-8 py-3 text-base">Get started</Link>
          </div>
        </div>
      </section>
    </div>
  );
}

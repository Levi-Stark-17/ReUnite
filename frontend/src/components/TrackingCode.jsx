import { useState } from "react";

/** Big, copyable code the user must keep (tracking code / request reference). */
export default function TrackingCode({ label, code }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard may be blocked; the code is still visible */
    }
  }
  return (
    <div className="rounded-xl border-2 border-dashed border-indigo-300 bg-indigo-50 p-5 text-center">
      <p className="text-xs uppercase tracking-wide text-indigo-700">{label}</p>
      <p className="my-2 font-mono text-3xl font-bold tracking-wider">{code}</p>
      <button type="button" onClick={copy} className="text-sm text-indigo-700 hover:underline">
        {copied ? "Copied ✓" : "Copy"}
      </button>
    </div>
  );
}

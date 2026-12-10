import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <div className="mx-auto mt-24 max-w-md text-center">
      <h1 className="text-4xl font-bold">404</h1>
      <p className="mt-2 text-slate-600">That page does not exist.</p>
      <Link to="/" className="btn btn-primary mt-6">Go home</Link>
    </div>
  );
}

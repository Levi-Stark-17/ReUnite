import { useEffect, useState } from "react";
import { api } from "./api";

/** GET `path` with `params`; pass enabled=false (or path=null) to skip. `reload()` refetches. */
export function useFetch(path, params, enabled = true) {
  const active = Boolean(path) && enabled;
  const [state, setState] = useState({ data: null, error: "", loading: active });
  const [tick, setTick] = useState(0);
  const key = JSON.stringify([path, params]);

  useEffect(() => {
    if (!active) {
      setState({ data: null, error: "", loading: false });
      return undefined;
    }
    let cancelled = false;
    setState((s) => ({ ...s, loading: true, error: "" }));
    api
      .get(path, params)
      .then((data) => !cancelled && setState({ data, error: "", loading: false }))
      .catch((e) => !cancelled && setState({ data: null, error: e.message, loading: false }));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, tick, active]);

  return { ...state, reload: () => setTick((t) => t + 1) };
}

/** Minimal data hook: load once per key, keep the last good value in a small cache, allow reload. */

import { useCallback, useEffect, useRef, useState } from "react";

const cache = new Map<string, unknown>();

export interface ApiState<T> {
  data: T | undefined;
  error: unknown;
  loading: boolean;
  reload: () => Promise<void>;
  setData: (value: T) => void;
}

export function useApi<T>(key: string | null, load: () => Promise<T>): ApiState<T> {
  const [data, setDataState] = useState<T | undefined>(() => (key ? (cache.get(key) as T | undefined) : undefined));
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState<boolean>(key !== null && !cache.has(key));
  const loadRef = useRef(load);
  loadRef.current = load;
  const keyRef = useRef(key);
  keyRef.current = key;

  const reload = useCallback(async () => {
    const current = keyRef.current;
    if (current === null) return;
    setLoading(true);
    setError(null);
    try {
      const value = await loadRef.current();
      cache.set(current, value);
      if (keyRef.current === current) setDataState(value);
    } catch (e) {
      if (keyRef.current === current) setError(e);
    } finally {
      if (keyRef.current === current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (key === null) return;
    setDataState(cache.get(key) as T | undefined);
    void reload();
  }, [key, reload]);

  const setData = useCallback((value: T) => {
    if (keyRef.current !== null) cache.set(keyRef.current, value);
    setDataState(value);
  }, []);

  return { data, error, loading, reload, setData };
}

export function invalidate(prefix: string): void {
  for (const key of cache.keys()) if (key.startsWith(prefix)) cache.delete(key);
}

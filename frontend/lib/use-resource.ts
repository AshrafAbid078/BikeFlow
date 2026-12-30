'use client';

import { useEffect, useState } from 'react';
import { ApiError, type Endpoint, request } from './api';

export type Resource<T> =
  | { status: 'idle' | 'loading' }
  | { status: 'ready'; data: T }
  | { status: 'error'; error: ApiError };

export function useResource<T>(path: Endpoint<T> | null): Resource<T> & { retry: () => void } {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ path: string; attempt: number; value: Resource<T> }>();

  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    request(path, controller.signal).then(
      data => {
        if (!controller.signal.aborted) setResult({ path, attempt, value: { status: 'ready', data } });
      },
      error => {
        if (!controller.signal.aborted) setResult({ path, attempt, value: { status: 'error', error } });
      },
    );
    return () => controller.abort();
  }, [path, attempt]);

  const retry = () => setAttempt(previous => previous + 1);
  if (!path) return { status: 'idle', retry };
  if (result?.path !== path || result.attempt !== attempt) return { status: 'loading', retry };
  return { ...result.value, retry };
}

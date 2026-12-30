'use client';

import { createContext, type ReactNode, useContext, useRef, useState } from 'react';
import { Eye } from 'lucide-react';
import { type Actual, ApiError, api, request } from '@/lib/api';
import { integer, number } from '@/lib/format';

type RevealState = { status: 'loading' } | { status: 'error'; error: ApiError } | { status: 'ready'; data: Actual };
const RevealContext = createContext<{ states: ReadonlyMap<string, RevealState>; reveal: (id: string) => void } | null>(null);

export function RevealProvider({ children }: { children: ReactNode }) {
  const [states, setStates] = useState<Map<string, RevealState>>(() => new Map());
  const inFlight = useRef(new Set<string>());

  function setState(id: string, value: RevealState) {
    setStates(previous => new Map(previous).set(id, value));
  }

  async function reveal(id: string) {
    if (inFlight.current.has(id) || states.get(id)?.status === 'ready') return;
    inFlight.current.add(id);
    setState(id, { status: 'loading' });
    try {
      const data = await request(api.actual(id));
      setState(id, { status: 'ready', data });
    } catch (error) {
      setState(id, { status: 'error', error: error instanceof ApiError ? error : new ApiError('INTERNAL_ERROR') });
    } finally {
      inFlight.current.delete(id);
    }
  }

  return <RevealContext.Provider value={{ states, reveal }}>{children}</RevealContext.Provider>;
}

export function useReveal(id: string) {
  const context = useContext(RevealContext);
  if (!context) throw new Error('RevealProvider is required for forecast pages.');
  return { state: context.states.get(id), reveal: () => context.reveal(id) };
}

export function RevealButton({ id, description }: { id: string; description?: string }) {
  const { state, reveal } = useReveal(id);
  if (state?.status === 'ready') return <span className="text-sm font-medium text-teal-800" role="status">Actual revealed</span>;
  const label = state?.status === 'error' ? 'Retry reveal' : 'Reveal actual';

  return (
    <div className="min-w-0">
      <button type="button" className="button button-secondary" onClick={reveal} disabled={state?.status === 'loading'}
        aria-label={description ? `${label} for ${description}` : undefined}>
        <Eye size={16} aria-hidden="true" />
        {state?.status === 'loading' ? 'Revealing…' : label}
      </button>
      {state?.status === 'loading' && <span className="sr-only" role="status">Looking up the recorded count</span>}
      {state?.status === 'error' && <p className="mt-2 text-sm text-red-800" role="alert">{state.error.message}</p>}
    </div>
  );
}

export function ActualValues({ id }: { id: string }) {
  const { state } = useReveal(id);
  if (state?.status !== 'ready') return null;

  return (
    <dl className="fact-grid" aria-label="Revealed actual and error">
      <div><dt>Recorded actual</dt><dd>{integer(state.data.actual)} <small>rentals/hour</small></dd></div>
      <div><dt>Absolute error</dt><dd>{number(state.data.absolute_error)} <small>rentals/hour</small></dd></div>
    </dl>
  );
}

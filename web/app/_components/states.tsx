"use client";

// What the results area shows when there are no results in it: still loading,
// something went wrong, or nothing has been asked for yet.

import { useEffect, useState, type ReactNode } from "react";
import { AlertIcon, Spinner } from "./icons";

// The backend sleeps when idle and can take up to a minute to wake. Most
// requests answer well inside this, so only then do we explain the wait.
const SLOW_AFTER_MS = 4000;

export function LoadingState({ label }: { label: string }) {
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);

  return (
    <div role="status">
      <div className="flex items-center gap-2.5 text-body text-fg">
        <Spinner className="text-accent" />
        {label}
      </div>
      {slow && (
        <p className="mt-2 max-w-xl text-small text-muted">
          Still working. The API sleeps when it has been idle, so the first request can take up to
          a minute while it wakes up.
        </p>
      )}

      <div aria-hidden className="mt-5 space-y-2">
        {[0, 1, 2].map((i) => (
          <div
            key={i}
            className="card flex animate-shimmer gap-4 p-4 motion-reduce:animate-none"
            style={{ animationDelay: `${i * 0.18}s` }}
          >
            <div className="h-4 w-6 rounded bg-raised" />
            <div className="flex-1 space-y-2.5">
              <div className="h-4 w-3/5 rounded bg-raised" />
              <div className="h-3 w-4/5 rounded bg-raised" />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ErrorState({ message, children }: { message: string; children?: ReactNode }) {
  return (
    <div role="alert" className="flex gap-3 rounded-xl border border-notice/30 bg-notice/5 p-4 sm:p-5">
      <AlertIcon className="mt-1 shrink-0 text-notice" />
      <div className="min-w-0">
        <p className="text-body break-words text-fg">{message}</p>
        {children && <div className="mt-2 text-small text-muted">{children}</div>}
      </div>
    </div>
  );
}

export function EmptyState({ children }: { children: ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-line-strong px-5 py-10 text-center">
      <div aria-hidden className="mx-auto flex w-24 flex-col gap-1.5">
        <span className="h-1.5 w-8 rounded-full bg-line-strong" />
        <span className="h-1.5 w-16 rounded-full bg-line-strong" />
        <span className="h-1.5 w-24 rounded-full bg-line-strong" />
      </div>
      <p className="mx-auto mt-5 max-w-md text-body text-balance text-muted">{children}</p>
    </div>
  );
}

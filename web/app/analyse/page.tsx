"use client";

import { useState } from "react";
import {
  BreakageList,
  NoneImportedNote,
  Note,
  RankingBadge,
  statusNote,
  type Breakage,
} from "../_components/breakages";
import { CommandBlock } from "../_components/command-block";
import { FixerSection } from "../_components/fixer-section";
import { EmptyState, ErrorState, LoadingState } from "../_components/states";
import { API, API_MISSING_MESSAGE, API_UNREACHABLE_MESSAGE, errorMessage } from "../_lib/api";
import { fixerCommand } from "../_lib/fixer";

type ReleaseResult = {
  version: string;
  analysis_status: string;
  ranking: string;
  total: number;
  n_imported: number;
  breakages: Breakage[];
};

type PackageResult = {
  package: string;
  current: string;
  latest: string;
  releases: ReleaseResult[];
  older_releases_not_shown: number;
};

type AnalyzeResult = {
  model_version: string | null;
  packages: PackageResult[];
  up_to_date: { package: string; version: string; latest: string }[];
  not_tracked: string[];
  skipped: { line_number: number; line: string; reason: string }[];
};

const MAX_CHARS = 20_000; // the API rejects anything longer
const EXAMPLE = `cryptography==46.0.7
flask>=2.0   # not pinned, so BreakRank will skip it and say why
`;

export default function Analyse() {
  const [text, setText] = useState("");
  const [data, setData] = useState<AnalyzeResult | null>(null);
  const [error, setError] = useState<string | null>(API ? null : API_MISSING_MESSAGE);
  const [loading, setLoading] = useState(false);

  async function analyse() {
    if (!API) {
      setError(API_MISSING_MESSAGE);
      return;
    }
    if (!text.trim()) {
      setError("Paste a requirements.txt first.");
      return;
    }
    if (text.length > MAX_CHARS) {
      setError(`That is ${text.length.toLocaleString()} characters; the limit is ${MAX_CHARS.toLocaleString()}.`);
      return;
    }
    setLoading(true);
    setError(null);
    setData(null);

    try {
      const res = await fetch(`${API}/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ requirements: text }),
      });
      if (!res.ok) {
        setError(await errorMessage(res, `The API returned an error (${res.status}).`));
        return;
      }
      setData((await res.json()) as AnalyzeResult);
    } catch {
      setError(API_UNREACHABLE_MESSAGE);
    } finally {
      setLoading(false);
    }
  }

  const pinnedCount = data
    ? data.packages.length + data.up_to_date.length + data.not_tracked.length
    : 0;

  return (
    <div className="mx-auto w-full max-w-4xl px-4 sm:px-6">
      <section className="pt-12 pb-8 sm:pt-16 sm:pb-10">
        <h1 className="text-display font-semibold text-balance text-fg">Analyse a requirements.txt</h1>
        <p className="mt-4 max-w-2xl text-lead text-muted">
          For each package pinned with <code className="font-mono text-body text-fg">==</code>, see
          what changed between your version and the newest one we hold, ranked within each release.
        </p>
      </section>

      <section aria-label="Your requirements" className="card overflow-hidden">
        {/* The top bar reads like a file tab: its name on the left, its size on the right. */}
        <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-2.5">
          <label htmlFor="requirements" className="font-mono text-small text-muted">
            requirements.txt
          </label>
          <span
            className={`font-mono text-micro tabular-nums ${
              text.length > MAX_CHARS ? "text-notice" : "text-faint"
            }`}
          >
            {text.length.toLocaleString()} / {MAX_CHARS.toLocaleString()}
          </span>
        </div>
        <textarea
          id="requirements"
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={10}
          spellCheck={false}
          autoCapitalize="none"
          placeholder={"cryptography==46.0.7\nrequests==2.32.3"}
          className="block w-full resize-y bg-ink p-4 font-mono text-base text-fg outline-none
                     placeholder:text-faint focus:ring-1 focus:ring-accent focus:ring-inset sm:text-small"
        />
        <div className="flex flex-wrap items-center gap-3 border-t border-line p-4">
          <button type="button" onClick={analyse} disabled={loading} className="btn-primary">
            {loading ? "Analysing…" : "Analyse"}
          </button>
          <button type="button" onClick={() => setText(EXAMPLE)} className="chip">
            Use an example
          </button>
        </div>
      </section>

      <div className="mt-8">
        {loading && <LoadingState label="Analysing your requirements…" />}

        {error && <ErrorState message={error} />}

        {!data && !error && !loading && (
          <EmptyState>
            Paste a requirements.txt above to see what changed since the versions you pin.
          </EmptyState>
        )}

        {data && (
          <section aria-label="Results" className="space-y-8">
            <p className="text-body text-muted">
              {pinnedCount} pinned {pinnedCount === 1 ? "package" : "packages"}:{" "}
              <span className="font-medium text-fg">{data.packages.length} with newer releases</span>,{" "}
              {data.up_to_date.length} up to date, {data.not_tracked.length} not tracked.
              {data.skipped.length > 0 &&
                ` ${data.skipped.length} ${data.skipped.length === 1 ? "line" : "lines"} skipped.`}
            </p>

            {data.packages.map((p) => {
              const command = fixerCommand(p.package, p.current, p.latest);
              return (
                <article key={p.package} className="card overflow-hidden">
                  <header className="border-b border-line p-4 sm:p-5">
                    <h2 className="flex flex-wrap items-baseline gap-x-3 gap-y-1 text-title font-semibold text-fg">
                      {p.package}
                      <span className="font-mono text-body font-normal text-muted">
                        {p.current} <span className="text-accent">→</span> {p.latest}
                      </span>
                    </h2>
                    <p className="mt-1.5 text-small text-muted">
                      {p.releases.length} newer {p.releases.length === 1 ? "release" : "releases"}, newest
                      first. Each list is ranked within its own release.
                      {p.older_releases_not_shown > 0 &&
                        ` ${p.older_releases_not_shown} older ${
                          p.older_releases_not_shown === 1 ? "release is" : "releases are"
                        } not shown.`}
                    </p>

                    {command && (
                      <div className="mt-4">
                        <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                          <p className="label">Fix it on your machine</p>
                          <a href="#fix" className="text-micro text-muted underline decoration-line-strong underline-offset-4 transition-colors hover:text-fg hover:decoration-accent">
                            How to install breakrank-fix
                          </a>
                        </div>
                        <CommandBlock command={command} what={`the fixer command for ${p.package}`} />
                      </div>
                    )}
                  </header>

                  <div className="divide-y divide-line">
                    {p.releases.map((r) => (
                      <section key={r.version} className="p-4 sm:p-5">
                        <div className="mb-4 flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
                          <h3 className="font-mono text-heading font-medium text-fg">{r.version}</h3>
                          <div className="flex flex-wrap items-start gap-x-3 gap-y-1.5 text-micro text-faint">
                            {r.total > 0 && (
                              <span className="py-1">
                                top {r.breakages.length} of {r.total.toLocaleString()}
                              </span>
                            )}
                            {r.total > 0 && <RankingBadge ranking={r.ranking} />}
                          </div>
                        </div>

                        {r.total === 0 ? (
                          <Note>{statusNote(r.analysis_status)}</Note>
                        ) : (
                          <>
                            {r.n_imported === 0 && <NoneImportedNote total={r.total} />}
                            <BreakageList items={r.breakages} />
                          </>
                        )}
                      </section>
                    ))}
                  </div>
                </article>
              );
            })}

            {data.up_to_date.length > 0 && (
              <section>
                <h2 className="label mb-3">Already on the newest release we hold</h2>
                <ul className="flex flex-wrap gap-2">
                  {data.up_to_date.map((u, i) => (
                    <li
                      key={`${u.package}-${i}`}
                      className="rounded-md border border-line bg-surface px-2.5 py-1 font-mono text-small text-muted"
                    >
                      {u.package} {u.version}
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {data.not_tracked.length > 0 && (
              <section>
                <h2 className="label mb-3">Not tracked by BreakRank</h2>
                <ul className="flex flex-wrap gap-2">
                  {data.not_tracked.map((name, i) => (
                    <li
                      key={`${name}-${i}`}
                      className="rounded-md border border-dashed border-line-strong px-2.5 py-1 font-mono text-small text-muted"
                    >
                      {name}
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {data.skipped.length > 0 && (
              <section>
                <h2 className="label mb-3">Lines we could not use</h2>
                <ul className="card divide-y divide-line">
                  {data.skipped.map((s) => (
                    <li
                      key={s.line_number}
                      className="grid gap-x-4 gap-y-1 px-4 py-3 text-small sm:grid-cols-[4rem_minmax(0,1fr)]"
                    >
                      <span className="font-mono text-faint">line {s.line_number}</span>
                      <span className="min-w-0 text-muted">
                        <code className="font-mono break-all text-fg">{s.line}</code> — {s.reason}
                      </span>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </section>
        )}
      </div>

      <FixerSection />
    </div>
  );
}

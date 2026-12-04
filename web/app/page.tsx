"use client";

import { useState } from "react";
import {
  BreakageList,
  NoneImportedNote,
  Note,
  RankingBadge,
  statusNote,
  type Breakage,
} from "./_components/breakages";
import { FixerSection } from "./_components/fixer-section";
import { HowItWorks } from "./_components/how-it-works";
import { EmptyState, ErrorState, LoadingState } from "./_components/states";
import { API, API_MISSING_MESSAGE, API_UNREACHABLE_MESSAGE, errorMessage } from "./_lib/api";

type Result = {
  package: string;
  version: string;
  model_version: string | null;
  ranking: string;
  analysis_status: string;
  total: number;
  n_imported?: number;
  breakages: Breakage[];
};

// Only releases you have opened on the live site yourself. Preset buttons mean
// you never type a package name on stage.
const PRESETS = [
  { pkg: "cryptography", version: "47.0.0" },
  { pkg: "sglang", version: "0.5.10" },
  { pkg: "cryptography", version: "50.0.1" },
];

export default function Home() {
  const [pkg, setPkg] = useState(PRESETS[0].pkg);
  const [version, setVersion] = useState(PRESETS[0].version);
  const [data, setData] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(API ? null : API_MISSING_MESSAGE);
  const [loading, setLoading] = useState(false);

  async function analyse(p: string, v: string) {
    setPkg(p);
    setVersion(v);
    if (!API) {
      setError(API_MISSING_MESSAGE);
      return;
    }
    setLoading(true);
    setError(null);
    setData(null);

    try {
      const res = await fetch(
        `${API}/packages/${encodeURIComponent(p)}/releases/${encodeURIComponent(v)}/breakages?limit=20`
      );
      if (res.status === 404) {
        setError(await errorMessage(res, `BreakRank has no record of ${p}==${v}.`));
        return;
      }
      if (!res.ok) {
        setError(await errorMessage(res, `The API returned an error (${res.status}).`));
        return;
      }
      setData((await res.json()) as Result);
    } catch {
      setError(API_UNREACHABLE_MESSAGE);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-4xl px-4 sm:px-6">
      <section className="pt-12 pb-8 sm:pt-20 sm:pb-10">
        <h1 className="text-display font-semibold text-fg">Breaking changes, ranked.</h1>
        <p className="mt-4 max-w-xl text-lead text-muted">
          BreakRank ranks the breaking changes in a Python library&rsquo;s new release by how likely
          they are to affect real code.
        </p>
      </section>

      <section aria-label="Check a release" className="card p-4 sm:p-5">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            analyse(pkg, version);
          }}
          className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_10rem_auto] sm:items-end"
        >
          <div>
            <label htmlFor="package" className="label mb-1.5">
              Package
            </label>
            <input
              id="package"
              value={pkg}
              onChange={(e) => setPkg(e.target.value)}
              placeholder="package"
              autoComplete="off"
              autoCapitalize="none"
              spellCheck={false}
              className="field font-mono"
            />
          </div>
          <div>
            <label htmlFor="version" className="label mb-1.5">
              Version
            </label>
            <input
              id="version"
              value={version}
              onChange={(e) => setVersion(e.target.value)}
              placeholder="version"
              autoComplete="off"
              autoCapitalize="none"
              spellCheck={false}
              className="field font-mono"
            />
          </div>
          <button type="submit" disabled={loading} className="btn-primary">
            {loading ? "Analysing…" : "Analyse"}
          </button>
        </form>

        <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-4">
          <span className="label mr-1">Try</span>
          {PRESETS.map((p) => (
            <button
              key={`${p.pkg}-${p.version}`}
              type="button"
              onClick={() => analyse(p.pkg, p.version)}
              className="chip"
            >
              {p.pkg} {p.version}
            </button>
          ))}
        </div>
      </section>

      <div className="mt-8">
        {loading && <LoadingState label={`Analysing ${pkg} ${version}…`} />}

        {error && (
          <ErrorState message={error}>
            We return this rather than an empty list, because &ldquo;we don&rsquo;t track this
            package&rdquo; and &ldquo;this package has no breaking changes&rdquo; are different
            answers.
          </ErrorState>
        )}

        {data && (
          <section aria-label={`Results for ${data.package} ${data.version}`}>
            <div className="mb-5 flex flex-wrap items-start justify-between gap-x-6 gap-y-3 border-b border-line pb-5">
              <div>
                <h2 className="text-title font-semibold text-fg">
                  {data.package}{" "}
                  <span className="font-mono text-heading font-normal text-muted">{data.version}</span>
                </h2>
                {data.total > 0 && (
                  <p className="mt-1 text-small text-muted">
                    Showing the top{" "}
                    <span className="font-medium text-fg">{data.breakages.length}</span> of{" "}
                    <span className="font-medium text-fg">{data.total.toLocaleString()}</span>{" "}
                    detected changes
                  </p>
                )}
              </div>
              <div className="flex flex-col items-start gap-1.5 sm:items-end">
                <RankingBadge ranking={data.ranking} />
                {data.model_version && (
                  <span className="font-mono text-micro text-faint">{data.model_version}</span>
                )}
              </div>
            </div>

            {data.breakages.length === 0 && (
              <Note>
                <p className="text-fg">{statusNote(data.analysis_status)}</p>
                <p className="mt-1.5 font-mono text-micro text-faint">
                  analysis_status: {data.analysis_status}
                </p>
              </Note>
            )}

            {data.total > 0 && data.n_imported === 0 && <NoneImportedNote total={data.total} />}

            <BreakageList items={data.breakages} />
          </section>
        )}

        {!data && !error && !loading && (
          <EmptyState>Pick a package above to see its breaking changes, ranked.</EmptyState>
        )}
      </div>

      <HowItWorks />
      <FixerSection />
    </div>
  );
}

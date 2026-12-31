// Shared by the home page and the analyse page. The leading underscore on the
// folder tells Next.js this is not a page of its own.

import type { ReactNode } from "react";
import { InfoIcon } from "./icons";

export type Breakage = {
  symbol: string;
  kind: string;
  sub_target: string;
  score: number | null;
  user_count: number;
  inherited_by: number;
  explanation: string;
  is_private: boolean;
};

const KIND_LABELS: Record<string, string> = {
  OBJECT_REMOVED: "Removed",
  PARAMETER_REMOVED: "Parameter removed",
  PARAMETER_ADDED_REQUIRED: "Required parameter added",
  PARAMETER_CHANGED_REQUIRED: "Parameter now required",
  PARAMETER_CHANGED_DEFAULT: "Default changed",
  PARAMETER_CHANGED_KIND: "Parameter kind changed",
  PARAMETER_MOVED: "Parameters reordered",
  RETURN_CHANGED_TYPE: "Return type changed",
  ATTRIBUTE_CHANGED_TYPE: "Attribute type changed",
  ATTRIBUTE_CHANGED_VALUE: "Value changed",
  CLASS_REMOVED_BASE: "Base class removed",
  OBJECT_CHANGED_KIND: "Kind changed",
};

export const STATUS_NOTES: Record<string, string> = {
  analysed_clean: "We analysed this release and found no breaking changes.",
  analysis_failed: "We tried to analyse this release and could not.",
  no_source: "This release shipped no source code, so it could not be analysed.",
  no_baseline: "This is the oldest release we hold, so there is nothing to compare it against.",
  yanked: "This release was withdrawn by its maintainers.",
  unknown: "We hold this release, but we can't confirm it was compared with the one before it.",
};

export function statusNote(status: string): string {
  return STATUS_NOTES[status] ?? "No changes to show for this release.";
}

function kindLabel(kind: string) {
  return KIND_LABELS[kind] ?? kind.replaceAll("_", " ").toLowerCase();
}

// A neutral note in the results: a status, or a caveat about the numbers.
// Deliberately grey, never green: none of these mean "safe".
export function Note({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div className={`flex gap-3 rounded-xl border border-line bg-surface p-4 ${className}`}>
      <InfoIcon className="mt-1 shrink-0 text-faint" />
      <div className="min-w-0 text-body text-muted">{children}</div>
    </div>
  );
}

// The dotted path, with the module part quieter than the name it ends in.
// A long path may wrap after any dot; the <wbr> adds nothing to copied text.
function SymbolName({ symbol }: { symbol: string }) {
  const cut = symbol.lastIndexOf(".");
  if (cut <= 0) return <span className="text-fg">{symbol}</span>;
  return (
    <>
      <span className="text-muted">
        {symbol
          .slice(0, cut)
          .split(".")
          .map((part, i) => (
            <span key={i}>
              {part}.<wbr />
            </span>
          ))}
      </span>
      <span className="font-medium text-fg">{symbol.slice(cut + 1)}</span>
    </>
  );
}

export function BreakageList({ items }: { items: Breakage[] }) {
  return (
    <ol className="space-y-2">
      {items.map((b, i) => (
        <li
          key={`${b.symbol}-${b.kind}-${b.sub_target}`}
          className="grid grid-cols-[1.75rem_minmax(0,1fr)] gap-x-3 gap-y-2 rounded-xl border border-line
                     bg-surface p-4 transition-colors hover:border-line-strong hover:bg-raised
                     sm:grid-cols-[2rem_minmax(0,1fr)_auto] sm:gap-x-4"
        >
          <div className="pt-0.5 text-right font-mono text-small text-faint tabular-nums">{i + 1}</div>

          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1.5">
              <code className="font-mono text-[0.875rem] leading-snug [overflow-wrap:anywhere]">
                <SymbolName symbol={b.symbol} />
              </code>
              <span className="rounded-md border border-line-strong px-2 py-0.5 text-micro text-muted">
                {kindLabel(b.kind)}
                {b.sub_target && <span className="font-mono text-faint"> · {b.sub_target}</span>}
              </span>
            </div>
            <p className="mt-2 text-small break-words text-muted">{b.explanation}</p>
          </div>

          {/* Under the text on a phone, in its own column from 640px up. */}
          {b.user_count > 0 && (
            <div
              className="col-start-2 flex items-baseline gap-1.5 sm:col-start-3 sm:row-start-1 sm:w-20
                         sm:flex-col sm:items-end sm:gap-0 sm:text-right"
            >
              <span className="font-mono text-small font-medium text-fg tabular-nums sm:text-heading">
                {b.user_count.toLocaleString()}
              </span>
              <span className="text-micro text-faint">
                {b.user_count === 1 ? "package" : "packages"} <span className="sm:block">import this</span>
              </span>
            </div>
          )}
        </li>
      ))}
    </ol>
  );
}

// Shown when a release has changes but none of them is imported by any scanned
// package. Deliberately not called "all clear": the scanner reads import
// statements, so it misses methods called on objects.
export function NoneImportedNote({ total }: { total: number }) {
  return (
    <Note className="mb-4">
      None of these {total.toLocaleString()} {total === 1 ? "change is" : "changes are"} imported by
      any of the ~1,500 packages we scanned. Our scanner reads import statements, so it can miss
      methods called on objects — check method changes yourself.
    </Note>
  );
}

export function RankingBadge({ ranking }: { ranking: string }) {
  if (ranking !== "model") {
    return (
      <span className="rounded-full border border-line-strong px-2.5 py-1 text-micro text-muted">
        ranked by usage (no score)
      </span>
    );
  }
  return (
    <span className="inline-flex flex-col items-start gap-1 text-left sm:items-end sm:text-right">
      <span className="rounded-full border border-accent/30 bg-accent/10 px-2.5 py-1 text-micro text-accent">
        shortest import path first
      </span>
      <span className="text-micro text-faint">
        Changes at one depth are in no particular order.
      </span>
    </span>
  );
}

export function HonestFooter() {
  return (
    <div className="space-y-3 text-small text-faint">
      <p>
        <span className="font-medium text-muted">How is this ordered?</span> BreakRank lists a
        release&apos;s changes by how short their public import path is, shortest first. On
        releases published before 28 July 2026 that rule beats a popularity baseline at every
        evaluation date, by 2.42x to 4.19x; a learned ranker did not beat the rule, so the rule
        ships.
      </p>

      <p>
        The order is a ranking within each release, not a probability that your code breaks. Usage
        counts come from a static scan of ~1,500 downstream packages and count how many of them
        import each symbol. A count of zero means the symbol was not observed in that scan, not that
        nobody uses it — the scanner reads import statements, so it sees module-level symbols far
        better than methods called on objects. Private symbols are excluded.
      </p>
    </div>
  );
}

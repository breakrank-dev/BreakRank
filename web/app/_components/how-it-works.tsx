// The three steps, in the order they happen. Home page only.

import { GRIFFE_URL } from "../_lib/site";

export function HowItWorks() {
  return (
    <section aria-labelledby="how-title" className="mt-16">
      <h2 id="how-title" className="label">
        How it works
      </h2>

      <ol className="mt-4 grid gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-3">
        <li className="bg-surface p-5">
          <p className="font-mono text-micro text-accent">01</p>
          <h3 className="mt-3 text-heading font-medium text-fg">Find</h3>
          <p className="mt-1.5 text-small text-muted">
            <a href={GRIFFE_URL} target="_blank" rel="noreferrer" className="link-inline">
              griffe
            </a>{" "}
            finds every API change between two releases.
          </p>
        </li>
        <li className="bg-surface p-5">
          <p className="font-mono text-micro text-accent">02</p>
          <h3 className="mt-3 text-heading font-medium text-fg">Rank</h3>
          <p className="mt-1.5 text-small text-muted">
            BreakRank ranks them, shortest public import path first.
          </p>
        </li>
        <li className="bg-surface p-5">
          <p className="font-mono text-micro text-accent">03</p>
          <h3 className="mt-3 text-heading font-medium text-fg">Fix</h3>
          <p className="mt-1.5 text-small text-muted">
            <a href="#fix" className="link-inline font-mono">
              breakrank-fix
            </a>{" "}
            finds the affected lines in your project and proposes edits as a diff to review.
          </p>
        </li>
      </ol>
    </section>
  );
}

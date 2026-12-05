// "Fix it on your machine": what the command-line fixer does and how to
// install it. Shown on both pages; other parts of the site link to #fix.

import { FIXER_ENV_NOTE, FIXER_INSTALL, FIXER_USAGE } from "../_lib/fixer";
import { CommandBlock } from "./command-block";

export function FixerSection() {
  return (
    <section id="fix" aria-labelledby="fix-title" className="card mt-16 p-5 sm:p-7">
      <p className="label text-accent">breakrank-fix</p>
      <h2 id="fix-title" className="mt-2 text-title font-semibold text-fg">
        Fix it on your machine
      </h2>
      <p className="mt-3 max-w-2xl text-body text-muted">
        The fixer runs locally and offline. It reads your project without running it, and shows
        every edit as a diff before anything changes;{" "}
        <code className="font-mono text-small text-fg">--apply</code> writes it.
      </p>

      {/* Full width, so the whole install command is on screen without scrolling. */}
      <div className="mt-6 space-y-4">
        <div>
          <p className="label mb-2">Install</p>
          <CommandBlock command={FIXER_INSTALL} what="the install command" />
        </div>
        <div>
          <p className="label mb-2">Then, in your project</p>
          <pre className="rounded-lg border border-dashed border-line px-3.5 py-3 font-mono text-small whitespace-pre-wrap text-muted [overflow-wrap:anywhere]">
            <code>{FIXER_USAGE}</code>
          </pre>
          <p className="mt-2 text-small text-muted">{FIXER_ENV_NOTE}</p>
        </div>
      </div>
    </section>
  );
}

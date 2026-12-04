// The footer every page shares: where to go next, who did the finding, and
// the plain account of what the ranking does and does not mean.

import { API_DOCS_URL, GITHUB_URL, GRIFFE_URL } from "../_lib/site";
import { HonestFooter } from "./breakages";
import { ArrowUpRightIcon, LogoMark } from "./icons";

const linkClass =
  "inline-flex items-center gap-1 text-small text-muted transition-colors hover:text-fg";

export function SiteFooter() {
  return (
    <footer className="mt-20 border-t border-line">
      <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
        <div className="max-w-3xl">
          <HonestFooter />
        </div>

        <div className="mt-8 flex flex-wrap items-center justify-between gap-x-8 gap-y-4 border-t border-line pt-6">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <span className="flex items-center gap-2 text-small font-medium text-fg">
              <LogoMark />
              BreakRank
            </span>
            <span className="text-small text-faint">
              Changes found with{" "}
              <a href={GRIFFE_URL} target="_blank" rel="noreferrer" className="link-inline text-muted">
                griffe
              </a>
            </span>
          </div>

          <nav aria-label="Footer" className="flex items-center gap-6">
            <a href={GITHUB_URL} target="_blank" rel="noreferrer" className={linkClass}>
              GitHub <ArrowUpRightIcon />
            </a>
            <a href={API_DOCS_URL} target="_blank" rel="noreferrer" className={linkClass}>
              API docs <ArrowUpRightIcon />
            </a>
          </nav>
        </div>
      </div>
    </footer>
  );
}

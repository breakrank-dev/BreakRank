"use client";

// The header every page shares. It is a Client Component only so it can read
// the current path and mark the page you are on.

import Link from "next/link";
import { usePathname } from "next/navigation";
import { GITHUB_URL, NAV_LINKS } from "../_lib/site";
import { GitHubIcon, LogoMark } from "./icons";

export function SiteHeader() {
  const pathname = usePathname();

  return (
    <header className="z-40 border-b border-line bg-ink/85 backdrop-blur-md sm:sticky sm:top-0">
      {/* On a phone the two page links drop to a second row under the name. */}
      <div className="mx-auto flex max-w-4xl flex-wrap items-center gap-x-8 px-4 sm:px-6">
        <Link
          href="/"
          className="flex h-14 items-center gap-2.5 text-heading font-semibold tracking-tight text-fg"
        >
          <LogoMark />
          BreakRank
        </Link>

        <nav
          aria-label="Main"
          className="order-last flex w-full gap-6 sm:order-none sm:w-auto"
        >
          {NAV_LINKS.map((link) => {
            const active = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                aria-current={active ? "page" : undefined}
                className={`relative flex h-11 items-center text-small transition-colors sm:h-14 ${
                  active
                    ? "text-fg after:absolute after:inset-x-0 after:-bottom-px after:h-px after:bg-accent"
                    : "text-muted hover:text-fg"
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>

        <a
          href={GITHUB_URL}
          target="_blank"
          rel="noreferrer"
          className="ml-auto inline-flex h-9 items-center gap-2 rounded-lg border border-line px-3 text-small text-muted transition-colors hover:border-line-strong hover:bg-raised hover:text-fg"
        >
          <GitHubIcon />
          GitHub
        </a>
      </div>
    </header>
  );
}

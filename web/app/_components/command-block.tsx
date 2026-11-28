"use client";

// A terminal command with a copy button. Used for the fixer's install line and
// for the per-package fixer commands on /analyse.

import { useEffect, useRef, useState } from "react";
import { CheckIcon, CopyIcon } from "./icons";

type CopyState = "idle" | "copied" | "failed";

async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // The clipboard API needs HTTPS or localhost; fall back for anything else.
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch {
      ok = false;
    }
    area.remove();
    return ok;
  }
}

export function CommandBlock({ command, what }: { command: string; what: string }) {
  const [state, setState] = useState<CopyState>("idle");
  const reset = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (reset.current) clearTimeout(reset.current);
    };
  }, []);

  async function copy() {
    const ok = await copyText(command);
    setState(ok ? "copied" : "failed");
    if (reset.current) clearTimeout(reset.current);
    reset.current = setTimeout(() => setState("idle"), 2000);
  }

  const label = state === "copied" ? "Copied" : state === "failed" ? "Select it" : "Copy";

  return (
    <div className="flex items-stretch overflow-hidden rounded-lg border border-line bg-ink transition-colors hover:border-line-strong">
      {/* Wraps rather than scrolls, so the whole command is always visible. It
          breaks at spaces first, and inside a word only when the word is too long. */}
      <pre className="min-w-0 flex-1 px-3.5 py-3 font-mono text-small whitespace-pre-wrap text-fg [overflow-wrap:anywhere]">
        <span aria-hidden className="text-faint select-none">
          ${" "}
        </span>
        <code>{command}</code>
      </pre>
      <button
        type="button"
        onClick={copy}
        aria-label={`Copy ${what}`}
        className={`flex w-11 shrink-0 cursor-pointer items-center justify-center gap-1.5 border-l border-line text-small transition-colors hover:bg-raised sm:w-24 ${
          state === "copied" ? "text-accent" : "text-muted hover:text-fg"
        }`}
      >
        {state === "copied" ? <CheckIcon /> : <CopyIcon />}
        <span className="hidden sm:inline">{label}</span>
      </button>
      <span role="status" className="sr-only">
        {state === "copied" ? "Copied to clipboard" : state === "failed" ? "Could not copy; select the text instead" : ""}
      </span>
    </div>
  );
}

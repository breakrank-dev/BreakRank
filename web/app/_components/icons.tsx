// Small inline icons. Each is decorative: the text next to it carries the meaning.

type IconProps = { className?: string };

const stroke = {
  width: 16,
  height: 16,
  viewBox: "0 0 16 16",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.5,
  strokeLinecap: "round",
  strokeLinejoin: "round",
  "aria-hidden": true,
} as const;

// The BreakRank mark: three ranked bars, shortest first, the last one broken.
export function LogoMark({ className }: IconProps) {
  return (
    <svg width="22" height="22" viewBox="0 0 32 32" aria-hidden className={className}>
      <rect width="32" height="32" rx="7" fill="var(--color-raised)" />
      <rect x="7" y="8" width="8" height="4" rx="1.5" fill="var(--color-accent)" />
      <rect x="7" y="14" width="14" height="4" rx="1.5" fill="var(--color-fg)" />
      <rect x="7" y="20" width="8" height="4" rx="1.5" fill="var(--color-fg)" opacity="0.55" />
      <rect
        x="17"
        y="21"
        width="8"
        height="4"
        rx="1.5"
        fill="var(--color-fg)"
        opacity="0.55"
        transform="rotate(14 17 23)"
      />
    </svg>
  );
}

export function GitHubIcon({ className }: IconProps) {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden className={className}>
      <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
    </svg>
  );
}

export function CopyIcon({ className }: IconProps) {
  return (
    <svg {...stroke} className={className}>
      <rect x="5.5" y="5.5" width="8" height="8" rx="1.5" />
      <path d="M10.5 5.5v-1a1.5 1.5 0 0 0-1.5-1.5H4A1.5 1.5 0 0 0 2.5 4.5v5A1.5 1.5 0 0 0 4 11h1.5" />
    </svg>
  );
}

export function CheckIcon({ className }: IconProps) {
  return (
    <svg {...stroke} className={className}>
      <path d="m3 8.5 3.2 3.2L13 4.8" />
    </svg>
  );
}

export function AlertIcon({ className }: IconProps) {
  return (
    <svg {...stroke} className={className}>
      <circle cx="8" cy="8" r="6.25" />
      <path d="M8 4.75v3.75M8 11.1v.15" />
    </svg>
  );
}

export function InfoIcon({ className }: IconProps) {
  return (
    <svg {...stroke} className={className}>
      <circle cx="8" cy="8" r="6.25" />
      <path d="M8 7.5v3.75M8 4.75v.15" />
    </svg>
  );
}

export function ArrowUpRightIcon({ className }: IconProps) {
  return (
    <svg {...stroke} width={12} height={12} className={className}>
      <path d="M5 3.5h7.5V11M12.5 3.5 3.5 12.5" />
    </svg>
  );
}

export function Spinner({ className }: IconProps) {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 16 16"
      fill="none"
      aria-hidden
      className={`animate-spin motion-reduce:animate-none ${className ?? ""}`}
    >
      <circle cx="8" cy="8" r="6.25" stroke="currentColor" strokeWidth="1.5" opacity="0.25" />
      <path d="M14.25 8A6.25 6.25 0 0 0 8 1.75" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}

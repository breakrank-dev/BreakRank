// Everything the site says about the command-line fixer, in one place.

// How to install it. Change this line and every page follows.
export const FIXER_INSTALL = 'pipx install "git+https://github.com/breakrank-dev/BreakRank.git"';

// The shape of the command, shown where there is no result to fill it in from.
export const FIXER_USAGE = "breakrank-fix <package> --from <current> --to <latest>";

// Package names and versions that are safe to paste into a shell as they are.
// Anything else (a space, a quote, a semicolon) and we show no command at all
// rather than one that could run something unexpected.
const SAFE_ARG = /^[A-Za-z0-9][A-Za-z0-9._+-]*$/;

// The fixer command for one package of an /analyze result, or null when a
// value is not safe to paste.
export function fixerCommand(pkg: string, current: string, latest: string): string | null {
  if (![pkg, current, latest].every((arg) => SAFE_ARG.test(arg))) return null;
  return `breakrank-fix ${pkg} --from ${current} --to ${latest}`;
}

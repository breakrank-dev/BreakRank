# Security policy

## Reporting a vulnerability

Report vulnerabilities privately through GitHub's private vulnerability
reporting. Open the repository's **Security** tab and choose **Report a
vulnerability**. Do not open a public issue for a security problem.

Include what you found, how to reproduce it and which part of the project
it affects. Reports are acknowledged through the same private channel.

## Scope

In scope:

- the API (`api/`), served at https://breakrank.onrender.com;
- the website (`web/`), served at https://break-rank.vercel.app;
- the GitHub Action (`bot/`);
- the command-line fixer `breakrank-fix` (`fixer/`).

Out of scope: vulnerabilities in third-party packages that BreakRank
analyses, and in the hosting providers themselves.

## How the project limits risk

- The GitHub Action never runs code from the pull request or from the
  package being upgraded. It reads the code as text.
- The Action's workflow triggers on `pull_request`, never on
  `pull_request_target`, and the example workflow skips pull requests from
  forks.
- The pipeline and the fixer read package source statically. Nothing
  downloaded from PyPI is imported or run.
- The fixer writes to files only when `--apply` is given.

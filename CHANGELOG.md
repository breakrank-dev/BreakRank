# Changelog

## 0.2.0 (22 Dec 2026)

- The fixer pins an old default (R2) only when the old default is a value the call relied on, the new default is a plain value too, and the two differ in value.
- If one changed default that a call leaves out cannot be pinned, none is: the call is withheld, with the reason for each parameter.
- Most calls that earlier versions rewrote are now left to you, with the old and the new default listed. On the 86 evaluation runs, 105 calls are rewritten instead of 643 (research notebook, section 41).
- Of those 105 rewrites, 97 were read by hand: 90 change nothing, 7 keep the old behaviour, and none changes the meaning of a call or fails (research notebook, section 41.12).
- Known limit: R2 cannot tell an intended change of a default from one in which the library takes back its own mistake. tqdm 4.68.2 is such a case (its issue 1760), and there the pin keeps the mistaken behaviour. All 7 rewrites that were read as correct are this one pin.
- R1, the exit codes and the data bundle are unchanged.
- The install command and the GitHub Action reference are pinned to `v0.2.0`.

## 0.1.1 (17 Dec 2026)

- The copyright line in the licence names both authors.
- The bot's comment shows the pinned install command for `breakrank-fix`.
- The install command and the GitHub Action reference are pinned to `v0.1.1`.
- Two commit references are fixed in the research notebook.

## 0.1.0 (14 Dec 2026)

- First release, with the fixer as evaluated and the first GitHub Action.

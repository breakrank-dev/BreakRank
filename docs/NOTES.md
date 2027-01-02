# Findings notebook

> Research notebook, kept in date order. It records every experiment,
> result and decision as it happened. For a summary, read
> [docs/design.md](design.md).

Everything BreakRank learned by measuring rather than assuming, with the
numbers that back it. Written for two readers: the authors, when the
write-up is due, and a reviewer asking "how do you know?"

Rule for this file: **no claim without the number that produced it.** If a
line here says something is true, the run that showed it is named.

Last updated 14 Sep 2026. Dataset: **19,121 breakage rows across 415
packages**, top 500 PyPI by download count, 6 releases each.

That row count went **down** from 22,914 and the dataset got better: the
fold in §10.2 removed 13,694 rows that were the same change counted once
per inheriting class, and §10.6 recovered 8 packages a version filter had
been hiding. Neither is a sampling change. Both are described where they
happened.

**Read §1's range table before quoting any single number from this file.**
Several sections still cite one cut date because that is what produced
them; §5.6 measured how far those numbers move when the date moves, and
the answer is: a lot.

**Sections dated before 14 Sep carry superseded figures.** They are kept
because the reasoning in them is still how the conclusion was reached,
and a findings notebook that quietly rewrites its own history is worth
less than one that shows where it was wrong. Where a number has been
replaced, the subsection says so at the top. §1 and §11 are current.

---

## 1. Where the project stands

Three labels now, on the same rows (§9). `label_alias` is the shipped one.

> **FROZEN 16 Sep 2026, tag `dataset-20260916`.** 17,014 rows, 416
> packages, 1,601 version pairs. Every number below and in the public
> write-up cites that tag.
>
> This section was rewritten four times in five days, and **not one of
> those rewrites was caused by a modelling decision.** The six-release
> window is defined relative to *today*, so each re-ingest produced a
> different dataset: the headline lift read 2.48×, 2.59×, 4.82× and
> 2.25× as releases shipped underneath it. `databricks-sdk` alone moved
> the dataset by 1,901 rows overnight.
>
> That is correct behaviour for a live site and impossible for a write-up
> with a fixed date. So the two are now separate: re-ingests keep
> the site current and are never quoted; the write-up cites the frozen tag.
> §15.4 has the reasoning.

| | strict `label` | `label_scoped` | **`label_alias`** |
|---|---|---|---|
| rule | exact path match | exact, or one symbol owns the leaf | exact, or a real export path |
| basis | fact, and incomplete | **a guess** | fact, from griffe's alias graph |
| positive rows | 609 (3.58%) | 1,113 (6.54%) | **1,019 (5.99%)** |
| test positives | 132 | 292 | **278** |
| test positive rate — **the PR-AUC floor** | 0.0313 | 0.0693 | **0.0660** |
| ranker PR-AUC | 0.2262 | 0.2296 | **0.3866** |

### The headline, stated the way it survives scrutiny

**No lift this project quotes is a single number.** §5.6 refits at seven
cut dates and reports the range; §11.2 discards any cut with fewer than
10 rankable version pairs, because precision@10 over four pairs is not a
weak measurement of anything — it is not a measurement.

`label_alias`, against the strongest baseline (popularity), on its own
six usable cuts:

| | value |
|---|---|
| beats popularity | **6 of 7 cut dates** (the seventh too small to measure) |
| median lift | **1.99×** |
| worst cut | **1.45×** |
| best cut | 2.76× |

> The ranker beats the strongest baseline at **every cut date with enough
> rankable pairs to measure one** — six of seven — by a median of
> **1.99×** and never less than **1.45×**.

Say "six of seven, the other two too small to measure", never "6/6". The
excluded cuts are a limitation, not a rounding.

### Why `label_alias` and not one of the others

**On the five cuts all three labels share** — which is the only fair
comparison, and the code now enforces it (§15.1):

| label | lift median | **lift MIN** |
|---|---|---|
| strict `label` | 1.90× | 1.81× |
| `label_scoped` | 1.38× | 1.27× |
| **`label_alias`** | **2.05×** | **1.92×** |

Two numbers, two jobs, and they must not be mixed. **Which label ships**
is decided on shared cuts: 1.92×. **How good the shipped model is** comes
from `label_alias` on its own six cuts: median 1.99×, min 1.45×. That
second set is what `metrics.json` carries.

The comparison had to be fixed before it could be read. Taken over each
label's own cuts, the rule picked the strict `label` — because `label`
was skipped at one cut for having too few rankable pairs and so never
faced the hardest one. A worst case measured over different exams is not
a comparison (§15.1, and the same class of error as §11.2 and §13.2).

The provenance argument agrees with the numbers rather than carrying
them: §9.3 found 220 of scoped's positives have no import statement
behind them.

Single-split reference numbers, frozen cut (2026-07-28):

| | value | vs floor |
|---|---|---|
| floor — test positive rate | 0.0660 | 1.0× |
| semver baseline (the kill-date gate) | 0.0622 | 0.9× |
| best baseline — popularity | 0.1722 | 2.6× |
| ranker PR-AUC | 0.3866 | 5.9× |
| precision@10 | 0.2231 | over 26 rankable pairs — see §5.1 |
| nDCG@20 | 0.6289 | over 18 rankable pairs |

### The score went up. The model did not. (§11.5)

*Figures in this subsection are from the 14 Sep dataset, and stay that
way deliberately: it is a controlled experiment about the FOLD, and both
sides of it saw the same data. Re-running it on the frozen dataset would
answer a different question.*

PR-AUC was 0.3465 on 5 Sep and 0.5137 after the fold, and **that rise was
arithmetic, not skill.** Measured with the cut date held fixed and only
the duplicates differing:

| | before the fold | after |
|---|---|---|
| floor (positive rate) | 0.0112 | 0.0356 |
| PR-AUC | 0.4439 | 0.5137 |
| **lift over popularity** | **4.88×** | **4.82×** |

Lift over popularity is flat. The floor rose 3.18× because 13,694
guaranteed negatives left the dataset, and PR-AUC's floor *is* the
positive rate — so the score rose without the ranker changing.

**Never present the PR-AUC increase as an improvement.** The true
sentence is less flattering and considerably stronger: *the dataset was
30% duplicates, every duplicate was a guaranteed negative, and they were
depressing the measured score of a model that was already this good.*

Ignore vs-floor when comparing the two: it reads 39.6× → 14.4×, which
looks like a collapse and is only a smaller ratio over a bigger floor.
Lift is the one measure comparable across datasets, because the baseline
is refit inside each.

### What the model is actually made of

All 16 features, by gain, on the shipped model (§11.3 explains why the
whole table is printed and not the top eight):

`public_depth` 35.6% · `name_length` 13.4% · `package_rank` 12.2% ·
`package_churn` 10.4% · `module_depth` 7.4% · `kind` 5.1% ·
`release_size` 4.8% · `is_version_string` 3.9% · `has_sub_target` 2.9% ·
`bump` 1.4% · `in_dunder_all` 1.2% · `is_dunder` 1.0% ·
`has_export_path` 0.7% · `is_top_level` 0.1% · **`inherited_by` 0.0%** ·
**`is_private` 0.0%**

Two features at zero gain, and neither is embarrassing once stated:

- **`inherited_by`** (§10.2) is real information the model does not want.
  Passing one test and failing another is an acceptable outcome for a
  feature; pretending otherwise is not. It keeps two jobs and neither is
  "predictor": as a **database column** it belongs next to a finding on
  the site — "this change affects 3,242 inheriting classes" is the kind
  of thing a human reading a diff wants — and as a feature the model
  ignores it is the ablation's **control** (§11.3), which is the only
  reason that table knows what zero looks like. Left in the feature set
  deliberately: LightGBM never splits on it, so it costs nothing, and
  removing it would leave the noise floor resting on a single point.
- **`is_private`** is *redundant*, not irrelevant. Private symbols really
  are near-dead (0.34% positive against 3.26%), but `public_depth` and
  `has_export_path` already carry that at finer resolution. Expect the
  question — the frozen API contract's central rule having zero gain
  looks alarming until you say why.

Kill-date gate (≥20,000 labelled rows AND ranker beats the version-number
baseline on PR-AUC): **cleared 22 days early**, 5 September against a
27 September deadline. The database went live 6 September (§8), so both
halves of the project now talk through Postgres rather than through a
person.

---

## 2. Bugs we found in our own pipeline

These are the ones worth telling. Each cost real data before it was found.

### 2.1 The biased prefix (Day 2)

`breakages.extend(find_breaking_changes(...))` keeps everything the
generator yielded *before* it crashed. numpy's cyclic aliases crash it
partway through an alphabetical walk, so numpy 2.4.6 → 2.5.0 contributed
33 rows running `acos, acosh, all … block` and then nothing.

That is not a sample of numpy. It is the first 3% of the alphabet,
presented as coverage.

**Fix:** build the list first, `found = list(...)`, and discard the whole
version pair if it raises. Missing data is honest; a biased prefix that
looks like coverage is not. The same principle now governs the per-package
timeout — a package that times out is dropped whole, never half-kept,
because half a package means its *oldest* version pairs and `released_at`
is a model feature.

### 2.2 76% of pandas was its own test suite (Day 2)

pandas produced 5,072 rows. 3,813 of them (76%) were `pandas.tests.*`.
Test code is not public API and nobody downstream imports it, so every one
of those rows was a guaranteed negative padding the dataset.

**Fix:** drop symbols containing a `tests` component or a `test_` prefix
at source. pandas: 5,072 → 1,217.

### 2.3 Two runs of the same code produced different data (Day 2)

163 rows, then 165. A transient connection error dropped `packaging 25.0`,
which silently removed the whole 25.0 → 26.0 pair and two real rows.
The analysis is deterministic; the network is not.

**Fix:** `tenacity` retry on sdist downloads. Verified 13 rows × 3 runs
identical afterwards.

### 2.4 matplotlib was filed as "not a Python package"

matplotlib's sdist ships **both** `src/` (C++ extension sources —
`_backend_agg.cpp`, `_macosx.m`, not one `.py` file) and `lib/` (the
actual library). The layout check took `src/` because it existed and was
non-empty, found no Python, and logged a top-30 package as compiled-only.

**Fix:** the test is "contains Python", not "is non-empty". Recovered
matplotlib (277 rows) plus regex, tiktoken, duckdb, shapely, watchfiles,
contourpy, xxhash.

### 2.5 We threw away a package for being called `build`

`"build"` was in the folders-that-are-not-the-library list. pypa's build
tool is *distributed as* `build`, so we discarded it as a build artefact.
The same trap was set for anything published as `tools`, `tasks`, `docs`,
`scripts` or `dist`.

**Fix:** a folder whose name matches the distribution is exempt from the
noise filter. This also made the noise list safe to extend, which is how
`versioneer`, `include`, `pysrc` and `python` were added afterwards.

### 2.6 pytest was counted twice

17 rows in a 1,140-row run were exact duplicates, all pytest. pytest ships
both `pytest` and `_pytest`; we diff both, and griffe follows the aliases
and reports the same underlying change twice under the same `_pytest.*`
path.

Found because the API side's `UNIQUE` constraint would have collapsed them —
that schema caught a bug of ours.

**Fix:** deduplicate on (symbol, kind, sub_target, explanation) at source.

### 2.7 `cannot pickle '_thread.RLock' object`

Appeared six times in one run and three times across earlier runs. Always
on slow runs, always on packages that were fine next time.

A worker is a separate **process**, so when it raises, the exception is
pickled and sent to the parent. tenacity's `RetryError` carries the failed
attempt, which carries the httpx objects, which carry a thread lock. A
package that merely lost its downloads to a slow network died with a
message about locks, and the real cause was never recorded.

Reproduced exactly:

```
old: parent sees TypeError: cannot pickle '_thread.RLock' object
new: parent sees ScanError: Unpicklable: boom
```

**Fix:** flatten every worker exception to type-name plus text before it
crosses the process boundary, and `from None` so the original does not
ride along as `__cause__` and fail the same way.

### 2.8 A timeout that could be swallowed is not a timeout

The per-package alarm raised a normal `Exception`, which the download
loop's `except Exception` caught and logged as one version's failure —
and then the loop carried on with the alarm already spent, so the package
ran unbounded afterwards.

**Fix:** `PackageTimeout(BaseException)`, exactly how `KeyboardInterrupt`
and `SystemExit` solve the same problem.

### 2.9 A bug I introduced while optimising, caught before it shipped

Filtering failed downloads out of the version chain would have left 2.1.0
sitting next to 2.1.2 and diffed them as neighbours — a pair that never
existed, and a direct violation of the consecutive-pairs rule the whole
project rests on. Anything introduced in 2.1.1 would be misattributed.

**Fix:** split releases into unbroken runs and diff each run separately.

### 2.10 The metric that flattered everything

`precision@10` divided by `min(k, len(group))`. Most releases have fewer
than 10 changes, so the "top 10" was the whole release and every ordering
scored identically. A **constant score — no ranking at all — measured
0.5706**, the same as every real baseline.

**Fix:** only score version pairs with a positive **and** more than *k*
changes. On the real data that is 11 pairs at k=10 and 9 at k=20, which is
itself a finding (see §5.1).

---

## 3. What the data is actually like

### 3.1 The distribution name is not the import name

91 of the top 300 PyPI packages have a hyphen, and hyphens are not legal
in Python identifiers. `typing-extensions` → `typing_extensions`,
`pyyaml` → `yaml`, `pillow` → `PIL`, `beautifulsoup4` → `bs4`,
`python-dateutil` → `dateutil`, `attrs` → both `attrs` **and** `attr`.

Guessing the import name from the distribution name loses roughly a third
of the dataset before you start, and the failure is silent. We read the
extracted source tree instead and report what is importable.

### 3.2 griffe alias resolution must be lazy

`attrs/__init__.py` does `from attr import field`. Load `attrs` alone and
that alias points into a module griffe has never seen, so the first
attempt to follow it raises `AliasResolutionError` and the package yields
nothing — silently, as "0 changes".

Loading every top-level module of a distribution into **one**
`GriffeLoader` fixes it. Calling `resolve_aliases()` eagerly does not: it
walks everything, so one unresolvable alias anywhere kills the package.

### 3.3 Removals that do not remove anything

click removed `LazyFile` from its source, but serves it through a module
`__getattr__` deprecation shim. **7 of 13 click "removals" still work at
runtime.** Usage says "depended on", reality says "nothing broke yet".
Label 1, truth 0.

This is the clearest single example of the label being a proxy. A
`was_deprecated_before` feature is the fix and is not built yet.

### 3.4 A security fix inverted semver

jinja2 removed the sandbox's `format_string` in a **patch** release,
3.1.4 → 3.1.5, because it was a sandbox escape (CVE). The version number
promised safety and the release removed a public method.

This is the project's thesis in one example, and it is a real one.

### 3.5 Compiled and stub-only packages are legitimately out of scope

11 of the top 500 produce nothing, for two distinct and defensible reasons:

- **Compiled**: `rpds-py`, `fastuuid`, `ruamel-yaml-clib`, `pycryptodome`,
  `pycryptodomex`, `mmh3`, `orjson`, `uuid-utils`. Rust or C, no Python
  source to diff.
- **Stub-only**: `types-requests`, `types-toml`, `types-certifi`,
  `types-pyyaml`, `types-protobuf`. They ship `.pyi`, no `.py`. Excluding
  them is right for a reason worth stating: **nobody ever writes
  `import types_requests`.** They are consumed by mypy, never at runtime,
  so every row would be a guaranteed negative — the pandas.tests problem
  again.

numpy fails separately with `CyclicAliasError` on all five version pairs.
The dataset is the top 500 **minus numpy**, and we know exactly why.

---

## 4. The labels, and where they are wrong

The label is distant supervision: *does any downstream package import or
reference this exact symbol?* No human labelled anything. Being able to
say precisely where the proxy is wrong is worth more than the model.

### 4.1 36% of positives are version strings

1,369 rows are a version string changing value. They are **16.1%
positive** against an overall rate of 2.65% — six times more likely to be
labelled positive than anything else — and they account for **221 of 611
positives**.

`sqlalchemy.__version__` going 2.0.51 → 2.0.52 is labelled positive
because 17 packages read `__version__`. That is true, and it breaks
precisely nobody: it is supposed to change every release.

Strip them and the real rate is **1.80%**, roughly 390 genuine positives.

Decision: keep them, expose `is_version_string` as a feature, and report
metrics on the full set and the non-version subset. Dropping them would
hide a real property of the data; relabelling them 0 asserts something we
cannot prove.

### 4.2 The exact join misses re-exports, and it misses the best ones

Downstream code writes `from pandas import read_csv`, recorded as
`pandas.read_csv`. griffe reports the change where the function is
defined: `pandas.io.parsers.readers.read_csv`. Same function, two paths,
and `==` says no.

Measured on 23,025 rows: **462 rows are recoverable unambiguously**
(2.65% → 4.66%, the first time the rate has been inside the plan's
expected 3–10% band). What they recover:

```
34 pkgs use pandas.read_csv     changed at pandas.io.parsers.readers.read_csv
29 pkgs use httpx.get           changed at httpx._api.get
28 pkgs use pandas.concat       changed at pandas.core.reshape.concat.concat
25 pkgs use pandas.to_datetime  changed at pandas.core.tools.datetimes.to_datetime
16 pkgs use litellm.completion  changed at litellm.main.completion
```

The naive `(root, leaf)` relaxation is **too loose** and we can show it:
every `google.cloud` client class carries `DEFAULT_MTLS_ENDPOINT`, so
**134 distinct changed symbols share that one leaf** and the rule would
credit all 74 users to each. Those 1,532 rows are left alone.

So the rule is scoped: relax only where exactly one changed symbol in the
package owns the leaf name. Both labels are kept in `labelled.csv`.

The correct fix is the **alias resolver** — griffe already knows
`pandas.read_csv` points at `pandas.io.parsers.readers.read_csv`, so we
can record the real export path at ingest and join on it exactly, no
name guessing. Not built; it needs a re-ingest. The API side's decision 10
anticipates it.

### 4.3 The zero-positive packages are honest

`label_check.py` flagged 16 module roots with 100+ rows and zero
positives, which looked like a broken join. It is not:

| root | changed rows | recoverable |
|---|---|---|
| sglang | 3,468 | 0 |
| databricks | 1,957 | 0 |
| sympy | 951 | 7 |
| docx | 910 | 0 |
| Cython | 818 | 7 |

These libraries churn their internals. sympy really does change 951 things
nobody imports. The join was right and the red flag was a false alarm —
worth recording, because "we checked and it is real" is a stronger claim
than never having asked.

### 4.4 Privacy flags took two corrections

The original rule flagged **any** leading underscore, which lumped
`__version__`-style dunders in with true `_internals`. Measured: all 161
private-flagged positives were dunders, and the true-private list was
empty — which also vindicated the alias resolution.

The API contract then froze the shared rule (any non-dunder `_component`,
with `__all__` membership overriding to public). Private-symbol positive
rate is now **0.26%**, down from 2.63%.

The API side estimated private symbols would be ~40% of rows. Measured with its
own rule: **15.3%**. griffe mostly only reports symbols reachable from the
public tree, so truly private things that vanish never generate a row.

---

## 5. The model

### 5.1 precision@10 rests on eleven version pairs

225 version pairs in test; 56 have a positive; **11 also have more than 10
changes**. One pair moving changes the number by nine points.

PR-AUC is computed over all 5,638 test rows and is trustworthy.
precision@10 and nDCG@20 at this sample size are anecdotes. **Never quote
them without the n.**

### 5.2 Half the baselines cannot rank within a release at all

Every change in one release shares that release's version bump and its
package's download rank. So `semver`, `popularity` and `griffe_all` are
**constant inside a version pair** and are pinned to the no-ranking floor
on the per-pair metrics.

They can tell you an upgrade is risky. They cannot tell you which of its
187 changes to read. That is the gap the product fills, stated as a
property of the problem rather than a claim about our model.

It has a second consequence: **lambdarank only compares items within a
group, so it is architecturally incapable of using those features.** The
`popularity only` ablation fits 1 tree and scores below random — not
because popularity is useless (its baseline scores 0.0884) but because
there is no within-group gradient. The ranker beats the popularity
baseline **without being able to use popularity**.

### 5.3 The ablation: the strict-label model is a path-shape heuristic

| | path shape alone | full model | ratio |
|---|---|---|---|
| strict | 0.1716 | 0.1634 | **105%** |
| scoped | 0.1639 | 0.3465 | **47%** |

> **CORRECTED 9 Sep 2026 — the reading below was wrong, and it was my
> error, not the data's.** The claim was: 105% means the model *is* the
> depth heuristic. Re-running the ablation with a fourth column showed the
> real cause. Under the strict label, on the 9 Sep dataset, EVERY subset
> beats the full model:
>
> | run | PR-AUC | vs full |
> |---|---|---|
> | everything (15 features) | 0.0981 | 1.00 |
> | no path shape | 0.1632 | 1.66 |
> | no reachability | 0.1744 | 1.78 |
> | no popularity | 0.2058 | **2.10** |
> | path shape only | 0.1720 | 1.75 |
> | per-change only | 0.1511 | 1.54 |
>
> A 15-feature model scoring below every 2-, 3- and 7-feature subset of
> itself is not a heuristic in disguise. It is an evaluation too noisy to
> answer the question: 98 test positives, early stopping at 7 trees.
> **The 105% was the same instability, read as a finding.** Nothing in the
> strict-label column supports a claim about which features matter, and
> the original text stands below only so the mistake is on the record.

Three features — `module_depth`, `name_length`, `is_top_level` — give
almost identical absolute PR-AUC under both labels. Under the strict label
that *is* the whole model and the other ten features are net-negative
decoration. Under the scoped label the model reaches twice as far, so the
same three account for under half.

The mechanism proposed at the time: under the strict label the positives
essentially **are** the shallow symbols, because deep paths are exactly
where the exact join fails (§4.2). Repair the re-export misses and depth
stops being sufficient.

**That prediction was testable, and §9.4 tested it. It was wrong** — but
wrong in an interesting direction. Fixing the join did not make depth stop
mattering; it separated *depth* from *reachability*, and reachability was
the thing carrying the signal all along.

### 5.4 The split is unstable, and the stopping rule is the worst of it

Positive rates on the 9 Sep run, `label_alias`:

| slice | rows | positive |
|---|---|---|
| train | 13,850 | 4.25% |
| **validation** | 3,381 | **6.39%** |
| test | 5,683 | 3.48% |

Validation is nearly **twice as dense in positives as test**. Early
stopping judges the model against a slice that does not resemble what it
is scored on, and it halts at 10 trees. Across the nine ablation runs the
tree count ranged from **1 to 120**.

This is no longer "the numbers are noisy". It is: *the stopping rule is
being asked a different question from the one we report on.* Every
percentage in §5.3's correction traces back here.

The fix is not another feature. It is **repeated temporal splits** — cut
at several dates, train and score at each, report the spread — so a
result has to survive more than one arbitrary date to count. That is now
the highest-value open item (§7).

Test being sparser than train makes every reported number pessimistic,
which is the right direction to be wrong in, but it should be said rather
than found.

### 5.5 The three numbers that make PR-AUC readable

PR-AUC's floor is the **positive rate**, not 0.5 the way ROC-AUC's is. The
shipped model is `lambdarank-label_alias`; its test positive rate is
**3.48%** over 5,683 rows. (§5.4's strict-label floor is 1.72% — the two
differ by 2× and are not interchangeable.)

| | value | vs floor |
|---|---|---|
| floor — positive rate | 0.0348 | 1.0× |
| semver baseline | 0.0389 | 1.1× |
| best baseline — popularity | 0.1057 | 3.0× |
| **model** | **0.3301** | **9.5×** |

**3.12× the strongest baseline, 9.5× the floor.** precision@10 is 0.3313
and nDCG@20 is 0.6148 — both up sharply from the scoped label's 0.2238
and 0.4631 — but read §5.1 before quoting either anywhere.

**Quote all three or none.** "PR-AUC 0.35" on its own is unreadable: it is
excellent at this positive rate and mediocre at 30%. Note also that the
baseline being beaten is `popularity`, not `semver` — the kill-date gate
only required beating the version-number baseline, and popularity is the
harder one, because "just sort by download count" is the objection the
project exists to answer.

The first `model_run` row written to Postgres carried no floor, and
recovering the number afterwards meant reloading `features.csv` and
re-deriving the split. `train.py` now writes `positive_rate` into `notes`.

### 5.6 Does it survive a different date? (12 Sep, `ml/model/stability.py`)

§5.4 said one arbitrary cut decides everything. This measures how much.
Seven cut dates across the middle of the release history; at each one the
model **and the baselines** are refitted, so lift is computed inside a
split before anything is summarised. Carrying one cut's baselines across
all seven would compare a moving model against a fixed target.

> **SUPERSEDED 14 Sep — kept as the record of what was measured on 12
> Sep, not as a current figure.** Every number in this subsection comes
> from the 21,336-row dataset, which contained roughly 3,600 inherited
> duplicate rows (§10.2, §10.5) and was missing 8 OpenTelemetry packages
> (§10.6). It also predates the rankable-pairs gate (§11.2), so its
> seven cuts include two that cannot support precision@10 at all.
> Current figures: §1. The comparison *within* this subsection — holdout
> versus cv — remains valid, because both sides saw the same data.

| label | beats popularity | median lift | worst cut | best cut | PR-AUC spread |
|---|---|---|---|---|---|
| strict `label` | 4 / 7 | 1.08× | 0.57× | 1.45× | 0.070 |
| `label_scoped` | 6 / 7 | 1.74× | 0.37× | 2.17× | 0.331 |
| **`label_alias`** | **7 / 7** | 1.82× | **1.48×** | 3.12× | 0.221 |

**Three findings, in order of how much they change what we can say.**

**1. The strict label does not beat popularity.** It reported 1.85× on one
cut; across seven it is 1.08× median and loses outright at three. Every
conclusion drawn from the strict-label column — §5.3's original claim
included — was drawn from a sample of one.

**2. `label_scoped` has a failure mode `label_alias` does not.** They are
0.08× apart on the median, which separates nothing. At the 2026-05-10 cut
scoped scores **0.37×** — three times *worse* than sorting by download
count — with early stopping firing at **1 tree**. Alias's worst cut is
1.48×. A model that is sometimes worse than the dumb baseline cannot be
shipped on the strength of its median, because you cannot tell in advance
which day you are having. **That, not the ablation and not the median, is
why `label_alias` ships.**

**3. The baseline moves too, and nobody was watching it.** Popularity's
own PR-AUC ranges **0.088 – 0.245** across the cuts. At the last two the
test half is down to ~3,200 rows and popularity roughly doubles, so those
splits are not merely noisier — they are a different problem, with a
denser, more concentrated test half. Any single-split lift silently
depends on this.

**Two things this does not fix.** `rankable10` falls to **5 pairs** at the
last cut, so precision@10 there is meaningless whatever it prints (§5.1).
And early stopping still lands anywhere from **1 to 81 trees** — the two
worst splits in the whole table are both 1-tree fits, which is now a
specific, findable cause rather than general noise.

**What the spread is not.** These splits share most of their training data
and overlap heavily in test, so they are not independent draws. The range
is a *sensitivity* — how much the answer moves when the arbitrary choice
moves — not a confidence interval, and must never be written with a `±`.

### 5.7 Fixing the stopping rule (12 Sep, `--stopping cv`)

§5.6 named the mechanism: one validation slice picks the tree count, and
the two worst results in the table were both **1-tree fits**. So stop
letting one slice decide. Four expanding-window folds *inside train* each
propose a count, the **median** wins, and the model is then refitted on
**all** of train with that number fixed — no early stopping at fit time,
because re-deciding it on a slice would reinstate the problem. Every fold
lives inside the training half; test is not involved at any point.

The median is the mechanism, not a detail: one fold collapsing to 1 tree
barely moves a median of four.

> **SUPERSEDED 14 Sep — kept as the record of what was measured on 12
> Sep, not as a current figure.** Every number in this subsection comes
> from the 21,336-row dataset, which contained roughly 3,600 inherited
> duplicate rows (§10.2, §10.5) and was missing 8 OpenTelemetry packages
> (§10.6). It also predates the rankable-pairs gate (§11.2), so its
> seven cuts include two that cannot support precision@10 at all.
> Current figures: §1. The comparison *within* this subsection — holdout
> versus cv — remains valid, because both sides saw the same data.

| | holdout (one slice) | **cv (four folds)** |
|---|---|---|
| strict `label` | 4/7, median 1.08×, worst **0.57×** | 5/7, median 1.96×, worst 0.75× |
| `label_scoped` | 6/7, median 1.74×, worst **0.37×** | **7/7**, median 1.97×, worst **1.58×** |
| `label_alias` | 7/7, median 1.82×, worst 1.48× | **7/7**, median **2.48×**, worst **1.79×** |
| trees chosen | **1 – 81** | **20 – 37** |
| alias PR-AUC spread | 0.221 | **0.129** |

**Every label improved.** That is the tell that this was a bug rather than
a tuning preference: a broken stopping rule was *suppressing* the result,
not inflating it. `label_scoped`'s worst case improved four-fold and its
collapse disappeared entirely.

Two legitimate effects are combined here and both should be stated. The
count no longer depends on one unrepresentative slice — and `fit_fixed`
trains on the whole training half, where the old path threw away a fifth
of it to build a validation set it then used badly.

**Why this changed the shipping decision's basis, not its outcome.**
Before the fix, alias was chosen because scoped had a failure mode. After
it, scoped has no failure mode either, and alias wins on the ordinary
merits instead: better worst case (1.79× vs 1.58×), better median (2.48×
vs 1.97×, a gap wider than the 0.5× this file treats as the readability
threshold), and the **smallest spread of the three**. The label-provenance
argument in §9.3 now agrees with the metrics rather than outvoting them.

**Still open.** The strict label loses to popularity at 2 of 7 dates even
with the fix, so nothing in the strict column is quotable. `rankable10`
still falls to 5–9 pairs at the late cuts (§5.1). And the CV fold count,
the 40% starting boundary and the 20-tree floor are all unexamined
choices — they are stated in `train.py` rather than tuned, which is
honest but not the same as justified.

---

## 6. Operational facts

- **griffe is 96% of the runtime; downloads are 4%.** Inside griffe,
  *parsing* is 66–97% and walking the diff is cheap. Optimising downloads
  bought 6%; parsing each version once instead of twice (a rolling window
  over the version chain) bought **31%, with byte-identical output**.
- **PyPI's speed varies by 6×.** The same 1,500-package usage scan took
  6.0 minutes once and 39.6 minutes another time, same code, more work
  done in the fast run. The `RLock` failures cluster in the slow runs
  (§2.7). The API side needs this for scheduling the nightly job.
- **Full ingest: 500 packages, 6 releases each, ~34 minutes** on an M4
  MacBook Air at `--workers 10`. Two packages hit the 600s timeout
  (transformers, libcst); both recovered at 1200s.
- **`failures.csv` is append-only**, so a retry logs a second row for a
  package that fails twice. The table is an honest history of attempts,
  not a snapshot of current state. Do not put it in a write-up without
  deduplicating.

- **Homebrew deleted the interpreter the venv was built on.** Mid-session,
  `python3` stopped finding pandas. `.venv/bin/python3` was still listed by
  `ls` but would not execute: it is a symlink chain ending at
  `/opt/homebrew/opt/python@3.12/bin/python3.12`, and `brew autoremove` had
  taken `python@3.12` away as an unused dependency after an upgrade to
  3.14.7. A dangling symlink is not executable, so the shell skipped it and
  fell through to Homebrew's Python — which has none of our packages.
  `zsh: no such file or directory` on a file you can see in `ls` is
  reporting the missing *target*, not the link.

  Rebuilt on 3.12 rather than 3.14 deliberately: every number in this file
  was produced on 3.12.14, and moving to 3.14 would drag pandas and numpy
  across major versions. `brew install python@3.12` explicitly (rather than
  as a dependency) is what stops autoremove from doing it again.

---

## 7. Open, and where it goes

0. ~~**Repeated temporal splits**~~ — done, §5.6. It cost the project
   three headline numbers and bought a defensible one. **New top item
   below.**
0b. ~~**Early stopping**~~ — done, §5.7. Every label improved; scoped's
   0.37× collapse became 1.58×. Remaining: the fold count, the 40% start
   boundary and the 20-tree floor are stated, not tuned.
0c. **ORIGINAL TEXT, kept for the record — early stopping.** Trees land anywhere from **1
   to 81** across cuts, and the two worst splits in §5.6 are both 1-tree
   fits: `label_scoped` at 0.37× and the strict label at 0.57×. That is no
   longer "the numbers are noisy" — it is a specific, findable cause with
   two named victims. The validation slice is the newest 20% of train and
   runs ~2× denser in positives than test (§5.4), so the stopping rule is
   judging against a distribution the model is never scored on. Options,
   cheapest first: a minimum tree count; stratifying validation to match
   test's positive rate; or k-fold-style validation *within* the training
   window instead of one tail slice.
1. ~~**Alias resolver**~~ — done, §9. Recovered 392 rows by fact and
   identified 210 heuristic claims with no import statement behind them.
2. **`was_deprecated_before`** (§3.3) — the click shim class.
3. **Version-string handling** (§4.1) — report metrics with and without.
4. ~~**`ml/db.py`**~~ — done, §8.
5. **More test positives** — 98 strict / 198 alias is thin, and only
   16 test pairs are rankable at 10. Same fix as item 0.
6. **PARAMETER_MOVED is 24% of the dataset and 0.6% positive.** Nobody has
   looked at why. Largest unexamined class.
6b. **Drop `module_depth`, `name_length`, `is_top_level`?** The alias
   ablation says removing them *improves* PR-AUC by 12.8% (§9.4). Do NOT
   act on that number: it is measured on test, and choosing features by
   test score is test-set selection — the same class of error as a random
   split. Decide it on validation, confirm once on test.
6c. **The `py_src` class of bad symbol roots** (§9.5). ~210 rows, 1.0%,
   all guaranteed negatives. Two-line fix in `_is_noise` plus a deeper
   sdist descent in `download.py`; needs a re-ingest, so batch it.
7. **Quiet releases are not recorded** (§8.3). A release we analysed and
   found clean leaves no row anywhere, so it is indistinguishable from one
   we never looked at — the exact distinction decision 1 exists to keep.
   Fix is a PyPI re-fetch into `data/releases.csv`, ~2 min for 410
   packages. Blocked on what the API wants those rows to say.
8. **Wheel-only releases are an unmeasured off-by-one** (§8.2). Rare, but
   it is the only remaining way `via_version` can name the wrong release.
9. **Yanked releases are free human labels.** A maintainer yanking a
   release is a person saying "this one shipped something bad" — an
   independent signal, not distant supervision. `charset-normalizer 3.4.8`
   is one. May be too rare to use; nobody has counted.

---

## 8. The database

Loaded 6 Sep 2026. 500 packages, 2,061 releases, 23,024 breakages, 39,154
usage rows, 23,024 predictions, one `model_run`.

### 8.1 The loader's counts measure different things

`breakage 23,024 sent, 23,030 in table` is not an error. "Sent" is what we
built from `changes.csv`; "in table" is a `SELECT count` over the whole
table. The six-row difference was **pre-existing fixture data** — the API side's
`model_run v0-fake` slice, honestly named, covering a private symbol and a
shared symbol path with two `sub_target`s so the API could be built before
the pipeline produced anything. `scripts/db_extras.py` identifies them and
proposes the deletion without running it.

`package 500` against a dry run predicting 410 was **my preview being
wrong**, not the writer. The writer loads every package in `packages.csv`
including the 90 that broke nothing, because the package table's job is to
record that we looked; the dry run counted distinct packages in
`changes.csv`. A preview that does not predict the thing it previews is
the same class of bug as the chain renderer in §8.2. Fixed.

**Model versions sort as text.** `'v0-fake' > 'lambdarank-label_scoped'`,
so `ORDER BY version DESC` picks the fixture over the real run. Future runs
get dated versions; this one cannot be renamed because 23,024 predictions
carry it as a foreign key.

### 8.2 The pairs really are consecutive

`scripts/verify_pairs.py`, written to answer the API side before loading. Every
pair moves forward in PEP 440 order; no pair skips a release another pair
covers. `boto3 1.43.84 -> 1.43.85 -> ... -> 1.43.89` — six consecutive
patch releases, each diffed.

The counts close on themselves: **1,580 pairs + 481 unbroken runs = 2,061
releases**, and **481 runs = 410 packages + 71 chain breaks**. Two scripts,
separate code paths, same 2,061.

A version can be missing from a chain for **three** reasons, not two:

1. **Never listed** — no non-yanked sdist. Leaves *no gap*; the chain steps
   over it silently. Two sub-cases: **yanked** (correct to skip — nobody
   upgraded through it; `charset-normalizer 3.4.8` shipped both wheel and
   sdist and yanked the lot) and **wheel-only** (griffe has no source, so a
   break introduced there is attributed to the next release that did ship
   source — a real off-by-one, frequency unmeasured).
2. **Listed, download failed** — leaves a gap. The chain is split so
   2.1.0 is never diffed against 2.1.2. In `failures.csv`.
3. **Listed, diffed, found nothing** — leaves a gap. Not in `failures.csv`.

The first version of the chain renderer printed each pair's *end* version
and assumed the next pair *started* there, drawing
`typing-extensions 4.13.2 -> 4.14.0 -> 4.16.0` as unbroken while flagging
the same package as broken two sections below. **A diagram that hides the
thing it exists to prove is worse than no diagram**, and this one was about
to be sent as evidence.

### 8.3 What the database cannot yet say

`changes.csv` holds only pairs that produced a change, so `release` has
2,061 rows — every release that *broke something*, plus its neighbours.
A release analysed and found clean is absent. Decision 1 wants
"analysed, found nothing" to be distinguishable from "never analysed", and
with the three cases above it is really a **three-way** distinction:
analysed-and-clean, analysis-failed, and no-source-to-analyse. If that is a
boolean in the schema it wants to be an enum. Open, §7.7.

---

## 9. The alias resolver (Day 6)

`ml/ingest/api_extract.py` — `alias_hops`, `resolve_alias_chains`,
`export_index`, `user_paths`; new `export_paths` column in `changes.csv`.

The re-export gap (§4.2) was patched with a heuristic: relax the join
where exactly one changed symbol in the package owns the leaf name. That
guess is usually right and has no way to know when it is wrong. griffe
already holds the answer — `from .api import get` is in the source — so
Day 6 replaced the guess with the fact.

### 9.1 Three things the fixture caught before the pipeline ran

Built on a hand-made package and on requests/attrs/click, deliberately
before touching the real ingest.

**`alias.target_path` needs no resolution.** It is a plain string built
from the import statement. Reading it never makes griffe go and find the
target, so none of §3.2's AliasResolutionError machinery can fire. That
is the only reason this is cheap enough to run on every version —
measured at **0.7% of parse time** on requests.

**One hop is not enough, and it fails silently.** Aliases chain:

```
fakepkg.read_csv     -> fakepkg.io.read_csv           still an alias
fakepkg.io.read_csv  -> fakepkg.io.parsers.read_csv   the real function
```

which is exactly pandas. A one-hop map joins against a middle path griffe
never reports and **does nothing at all** — no error, no crash. The
obvious implementation would have looked like "the alias idea doesn't
work". Cycles are real too (`a` imports from `b`, `b` from `a`), so the
closure needs a guard; numpy's cyclic aliases already truncate griffe's
own diff walker.

**The alias is rarely on the thing that changed.** griffe reports
`pandas.io.formats.style.Styler.where`; the re-export is on `Styler`. So
each prefix is checked and the remainder carried across —
`fakepkg.io.parsers.Frame.append` becomes `fakepkg.Frame.append`. Without
this, methods on re-exported classes are all missed, and classes are
where the methods are.

### 9.2 The 55% that was noise

First run of the new column: 55% of rows gained a user-facing path. Then:

```
packaging.utils.BuildTag  ->  packaging.metadata.utils.BuildTag
```

Backwards. `import` creates aliases in **both directions** and griffe
records both identically:

| source | alias | names | direction |
|---|---|---|---|
| `requests/__init__.py`: `from .api import get` | `requests.get` | `requests.api.get` | **shorter** — real |
| `packaging/metadata.py`: `from . import utils` | `packaging.metadata.utils` | `packaging.utils` | longer — noise |

A real re-export makes a name **shorter**. Filtering on that, plus keeping
equal depth when the root differs (`attrs.*` vs `attr.*` is a genuine
second name):

| package | before | after | truth |
|---|---|---|---|
| packaging | 55% | **0%** | 0% — it has no shorter names |
| click | 89% | 56% | four junk paths per row removed |
| attrs | 100% | 100% | was right all along |

**The most valuable line is the one that went to zero.**
`packaging.utils.BuildTag` really is the only way to import it, and a
measurement saying otherwise is inventing coverage.

Final: **12,442 rows (54.3%) have at least one shorter public name**,
mean 1.69 paths each. Highest: `databricks-sdk` 99.6% of 1,956 rows — a
generated SDK that re-exports everything. Lowest: `pygments` **0.0% of
237 rows**, which is the check that makes the rest trustworthy.

### 9.3 What the heuristic was getting wrong — 210 rows

| | rows |
|---|---|
| exact join | 611 |
| scoped recovers over exact | 463 |
| alias recovers over exact | 392 |
| **both agree** | **253** |
| **scoped claims, no import statement exists** | **210** |
| alias finds, heuristic was too cautious | 139 |

**Just under half of what the shipping label claimed beyond the exact
join has nothing in any package's source to support it.** That is the API side's
decision-10 concern, answered with a number instead of an opinion. The
ratio held at 45–46% before and after `transformers` (1,578 rows) was
added, so it is a property of the heuristic, not of the sample.

The mechanism, in one row:

```
yaml.representer.BaseRepresenter.add_representer   leaf used by 7 pkgs
```

`add_representer` genuinely is used by seven packages — as
**`yaml.add_representer`**, the module-level function. The changed symbol
is the classmethod on `BaseRepresenter`, a different object sharing a
name. The leaf heuristic cannot tell them apart. The alias graph can,
because no import statement connects the two.

### 9.4 Reachability, not depth

`ablate.py` now separates two things that were tangled:

- **path shape** — `module_depth`, `name_length`, `is_top_level`: where a
  symbol is DEFINED.
- **reachability** — `public_depth`, `has_export_path`: how short the name
  anyone can import it by is.

Under `label_alias`, every entry points the same way:

| run | PR-AUC | vs full |
|---|---|---|
| everything | 0.3301 | 1.00 |
| no reachability | 0.2057 | **0.62** |
| no path shape | 0.3725 | 1.13 |
| no popularity | 0.3322 | 1.01 |
| reachability only (2 features) | 0.3079 | **0.93** |
| path shape only (3 features) | 0.2094 | 0.63 |
| popularity only | 0.0482 | 0.15 |

Removing reachability costs **37.7%**. Removing definition-path shape
*gains* 12.8%. Popularity is neutral, consistent with §5.2.

So the answer to §5.3's question is: **the depth effect was never the
story — reachability is.** The model has learned "how short is the name a
user can import this by", not "how deep is it buried", and the two were
inseparable until the alias graph pulled them apart.

**The circularity, stated rather than buried.** The usage index records
paths as downstream code writes them, and downstream code writes short
ones. So a symbol with a short public name has both more ways to match
and matches on the kind of path the index is dense in. This is
simultaneously a real property of the ecosystem and a property of how the
label is built. Keeping the two feature groups separate is what makes it
arguable with numbers. It is not resolved.

### 9.5 A data-quality bug found on the way

3.0% of rows have a symbol root that does not resemble the package name.
Most are legitimate — `scikit-learn` → `sklearn` (294 rows), `protobuf` →
`google`, `pymongo` → `bson`. About **210 rows (1.0%) are not**:

```
tokenizers -> py_src (129)     ruff, ast-serialize -> crates (25)
cryptography -> _cffi_src (15) grpcio-* -> grpc_version (17)
dill, multiprocess -> version (10)   cython -> runtests (4)
```

`py_src.tokenizers.models.BPE.from_file` is importable by nobody; the
real path is `tokenizers.models.BPE.from_file`. Every such row is a
**guaranteed negative** no matter how used the function is.

Two causes. `_is_noise()` tests the **raw** lowercased stem against a set
containing **normalised** entries — so `py_src` sails past a filter that
literally contains `pysrc`, and the set's own `third_party` entry can
never match either. And stray top-level scripts (`version.py`,
`runtests.py`, `make_cffi.py`) are accepted by the single-file-module
branch; the fix there is that a top-level script should only count when
no package directory sits beside it, which is what keeps `six.py` working
without also admitting `runtests.py`.

Not fixed on the day, deliberately: filtering `py_src` without also
fixing the sdist descent in `download.py` would turn tokenizers into a
`NoPythonModule` failure — losing 129 rows and gaining nothing. It is 1%
of the negative class and needs a re-ingest, so it waits for a batch
(§7.6c).

### 9.6 Why the row count moved, and how we knew

The re-ingest produced 21,336 rows against the previous 23,025.
`scripts/compare_runs.py` exists to decide whether that is PyPI moving or
our own code, and the decisive test is: **for version pairs present in
both runs, do the row counts agree?**

1,540 shared pairs, 4 disagreed — all `tokenizers`, net −19 rows, three
of them **exactly halved**. Not duplicate rows (24 rows, 24 distinct
keys) but the same 12 changes recorded twice under two different wrong
roots, `bindings.*` and `py_src.*`; `--restart` cleared the stale sdists
and one copy went away. So the drop was a fix, and the rest was the
release window shifting.

The remaining gap was 8 packages that failed this run and had succeeded
before — `transformers` alone was 1,270 rows. **`done.txt` records
failures as done**, so a plain re-run does nothing; the failed packages
have to be removed from the ledger first. After that: **22,914 rows
across 406 packages**, parity with the old dataset while carrying the new
column.

---

## 10. The sdist layout fix, and what it uncovered (Day 8)

### 10.1 `py_src` — three bugs in one filter

`NOT_THE_LIBRARY` is a list of directory names that are never the
package: `tests`, `docs`, `examples`, `bindings`, `crates`. `tokenizers`
ships its Python under `bindings/python/py_src/tokenizers/`, and the
filter contained `pysrc` — so `py_src` sailed straight past it and the
extractor produced symbols like
`bindings.python.py_src.tokenizers.models.BPE.from_file`. Nobody can
import that. 87 such rows were in the database (NOTES §9.5).

Three separate fixes, and only the second is the one people guess:

1. **Normalise before comparing.** `re.sub(r"[-_.]", "", name).lower()`
   on both sides, so `py_src`, `py-src` and `pysrc` are one name.
2. **Descend when the top level is empty.** Some sdists nest the package
   two or three directories down. `resolve_layout` now walks down —
   **but only when the top level has nothing importable at all**, never
   merely because the directory name does not match the distribution
   name. `protobuf` is the case that rule protects: it ships
   `google/protobuf/`, and a rule that descended on a name mismatch
   would have thrown away the real package to go hunting for a directory
   called `protobuf`.
3. **Setup scripts lose to real packages.** When a directory holds both
   a real package and loose scripts, the scripts are only kept if their
   name matches the distribution.

12/12 regression checks passed, and `compare_runs.py` section 3 —
the section that exists to tell "our code changed the diff" from "PyPI
moved" — showed 24 shared pairs differing by a net **−40 rows**, every
one of them a junk root going away: `crates`, `runtests`, `grpc_version`,
`make_cffi`, `version`. The fix removed exactly what it was meant to.

### 10.2 Then one version pair produced 30% of the dataset

The re-ingest came out at **32,405 rows**, up from 22,914. Section 3 had
already exonerated the code, so the growth sat on new pairs — and almost
all of it on one:

```
transformers 5.16.1 -> 5.17.0     9,863 rows
```

9,827 under `transformers.models`, 9,797 `OBJECT_REMOVED`, 487 of 509
model subpackages implicated, 9,780 at exactly depth 5.

**Two hypotheses, both killed by measurement before anything was
changed.** Models deleted wholesale? No: 509 → 516 subpackages, net +7,
zero removed. A half-failed load on the new side? No: 2,636 vs 2,680
modules materialised against 2,637/2,681 `.py` files on disk, 74,390 vs
75,638 members — the new side has *more*. I then guessed an import
sweep, having seen griffe count `torch`, `nn` and `Callable` as members
of `modeling_roberta`, and asked for the leaf names expecting
`Optional`, `Union`, `dataclass`.

The leaf names said something else. **Eleven distinct names in 9,781
rows:**

```
invert_attention_mask                         3,243
create_extended_attention_mask_for_decoder    3,243
get_extended_attention_mask                   3,243
rot_pos_emb                                      28
fast_pos_embed_interpolate                       12
...six more, single digits
```

3 × 3,243 = **9,729 of 9,781 rows are three methods.** They are
`ModuleUtilsMixin` methods. transformers 5.17.0 removed them from that
mixin, and 3,242 model classes inherit it.

### 10.3 Why griffe reports it 3,243 times

Not a bug, and not ours. Read at the source
(`griffe/_internal/diff.py:623`):

```python
for name, old_member in old_obj.all_members.items():
```

and `all_members`, for a class, is
`{**self.inherited_members, **self.members}`. So every method a subclass
inherits is diffed as if the subclass declared it. Reproduced in a
10-line fixture — one mixin, one removed method, ten subclasses:

```
rows produced: 11
   pkg.base.Mixin.gone      Function  declared
   pkg.models.m0.M0.gone    Alias     target_path=pkg.base.Mixin.gone
   ... one per subclass
```

The defining row is a `Function`; every repeat is an `Alias` whose
`target_path` names the definition and whose own `.path` has been
re-parented onto the subclass. That `target_path` is a plain string
filled in at parse time — the same property the alias resolver leans on
(§9.1), so reading it resolves nothing and cannot raise.

### 10.4 What we did about it

Every one of those 9,729 rows is **true**. None of them is a separate
event. Left alone they would have been 30% of the training data, all
with near-identical features, all labelled 0 — one library's refactor
setting the positive rate for the entire dataset, and the site showing
one removal 3,243 times.

`fold_inherited()` collapses them onto the defining class and keeps the
count as a new column, **`inherited_by`**. Folding at extract time, not
in `labels.py`, is deliberate: a fold at label time would leave the raw
rows in `changes.csv` and in the database, so the product would still be
wrong even if the model was not.

The count is not bookkeeping. A method 3,242 classes inherit is a
different kind of break from one on a leaf class, and `inherited_by`
gives the ranker that in one number instead of 3,242 duplicate rows. It
goes into the feature set on its own ablation group (`BLAST_RADIUS`) so
it has to earn its place rather than be assumed useful.

**The guard matters more than the fold.** griffe skips private members,
so if the base class is private no row for the definition exists, and
folding onto it would silently delete a real public breakage — a public
subclass of a private mixin is exactly the case where the subclass's
name is the one users wrote. In that case the fold keeps the shallowest
inheriting path as a stand-in instead. Tie-broken on the path string,
not on iteration order: `breakage` is keyed on `symbol_path`, and a
stand-in that changed between runs would write a second row instead of
upserting the first.

`scripts/test_inherited.py` covers all three cases plus the stability
property. No network, no sdists, under a second — run it before every
ingest.

### 10.5 What this costs, and what it does not

> **CORRECTED 14 Sep.** The paragraph below claimed the Day 7 stability
> result "was never contaminated by this". **That was wrong**, and the
> measurement that disproved it is in this same section.
>
> The fold collapsed **13,694** repeats in total. transformers accounts
> for roughly 10,100 of them. The other **~3,600 were in python-docx,
> sympy, cython, pandas, matplotlib, mpmath, xlsxwriter and pyasn1** —
> every one of which was in the Day 6 dataset the Day 7 numbers came
> from. So **roughly 17% of that dataset was inherited duplicates.**
>
> transformers was the loud case, not the only one, and the claim was
> made after checking only the loud one. Duplicate rows inside a
> lambdarank group change the group structure the ranker optimises, so
> the Day 7 figures were not wrong so much as **unverified**. They have
> since been recomputed (§1): the result survived — `label_alias` still
> beats popularity at every measurable cut — but "it survived" is a
> finding, and "it was never at risk" was an assumption wearing a
> finding's clothes.
>
> The original text is kept below. The error worth remembering is not
> the number; it is checking the one package that was obviously
> implicated and generalising from it.

The transformers pair should fall from 9,863 rows to roughly 140. Every
other package with a base class and many subclasses shrinks too, by an
amount nobody has measured yet — that is the number the next run
produces, and `compare_runs.py` section 3 will light up with differences
this time, correctly, because the code genuinely did change the diff.

Two things this does **not** invalidate. The Day 7 stability result
(`label_alias` beating popularity at 7/7 cut dates, median lift 2.48×,
worst 1.79×) was computed on the 21,336-row dataset, before transformers
re-entered — so it was never contaminated by this. And the fold removes
only rows that were duplicates of a row we keep. But the positive rate
**will** move once 9,729 guaranteed negatives leave, and PR-AUC's floor
is the positive rate — so every number in §1 and §5 has to be recomputed
before it is quoted again, and the public write-up stays frozen until
then.

**What actually happened, measured:** 32,405 rows → **19,121**. The
transformers pair went 9,863 → **107**. Across 1,558 shared version
pairs, 63 changed and **every one of them fell** — zero pairs gained a
row, which is the property the fold had to have and now demonstrably
does.

### 10.6 The pre-release filter was hiding eight packages

`list_releases` skipped any version `packaging` calls a pre-release. That
rule is right almost everywhere — nobody upgrades to `2.0.0rc1`, so
diffing it would describe a change no user ever had.

`Version("0.65b0").is_prerelease` is `True`. OpenTelemetry's
instrumentation line has shipped `0.NNbM` for years and has never left
beta: **that suffix is their release.** The pipeline discarded every
version they have ever published, reported `TooFewReleases`, and moved
on. Eight packages, ranks 79 to 386, all publishing real non-yanked
sdists on every release.

The fix is a fallback, not a relaxation: take stable releases when a
package has two or more, and only then widen to include pre-releases.
A package with real releases never sees its rc builds; a package that
only ships betas stops being invisible. `is_prerelease` rides along on
every row so the fallback is visible in the data instead of inferred
from it. Dev releases (`1.2.3.dev4`) are excluded in **both** passes —
and that needs its own check, because `is_devrelease` implies
`is_prerelease`, so a single flag would have let dev builds in.

Verified on three packages before any re-ingest: `opentelemetry-util-http`
6 releases all flagged pre-release (the fix firing), `requests` 6 releases
0 flagged (the guard holding), `torch` still 0 (the fallback not papering
over a real absence).

### 10.7 What the 25 failures actually are

The question that prompted this: *transformers was excluded by a timeout —
could that be happening to others?* The answer is no as asked, and yes as
meant.

Not as asked: failures are **not** concentrated among big packages.
Median download rank of a failed package is 308 against 250 for the set;
3 in the top 100, 3 in the bottom 100.

As meant: the failure table's reasons had not earned their trust. Of the
three failures ever investigated, **two were misclassified**. transformers
was recorded as a 600s timeout and then finished in 3.1 minutes on retry —
the binding constraint was memory contention across ten parallel workers
loading 2,680-module trees, not elapsed time. `sniffio` was recorded as a
griffe `RuntimeError` and ran clean on re-run.

| | n | verdict |
|---|---|---|
| `types-*` stubs, C/Rust extensions | 8 | correct — `.pyi` or no Python at all |
| wheel-only (torch, triton, onnxruntime, playwright, psycopg-binary) | 5 | correct — griffe needs source |
| opentelemetry pre-release filter | 8 | **bug, fixed §10.6** |
| griffe cyclic-alias crash (numpy, multiprocess) | 2 | real, known |
| transformers, sniffio | 2 | misclassified, both recovered |

13 of 25 are real limits of the method and belong in the write-up as
such. The other 12 were recoverable and have been recovered. **A
distribution that ships no sdist cannot be analysed by reading source** —
that is a boundary, not a defect, and it is better stated than
discovered.

---

## 11. Measuring the measurements (Day 9)

Four bugs found on 14 Sep, none in the model, all in the things used to
judge it. A wrong model is a bad afternoon; a wrong instrument is every
number in the file.

### 11.1 The ablation was varying two things at once

Each ablation row chose its own tree count by early stopping, and the
counts came back **4, 10, 11, 27, 40, 47, 53, 59** — a fifteen-fold
range. "Removing blast radius costs 25% of PR-AUC" was then
indistinguishable from "that row happened to stop at 4 trees".

It was also still using the **holdout** stopping rule that §5.7 replaced
everywhere else, on a validation slice 2.1× denser in positives than
test.

Now every row is fitted on all of train at one CV-chosen count. The check
that it worked: the `everything` row went from 0.4365 to **0.5137**, the
shipped model's exact score. An ablation whose baseline disagrees with
the model it is ablating was never comparing anything.

### 11.2 A decision rule that flipped on 0.26% of the data

`lift_MIN` picked `label_alias` on 12 Sep and `label_scoped` on 14 Sep.
Between those runs: **50 rows added, out of 19,121.**

Both worst cases came from the `q=0.85` cut, which had **4 rankable
version pairs**. A pair is rankable at 10 only if it has more than ten
changes and at least one positive; precision@10 over four such pairs is
not a weak measurement, it is not a measurement. `MIN_TEST_POSITIVES`
already conceded that tiny cuts are invalid — it gated on the wrong
quantity.

`MIN_RANKABLE_PAIRS = 10`, checked before fitting:

| `lift_MIN` | with the 4-pair cut | without it |
|---|---|---|
| 12 Sep dataset | alias 1.94 wins | **alias 2.19 wins** |
| 14 Sep dataset | scoped 1.92 wins | **alias 2.32 wins** |

The ungated rule reverses; the gated one does not. Cut dates are
**quantiles**, so adding any rows moves all seven — two runs are not
comparable cut-by-cut, and a rule resting on the smallest cut inherits
all of that movement.

**This rule was added after seeing that it mattered, and that has to be
said out loud** — it is the same family of error as choosing features on
test PR-AUC (§5.4). Two things defend it. The justification never
references which label wins: four pairs cannot support a top-10 metric
whoever is being scored. And it is checkable against data collected
before the rule existed — the table above is exactly that check. It is
still a post-hoc choice and the answer to a reviewer is "yes, and here is why it
is not outcome-driven", not a denial.

The cost is honest: five or six usable cuts instead of seven. Say **"six
of seven, the other two too small to measure"**, never "6/6" alone.

### 11.3 An ablation table with no idea what zero looks like

`inherited_by` has **exactly zero gain** — the model was offered it and
never split on it. Dropping it moved PR-AUC by **12.6%**, because
removing a column changes LightGBM's binning and column sampling and the
fit moves whether or not the feature was used.

Meanwhile "removing path shape costs 10.4%" was being read as a result.
It is smaller than what happens when nothing is really removed.

So the ablation now fits the full model, asks which features it never
split on, and drops each as a **control** — discovered, never hardcoded,
since which features go unused changes with the label and the data. Their
cost is the noise floor, and every effect at or below it prints as
nothing.

```
NOISE FLOOR  12.6%
  path shape     10.4%   BELOW THE FLOOR — read as nothing
  reachability   26.7%   2.1x the floor
  path+reach     44.0%   3.5x the floor
  popularity     17.2%   1.4x the floor
  CONTROL  inherited_by  +12.6%
  CONTROL  is_private     +5.0%
```

**The floor is itself uncertain.** Two controls gave 5.0% and 12.6% — a
2.5× range on a two-point estimate. `max()` is the conservative choice,
but path shape at 10.4% lies *inside* that range: above one control,
below the other. The defensible sentence is **"path shape cannot be
distinguished from noise"**, not "path shape is nothing". The proper fix
is standard and not yet done: add several columns of pure random noise as
features and ablate each, giving a floor with a distribution rather than
two points.

What survives the floor: **reachability at 2.1× and path+reach at 3.5×.**
That is the finding. §5.3 was reaching for it and got there with a wrong
number ("105%"); this is the same conclusion with an instrument that
knows its own resolution.

### 11.4 The gain table was truncated, and it read as a claim

`imp.head(8)` on a 16-feature model. `inherited_by` was absent from the
printed table, which reads as "the model ignores it" — flatly
contradicting an ablation saying its removal cost PR-AUC. The
contradiction was in the *printing*.

All 16 print now, with shares, and any feature at zero gain is named
explicitly. A feature the model declined is the interesting case, not the
boring one, and it is exactly what `head(8)` hides once the feature set
passes eight.

### 11.5 Did the model improve, or did the data get honest?

The API side asked this on 15 Sep, and it is the right question: PR-AUC moved in
the same step that removed 13,694 rows, which is exactly the shape of a
number nobody should take at face value.

`scripts/fold_effect.py` answers it by holding everything still except
the duplicates — same label, same features, same CV stopping rule, and
**the same cut date**. That last part is the one that is easy to get
wrong: the normal split cuts at a *quantile of the rows*, so 32,405 rows
and 19,121 rows would cut at different dates and be scored on different
test halves. That comparison would measure the split as much as the fold.

```
                        before       after
  rows                  32,405      19,121
  floor                 0.0112      0.0356
  PR-AUC                0.4439      0.5137
  vs floor               39.6x       14.4x
  lift over popularity   4.88x       4.82x
  trees (CV median)         72          25
```

**Lift is flat. The model did not improve.** Two of those rows are traps
and both were nearly quoted:

- **PR-AUC rose 16%** — because the floor rose 3.18×. Removing guaranteed
  negatives raises the score with no change in skill.
- **vs-floor fell 39.6× → 14.4%** — and this is *not* a regression. A
  smaller floor mechanically inflates the ratio, the same way the method
  subset's 25.2× is not evidence the model prefers methods. Neither raw
  PR-AUC nor vs-floor is comparable across datasets with different
  positive rates. Lift over popularity is, because the baseline is refit
  inside each dataset and the floor cancels.

#### The line that ties this to §11.6

```
  test rows       15,182 -> 4,778
  test positives     170 ->   170
```

**10,404 test rows removed, not one of them a positive.** Every folded
row was a negative — which is precisely what the label's method
blindness predicts. One mechanism produces both findings:

> griffe reports a base-class change once per subclass → those rows are
> all methods → an import-based label cannot see methods → all 13,694
> are guaranteed negatives → the positive rate is dragged to 1.12% →
> PR-AUC reads lower than the model deserves.

The CV also chose **72 trees** on the amplified data against 25 now: a
model three times larger, to fit a dataset that was a third duplicates.

Caveat that applies to the whole subsection: the two runs share most of
their training data. This is a sensitivity check, not a significance
test. There is no p-value here and there should not be one.

### 11.6 The label cannot see methods, and that is 65% of the data

This started as the API side's question — *why does `inherited_by` have literally
zero gain, when a change hitting 3,242 classes is intuitively
high-impact?* — and the answer turned out to be much larger than the
feature.

```
  inherited_by = 0    18,604 rows    5.22% positive
  inherited_by > 0       517 rows    0.00% positive
```

Not "low". **Zero.** Against a 5.22% base rate you would expect about 27;
the odds of none by chance are around 10⁻¹². So it is structural, and the
structure is this:

```
  method on a class   12,373 rows    1.12% positive
  module-level         6,748 rows   12.34% positive
```

**Eleven times.** The usage index is built from **import statements**.
People write `from pandas import read_csv`. Nobody writes
`from pandas import DataFrame.append` — they call it on an object. So the
scanner sees module-level symbols and is close to blind to methods.

That 1.12% is not a fact about methods. `DataFrame.append` being removed
broke thousands of codebases. **It is a fact about what we can observe**,
and 65% of the dataset sits on the wrong side of it.

`inherited_by` has zero gain because it identifies a subgroup that is
100% negative *by construction*, and `public_depth` and friends already
push those rows down. The feature is fine. The label is narrow.

#### The worry that follows, and the test for it

`public_depth` is the top feature at 35.6% of gain. Module-level symbols
have low `public_depth`; methods have higher. So `public_depth` might be
encoding *"is this the kind of symbol our label can observe"* — which
would make the headline feature a proxy for our own blind spot, the same
class of error as §5.3 in a form §5.3 did not cover.

`scripts/label_blindspot.py` scores the shipped model separately on each
half — one model, trained on everything, split only at scoring time,
because training a specialist per subset answers "could a model do this?"
rather than "what is this model doing?".

| | rows | floor | PR-AUC | vs floor |
|---|---|---|---|---|
| module-level | 1,437 | 0.0905 | 0.6036 | 6.7× |
| **methods** | **3,341** | **0.0120** | **0.3021** | **25.2×** |

**It ranks inside the blind spot.** The model is ordering changes, not
sorting symbol kinds, so the result survives with the limitation stated.

Three numbers from that run that must **not** be quoted, two of them
produced by my own script before it was fixed:

- **"32× lift over popularity" among methods.** Popularity scores 0.0094
  there against a 0.0120 floor — *worse than chance*. Dividing by it
  manufactures a large number from an unstable near-zero denominator.
- **precision@10 among methods.** It rested on **3 rankable version
  pairs**, and §11.2 had just established that under 10 is not a
  measurement. The script quoted one anyway until it was fixed.
- **"25.2× beats 6.7×, so the model is better at methods."** No. A rarer
  positive class yields a larger ratio for the same real skill. Each
  number says only *within this group, far above chance* — they are not
  comparable to each other.

#### That popularity is worse than chance among methods is a finding

Big packages ship enormous numbers of methods and almost no labelled
ones, so sorting by download count **actively misleads** in exactly the
half of the data where the label is weakest. The baseline this project
exists to beat does worse than a coin flip on two-thirds of the rows.

#### What would fix it, and whose job it is

A Track B change, not a model change: the usage scanner would have to
record attribute-access call sites — seeing `df.append(...)` and knowing
`df` is a `DataFrame`. That is name resolution, not AST walking, and it
is not happening before the demo. A cheap partial version exists —
record `X.method()` wherever `X` is a name imported from a tracked
package, with no type inference at all — and is worth scoping.

Until then this is a **named limitation**, stated in the write-up rather
than discovered by a reviewer: *our labels measure import-time usage.
Method-level breaking changes are systematically under-counted, and we
can put a number on it — 1.12% against 12.34%.*

### 11.7 What none of this changed

The result. `label_alias` beat popularity at every measurable cut before
these fixes and after them. What changed is that the numbers now come
from instruments that agree with each other: the ablation's baseline
equals the shipped model, the gain table is complete, the ablation knows
its noise floor, and the decision rule survives a 0.26% perturbation of
the data.

Worth keeping in view: **three of the four bugs in this section were in
code written to check the model, not to build it.** The instinct to
verify was right; the instruments needed verifying too — and §11.5 and
§11.6 were both written by *pointing an instrument at itself*, which is
the only technique in this file that has never yet produced a wrong
answer.

What §11.5 and §11.6 did change is the **claim**, not the result. The
ranker is as good as it was; the score it was previously given was
depressed by duplicate negatives, and the half of the dataset it is
scored on most heavily is the half our label can actually see. Both
belong in the write-up as stated limitations. Neither is a reason to
restate the headline in §1, which is still: *beats popularity at every
cut date large enough to measure, median 1.99×, never below 1.45×,
on the frozen dataset.*

---

## 12. What the analysed window actually contains (Day 10)

The API side's review note was fair: *"wheel-only releases are probably rare"
does not survive a review; "0.x% of releases, documented" does.*

`scripts/window_gaps.py` takes the version range actually analysed for
each of the 415 packages, asks PyPI for everything published inside it,
and accounts for every release that is **not** in `changes.csv`.

```
  releases inside our analysed windows   2,470
  in changes.csv                         2,081   84.3%

  no sdist                                   3   0.12%   the off-by-one
  yanked                                    38   1.54%   correct
  pre-release                              207   8.38%   correct (§10.6)
  dev release                              114   4.62%   correct
  left no row (analysed, nothing found)     27   1.09%   quiet releases
  unexplained                                0
```

### 12.1 The off-by-one is 0.12%, and it is one package

griffe reads source, so a release shipping only a wheel cannot be
analysed and a break introduced in it is attributed to the next release
that did publish an sdist. **Three releases in 2,470, all of them
`pure-eval`.** Real, documented, and small enough to state in a sentence
rather than hedge around.

### 12.2 The consistency check found the quiet-release gap

The `unexplained` bucket was paranoia: a release with a real sdist, not a
pre-release, not yanked, inside our window, that we did not analyse
should be **impossible**, because `list_releases` takes the last six
*eligible* releases and anything between them would have been among
those six.

It printed **27**. None has a logged failure; none appears anywhere in
`changes.csv`.

They were analysed and nothing broke. **A version pair with zero
breaking changes writes zero rows**, so a release whose *both* adjacent
pairs were clean disappears from the data entirely. `termcolor`,
`tabulate`, `toolz`, `pkginfo` — small stable libraries doing the right
thing, and the dataset cannot say so.

That is the same gap the quiet-releases question has been circling since
Day 5, arriving from a direction nobody was watching. A script written to
count wheel-only releases found it as a side effect of refusing to let a
category go unexplained.

**The 1.09% is a LOWER BOUND and must be quoted as one.** It counts
invisible *releases*, which need two clean pairs each. Clean *pairs* are
strictly more numerous and cannot be counted from outside at all.

### 12.3 Four of five enum values now have a source

The API side's `analysis_status` needs five values. After this run:

| value | source |
|---|---|
| `analysed` | `changes.csv` |
| `analysis_failed` | `failures.csv` |
| `no_source` | `window_gaps.csv` — the 3 above |
| `yanked` | `window_gaps.csv` — the 38 above |
| **`analysed_clean`** | **nothing. This is the outstanding work.** |

The fix is not a mapping. `run_ingest` has to emit a row per release it
**considered**, with a status and a change count, rather than only rows
for changes it found. Until it does, *"we checked and it is safe"* and
*"we never looked"* are the same absence — which is the one answer a
dependency tool should be able to give confidently and currently cannot.

---

## 13. The audit that nearly deleted 591 true findings (Day 11)

Migration 005 landed, the database reloaded against it, and then the
clean-up nearly did more damage than the mess it was cleaning.

### 13.1 A guard that fired on "unusual", not on "known bad"

`db_prune.py` refuses to delete more than 5% of the table. After the
reload it wanted **18.3%**, and refused.

It had no idea what was wrong. It only knew the number was far outside
normal, and that made a human look — which is the entire value of the
guard. Had the bug affected 4% of rows instead, the delete would have
gone through, ~900 true findings would have vanished, and **nothing
downstream would ever have complained**: a missing breakage row looks
exactly like a change that never happened.

**A guard that only fires on conditions you already thought of catches
nothing you have not already imagined.** This one fired on a shape.

### 13.2 The bug was a meaning mismatch, not a logic error

Both audit scripts decided whether a row was *superseded* — "we
re-analysed that release and did not produce this row" — using:

```python
live_rel = set(zip(package, version_to)) | set(zip(package, version_from))
```

That reads naturally: *is this release still in our data?* It is the
wrong question.

**Every breakage row hangs off `version_to`.** `breakage_rows()` attaches
each row via `release_id[(package, version_to)]`, so a row for release V
was produced by the pair `previous -> V`. "Superseded" can therefore only
mean *we re-ran that pair and it did not produce this row* — which
requires V to be a **version_to** today.

When the six-release window rolls forward, V becomes the OLDEST version
in it and appears only as a `version_from`. The release is still "live",
but the pair that produced its rows was never re-analysed. We know
nothing about those rows — and the script called them superseded.

Caught by reading the sample rows, not the summary. The breakdown said
*"4,198 superseded"* and looked entirely plausible. The twelve example
rows above it said `anthropic.AI_PROMPT: Public object was removed` — a
public, module-level removal, which a fold that only touches inherited
methods has no way to supersede. **Same failure as the Day 5 chain
renderer: a summary that was internally consistent and wrong, with only
the raw rows disagreeing.**

Fixing it moved **591 rows** from *delete* to *keep*.

| | before fix | after |
|---|---|---|
| superseded (delete) | 4,198 | 3,607 |
| aged out (keep) | 198 | **789** |

### 13.3 Proving the remaining 3,607 really were superseded

"Close to what I expected" is how three bugs survived this week, so the
3,607 got their own test rather than a nod.

If the fold caused a row to disappear, **the same change is still in
today's data** — same package, same release, same kind, same leaf name —
recorded on the defining class instead of the inheriting one. The leaf
survives; the path moves.

```
superseded rows: 3,607
  same package+version+kind+LEAF under a different path today:  3,586  (99.4%)
  no counterpart at all:                                            21
```

And the 21 are not mysterious either:

```
cython 3.3.0         runtests.TAG_EXCLUDERS
zstandard 0.24.0     make_cffi.HEADERS
grpcio-tools 1.82.1  grpc_version.PROTOBUF_VERSION
python-dateutil      updatezinfo.main
```

`runtests`, `make_cffi`, `grpc_version`, `protoc_lib_deps`,
`updatezinfo` — build and test scripts, removed by the Day 8 layout fix
(§10.1), which `compare_runs` section 3 had already named as its intended
removals. A second deliberate change, showing up in a different audit.

Every one of the 3,745 deleted rows is accounted for by a fix we made on
purpose. Final state: **19,909 rows — 19,120 current plus 789 aged-out**,
0 superseded, 0 un-importable, the API side's `breakrank-fixture` rows untouched.

### 13.4 The same confusion, from two directions, in one day

The API side rejected `analysed_clean` for the oldest release in a window and
added `no_baseline` instead, because *"recording it as analysed_clean
would have the site say 'safe to upgrade' about a release we never
compared"*.

That is **this bug**, arrived at independently from the schema side. A
release is not a unit of analysis; **a pair is.** A release with no
predecessor has nothing to be clean about, and a release that is only
ever a `version_from` has no rows of its own to supersede.

Two people found the same distinction on the same day from opposite ends,
which is the strongest argument available for keying `n_changes` on the
pair rather than the release.

### 13.5 Three loader fixes that shipped with the reload

- **`inherited_by` and `positive_rate` are written**, detected rather
  than assumed: `check_schema` returns a capability dict, and any optional
  column the database lacks is dropped from **both** the column list and
  the row dicts. A bound parameter with no column to land in fails a
  transaction exactly as hard as the reverse.
- **`positive_rate` is a field in `metrics.json`**, not a phrase inside
  the notes string. A floor recoverable only by parsing prose is half a
  result. A fallback still parses the old string, because a run produced
  by an older `train.py` is still a valid run.
- **`trained_at` is no longer set to `now()` on conflict.** Re-scoring an
  *older* model version would have stamped it newest, and the API picks
  the current model with `ORDER BY trained_at DESC LIMIT 1`. This is the
  exact mirror of the `DEFAULT now()` bug the API side found in the seed, where
  the fixture silently became newest on every reseed. Same bug, opposite
  direction, both fixed while there is still only one real model.

---

## 14. "We checked and nothing broke" is now an answer (Day 11)

`data/releases.csv` — one row per release **considered**, not one per change
found. This is the file that closes the gap §12.2 found from the outside
and the API side's `analysis_status` enum was designed around.

```
analysed        1,601  ┐ 2,405 pairs actually diffed
analysed_clean    804  ┘
no_baseline       487    one per segment: nothing to compare against
analysis_failed    59
pre_release       262  ┐
dev_release       148  │ 499 filtered before analysis, reason kept
yanked             54  │
no_source          35  ┘
                -----
                3,450  release rows, 3,450 distinct — the ledger closes
```

### 14.1 The number that did not exist

**804 clean pairs.** `scripts/window_gaps.py` could see only **27** from
the outside and said so explicitly: a release only becomes invisible when
*both* its adjacent pairs are clean, so the count of clean releases is a
lower bound on the count of clean pairs. It is 30× larger.

That caveat was written before the number was knowable. Being right about
the *direction* of an unmeasurable quantity is worth more than a guess at
its size, and stating it as a bound is what made the 804 verifiable
rather than surprising.

### 14.2 Two independent paths, one number

```
n_changes sum   17,014
changes.csv     17,014
```

`n_changes` is accumulated per pair inside the ingest; `changes.csv` is
written row by row. Nothing links them except both being correct. An
exact match is the check worth having before a homepage ranks releases by
that column.

### 14.3 `no_baseline` is per SEGMENT, not per package

The oldest release in a chain has no predecessor, so it is not clean —
nothing was compared. But a failed download *splits* the chain (§2.1),
and the release immediately after a gap has no comparable predecessor
either. Both get `no_baseline`.

487 of them across 500 packages: more than one per package, which is the
failed downloads showing up exactly where they should.

The API side rejected `analysed_clean` for this case before seeing any of the
data, on the grounds that it *"would have the site say 'safe to upgrade'
about a release we never compared"*. That is the same pair-not-release
distinction as the `live_rel` bug in §13.2, caught from the schema side
instead of the audit side.

### 14.4 The bug in shipping it, and the check that should have caught it

Changing `_process_package` to return four values instead of three, I
updated three of its five return paths. The two I missed were the
early exits for "every download failed" and "no importable module" — so
8 packages died with `ValueError: not enough values to unpack` and were
recorded as `pipeline / UnexpectedError` instead of
`resolve_module / NoPythonModule`.

The run still completed, because `main` catches per-package exceptions by
design. **A pipeline built to survive one package exploding will happily
survive its own author breaking every path that explodes.**

Fixed, and verified with an AST walk over the function rather than by
testing one path:

```python
sizes = {len(n.value.elts) for n in ast.walk(fn)
         if isinstance(n, ast.Return) and isinstance(n.value, ast.Tuple)}
assert sizes == {4}
```

Arity is a structural property, so check it structurally. Running the
happy path proves nothing about the five error paths, and the error paths
are where a resumable pipeline spends its interesting moments.

---

## 15. The comparison that graded on different exams (Day 11)

`lift_MIN` has now produced a misleading answer **three times**, and the
third one finally showed what the other two had in common.

### 15.1 What happened

On the 17,014-row dataset the rule chose the strict `label`:

```
       label  splits  lift_MIN
       label       5      1.81   <- "winner"
label_scoped       6      1.27
 label_alias       6      1.45
```

**Five splits against six.** `label` was skipped at q=0.85 for having 9
rankable pairs, so it never faced the 2026-08-22 cut — which is exactly
where `label_alias` recorded its worst case of 1.45×.

`lift_MIN` is a **worst case**. Comparing worst cases across different
sets of cuts rewards whichever label was spared the hardest one. On the
five cuts all three labels actually share:

| | 05-10 | 06-05 | 07-08 | 07-28 | 08-10 | min |
|---|---|---|---|---|---|---|
| `label` | 1.86 | 1.81 | 2.13 | 1.90 | 2.23 | 1.81 |
| `label_scoped` | 1.58 | 1.27 | 1.38 | 1.30 | 1.44 | 1.27 |
| **`label_alias`** | 1.94 | 1.92 | 2.05 | 2.25 | 2.76 | **1.92** |

`label_alias` wins, as it has on every dataset once the comparison is
made fairly. The code now restricts the label-vs-label table to shared
cuts and says so when they differ; per-label tables still use every cut
that label could use, because that is the honest picture of each one.

**Two numbers, two jobs, do not mix them.** Which label ships is decided
on shared cuts (1.92×). How good the shipped model is comes from
`label_alias` on its own six cuts (6/6, median 1.99×, min 1.45×) — that
is what `metrics.json` carries and what the write-up quotes.

### 15.2 What all three failures had in common

| | §11.2 | §13.2 | §15.1 |
|---|---|---|---|
| where | stability | db audit | stability |
| looked like | a model comparison | a row classification | a model comparison |
| actually was | a measurement of which cut dates existed | a measurement of which releases were re-analysed | a measurement of which cuts each label could use |

Every time, **a number that appeared to measure the models was partly
measuring which rows each model was given.** That is one bug wearing
three costumes, and it is worth naming as a class rather than fixing
three times: *before comparing two things, check they were given the same
question.*

### 15.3 Still open: the tree count is being clamped, not chosen

```
CV folds chose [5, 7, 1, 3] trees -> median 20
```

The median of `[5, 7, 1, 3]` is **4**. `MIN_TREES = 20` clamped it, and
the printed line hides that. The folds wanted a four-tree model, which is
not a tree-count decision — it is the validation signal being too weak to
make one.

Every ablation row inherits that clamp, which is why the 16-feature model
now loses to two of its own subsets again (`no path shape` 0.4441 and
`no blast radius` 0.4292 against 0.3866) and why the noise floor reads
**11%** off a single control feature. Nothing in that table below 11% is
readable, which currently includes popularity at 8.5%.

Not fixed. Named, so it is not rediscovered as a finding.

### 15.4 The dataset moves faster than the write-up can

Four ingests in five days. The headline lift has read **2.48×, 2.59×,
4.82×, 2.25×**, and not one of those changes came from a modelling
decision — they came from PyPI publishing releases. `databricks-sdk`
alone swung the dataset by 1,901 rows overnight when its six-release
window rolled forward.

The window is defined relative to *today*, so the dataset is not a fixed
object. That is correct for a live site and impossible for a write-up with
a fixed date: a reviewer re-running the pipeline in November gets a
different answer, and every figure in §1 is stale within days of being
written.

**So the dataset is frozen at 17,014 rows / 416 packages, 16 Sep 2026,
tagged `dataset-20260916`.** Every number in the write-up and the public
write-up cites that tag. Re-ingests continue for the live site and are
never quoted. Separating "the dataset the write-up is about" from "the
dataset the site serves" is the only way both can be honest.

## 16. The two features that need more than one release (Day 12)

Every feature in the model so far can be read off a single diff. These
two cannot. `was_deprecated_before` needs the release *before* the break,
and `prior_breaks_in_module` needs every release before that. The project
plan assigns them to week 5 and calls the first one "probably your single
strongest feature."

Both are written at **extract time**, in `api_extract.diff_series`, and
that is not a style choice. Once a pair is diffed the two sdists are
deleted; the deprecation marker is gone with them. Nothing in
`changes.csv` can reconstruct it later. So the feature had to exist
before the re-ingest, not after — otherwise the re-ingest happens twice.

### 16.1 griffe's `deprecated` flag is None for real deprecations

The obvious implementation is `obj.deprecated`. Measured on griffe 2.2.0,
against a two-line fixture:

| marker in source | `griffe.deprecated` |
|---|---|
| `.. deprecated:: 1.0` in the docstring | `None` |
| `@deprecated('use plain instead')` decorator | `None` |

The first is defensible — prose is not metadata. The second is not
obvious at all, and it is the one that matters, because a decorator is
the machine-readable form a maintainer is *supposed* to use.

A feature reading only that flag would have been `False` on all 17,014
rows. It would have reported zero gain, the ablation would have shown
removing it costs nothing, and the honest-sounding conclusion —
"deprecation warnings do not predict which breaks bite" — would have been
a fact about a broken reader.

So `was_deprecated()` reads three sources: the flag, the decorator list,
and the docstring. Decorators come back as **strings** on this version
(`decorators=["deprecated('use plain instead')"]`), so they are matched
as text against the stem `deprecat`, which covers "deprecated",
"deprecation", "DeprecationWarning" and `.. deprecated::` at once.

### 16.2 The version that put the signal on the wrong rows

Aliases must be skipped: reading `.docstring` on one raises
`AliasResolutionError` — the same trap §9.1 documents, and the first
probe crashed on it exactly as predicted.

Skipping them naively gave this:

```
pkg.core.a   True      <- the definition path
pkg.core.b   True
pkg.a        False     <- the path users actually import
pkg.b        False
```

Correct by the letter. Also useless: the signal landed on the rows almost
nobody writes, and was withheld from the rows the feature exists for.

Fixed with `deprecated_paths()` — one walk per version collecting every
*definition* path that carries a marker, consulted by alias rows through
`alias.target_path`, which is a plain string and needs no resolution
(§9.1 again, used constructively this time).

Worth recording *when* an alias row exists at all: griffe reports the
re-exported name as its own breakage only if the package declares it in
`__all__`. Measured — `from .core import a` yields `['pkg.core.a']`;
adding `__all__ = ['a']` yields `['pkg.a', 'pkg.core.a']`. The first
fixture for this test had no `__all__`, produced no alias rows, and would
have passed by having nothing to check.

### 16.3 `prior_breaks_in_module` must not see the future

The counter accumulates oldest-first inside `diff_series`, so at pair *k*
it holds pairs 0..*k*−1 only. Building it from a completed run and
reading it back per row would leak later releases into earlier ones — the
same class of error as a random split, and just as invisible in the
output. A feature that can see the future scores beautifully and predicts
nothing.

`scripts/test_history.py` pins this: 13 checks, no network, under a
second. It includes the controls, which are the point — an unmarked
symbol that stays `False`, and a function *named* `deprecated` carrying
no marker, which stays `False` too. Without those, a function returning
`True` unconditionally passes every other check in the file.

### 16.4 A summary that disagreed with its own table

Adding the `HISTORY` group to `ablate.py` printed this:

```
history only     0.4003   ...   0.60
...
No single group reaches 85% of the full model (best is 'per-change only' at 35%)
```

Both lines came from the same script. The table iterates the `runs` dict;
the sentence underneath held its own hand-typed list of group names, and
the new group was in one and not the other. A summary that can contradict
the table above it is worse than no summary — the table is skimmed, the
sentence is quoted.

Both the ablation loop and the "best solo group" line now derive their
names from `runs` itself. Same fix, one more time, as §11/§13/§15: a
number that looked like it described the model partly described which
rows or names the code happened to be given.

Also fixed while there: the noise-floor multiple printed `infx the floor`
when every control came back exactly flat. There is no multiple of zero;
it says so now.

### 16.5 What went to the database, and what did not

Nothing. `BREAKAGE_COLS` is unchanged, there is no migration, and the API side's
contract ("do not add, rename or drop columns without telling me first")
is untouched.

One thing was added inside the existing `detail` JSON column:
`deprecated_before: true`, and **only when true**. A key written on every
row would be a claim on every row, and a `changes.csv` from before 16 Sep
cannot tell "we looked and found nothing" apart from "we never looked".
Writing it only when the answer is yes makes its absence mean nothing,
which is honest for both files — and gives the site a sentence worth
showing: *the maintainer marked this deprecated in the previous release.*

### 16.6 The version of this feature I nearly shipped was half noise

`was_deprecated()` originally matched one stem — `deprecat`, case
insensitive — anywhere in the decorator text and anywhere in the
docstring. The reasoning written next to it was that authors spell the
word a dozen ways, so a stem is thorough rather than lazy.

It is thorough. It is also answering a different question: *does this
symbol mention deprecation*, when the feature needs *is this symbol
deprecated*. Those are not close.

**Decorators.** Surveyed across sqlalchemy, pydantic, numpy, django and
pandas: 297 decorators contained the stem.

| decorator | hits | what it means |
|---|---:|---|
| `@pytest.mark.filterwarnings("ignore::DeprecationWarning")` | 158 | a test *silencing* deprecation noise |
| `@deprecate_nonkeyword_arguments` / `@deprecate_kwarg` / `@deprecate_posargs` | 47 | a calling convention is going, the function is not |
| `@pytest.mark.parametrize(..., DeprecationWarning)` and friends | 16 | the stem is in an *argument* |
| `@deprecated`, `@util.deprecated`, `@typing_extensions.deprecated` | 64 | the real thing |
| `@util.deprecated_params` | 9 | a parameter, not the symbol |

Roughly three noise hits for every real one, and the largest single
category means close to the *opposite* of what the feature records.

The fix is not a list of exceptions. It is reading the decorator's NAME —
the part before the paren — instead of the whole call. `pytest.mark.
filterwarnings` does not contain the word; only its argument did. All 158
disappear without a rule that mentions pytest.

**Docstrings.** Across 41,914 symbols in twelve packages the stem fired on
symbols like these:

| symbol | matching text | what it is |
|---|---|---|
| `sqlalchemy.exc.SADeprecationWarning` | "Issued for usage of deprecated APIs." | the warning class itself |
| `click.core.Command` | ":param deprecated: ..." | documents a parameter *named* deprecated |
| `numpy.linalg.qr` | "'economic' mode is deprecated" | a mode, not the function |
| `boto3.compat.filter_python_deprecation_warnings` | the name and docstring both | machinery for handling deprecations |

So `_DEPRECATED_DOC` matches declaration shapes instead: the Sphinx
`.. deprecated::` directive, the reST `:deprecated:` field, a
`Deprecated:` section header, an ALL-CAPS shout, MkDocs' `!!! warning
"Deprecated"`, "deprecated since/in/as of", and plain self-scoped prose —
"This class is deprecated" counts, "This parameter is deprecated" does
not.

**Result, measured over the same 41,914 symbols: 262 hits under the old
rule, 147 under the new one. 44% of what the feature would have reported
was noise.**

Two smaller things, both mine:

*The ALL-CAPS branch was not all-caps.* Written `^\s*DEPRECATED\b` under a
pattern-wide `(?i)`, it matched any line merely beginning with the
lowercase word — which a wrapped `:param:` description does the moment
"deprecated" lands at the start of a continuation line. That is exactly
the `click.core.Command` false positive, reproduced by a case-
insensitivity I had added myself. `(?-i:DEPRECATED)` scopes the flag off
for that branch alone.

*The first fixture for the noise cases used `from .core import *`.*
griffe records a star-import as a single pseudo-member named `pkg/core/*`,
so the pair produced one row for the wildcard instead of one per symbol,
and all six checks came back `None` rather than `False`. A test whose
subject does not exist does not fail — it returns nothing, and `None`
is not `False` only because `check()` compares exactly.

None of this would have shown up in training. A feature that is 44% noise
still correlates with the label, still reports gain, still survives an
ablation. It would have gone into the write-up as "deprecation is the
strongest signal we have", and roughly half of what it was reading would
have been libraries talking about deprecation rather than doing it.

`scripts/test_history.py` case 4 now pins every shape in the tables
above, with one genuine `@deprecated` in the same fixture so the case
cannot pass by the function simply returning False.

### 16.7 What is still wrong, measured and left alone

Two residuals, both known, both quantified rather than discovered later.

**A directive that scopes to a parameter.** attrs writes
`.. deprecated:: 24.1.0 *hash*` inside `define`'s docstring — the Sphinx
directive is symbol-level everywhere else, and here it names a parameter.
`attr._next_gen.define` and `attr._make.attrs` therefore read True while
being perfectly current API.

Measured across the same twelve packages: **3 of 147 flagged symbols, all
three in attrs.** It is one library's house style, not a pattern. A regex
branch for it would be tuning the extractor to one package's docstrings
to move 2% of one column — so it is written down instead. If it ever
matters, the rule is "a `.. deprecated::` directive followed immediately
by an emphasised single identifier is about that identifier", and it
would only ever turn True into False.

**The feature is rare.** Across six packages at ten versions each — 158
breakage rows — exactly **3 carried a prior deprecation marker**, all in
attrs (`attr.validators.provides` and `attr._make.attrib`, plus the false
positive above).

That is worth saying before the model runs, because the project plan
calls `was_deprecated_before` "probably your single strongest feature"
and a ~2% positive rate is not what a strongest feature usually looks
like. Two readings, and the run will separate them:

  - **It is rare but sharp.** When a maintainer does warn, the removal
    really is less likely to break anyone, and LightGBM can split on a
    2% feature if the split is clean.
  - **It is rare and therefore weak.** A feature true on ~400 of 20,000
    rows cannot move a ranking metric much no matter how right it is.

Either way it should be reported as *what the data supports*, not as
what the plan predicted. The `HISTORY` ablation group exists to answer
this with a number: "history only" against "popularity only" on the same
fixed tree count.

Also unchanged, and named in `was_deprecated`'s docstring: a bare
`warnings.warn(..., DeprecationWarning)` in a function body with nothing
in the docstring is not detected. That needs the function's source, not
its signature. It is a false negative in every case, so the feature
under-claims rather than over-claims — which, after §16.6, is the
direction to be wrong in.

## 17. The pipeline had permission to run the code it downloaded (Day 12)

macOS raised **"Malicious Script Blocked — a script was blocked because
it contains malware. This script did not harm your Mac"** during two
consecutive ingests over the top 500. Both times it appeared while the
same cluster of packages was in flight (`datasets`, `pypdf`, `sympy`,
`transformers` and neighbours), and the first of those runs died at
package 256 with no crash report and no jetsam event.

The cause was one missing argument in this repo.

### 17.1 What griffe does by default

griffe reads a package two ways. **Static** analysis parses the `.py`
files as text and never runs them. **Dynamic** analysis imports the
module and inspects the live objects — and importing a module runs every
line at its top level.

`GriffeLoader.__init__` defaults `allow_inspection` to **True**.
`load_all_modules` did not override it. So from the first ingest until
16 Sep 2026, the pipeline had standing permission to import code it had
downloaded from PyPI seconds earlier.

`loader.py:600-606` is the whole decision:

```python
elif module_path.suffix in {".py", ".pyi"}:
    module = self._visit_module(...)      # parse the text
elif self.allow_inspection:
    module = self._inspect_module(...)    # IMPORT the binary
else:
    raise LoadingError("Cannot load compiled module without inspection")
```

So the trigger is **a module whose file is not `.py` or `.pyi`** — a
compiled extension. Reproduced on a fixture: a package containing
`ext.cpython-311-darwin.so`, loaded with the default, calls
`_inspect_module` on that path. That is a `dlopen` of a native binary
extracted from a downloaded archive, which is exactly the shape of thing
XProtect's behavioural monitor exists to stop.

sdists are not supposed to contain binaries. They are tarballs, and
plenty do: vendored libraries, prebuilt artifacts, test fixtures.

### 17.2 Three wrong fixtures before the right one

Worth recording, because the first three all "passed":

| fixture | reaches the import fallback? |
|---|---|
| a package that parses cleanly | no — with the flag on or off |
| a module body with a side effect | no — it parses, so it is never inspected |
| a **SyntaxError** | no — griffe raises `LoadingError` instead |
| a **compiled extension** | **yes** |

The intuition "unparseable means it falls back to importing" is wrong on
griffe 2.2.0, and a test built on it passes while proving nothing. The
same trap as the star-import fixture in §16.6: a check whose subject does
not exist does not fail, it returns nothing.

`scripts/test_no_execution.py` therefore ends with a check that the test
can fail — it runs the same fixture through griffe's own default and
asserts that the import IS attempted. A guard that cannot be seen to fail
is not a guard.

### 17.3 What this cost, and what it did not

No evidence anything was harmed. macOS said it blocked the script, and
the machine kept working. But the honest statement is the one about
permissions, not outcomes: **for four ingests the pipeline was allowed to
execute third-party code, and whether it ever did is not something the
data can now answer.** Absence of a crash is not absence of execution.

The fix is one argument in two places, plus the standing rule that it is
never removed "temporarily" to debug a package that will not load. The
cost of turning it off is known and small: a compiled module produces no
rows instead of inspected ones. A gap in coverage is a different category
of thing from an executed binary, and no dataset is worth the trade.

### 17.4 The diagnosis that was wrong three times first

For the record, because the wrong answers were each stated with more
confidence than they deserved:

1. **"It's macOS scanning the extracted files."** Plausible, unverified.
2. **"It's a memory kill."** Disproved by the user's own logs — no jetsam
   event, no crash report. Asserted before checking.
3. **"It's Brave's download protection, not macOS."** Wrong, and the
   worst of the three: it told someone a security warning was not from
   their operating system when it was. The screenshot settled it in one
   glance — system alert styling, `?` help button, XProtect's exact
   wording.

Only the fourth attempt started from "read our own code and find out what
it is permitted to do", which is where it should have started, because
that is the one question we control the answer to. The user's machine
was running the unfixed pipeline through all three wrong answers.

## 18. "Malicious Script Blocked" was transformers' remote-code feature (Day 12)

Every silent death of the top-500 run on the Mac — at package 256, then
232, then again under `screen` — was macOS XProtect blocking what it calls
`ScriptedMalware` and killing the process. The kill is a SIGKILL to the
process group, which is why it left no Python traceback, no jetsam event
and no crash report: the exact fingerprint we kept failing to explain.

The false trails, recorded because each was stated with more confidence
than it earned: a memory kill (disproved — no jetsam for python), Brave's
downloader (wrong — the alert is macOS's own, `type=ScriptedMalware` in
`syspolicyd`), and a bundled EICAR test file (a scan of ranks 225-275
found none).

### 18.1 Finding it: one package at a time

`scripts/find_culprit.py` does what the parallel run cannot — processes
the danger-zone packages **one at a time**, in rank order, writing the
package name to disk *before* touching it. With no parallelism there is no
ambiguity about which package was in flight when the kill lands.

It died on **transformers (rank 225)**, every earlier package clean. The
completion counters from the full runs (256, 232) were a red herring all
along: transformers is huge and slow, so by the time a worker finished
loading its 2,680-module tree and tripped XProtect, 200-plus smaller
packages had already completed. Same trigger every time, different
bystander count.

### 18.2 What macOS actually objects to

transformers 5.17.0's sdist has 2,714 files and **not one** carries a
suspicious extension — no shell scripts, no binaries. The trigger is a
`.py` file's *contents*: `src/transformers/dynamic_module_utils.py`,
whose job is the `trust_remote_code` feature. Line 308:

```python
module_spec.loader.exec_module(module)
```

preceded by `get_cached_module_file` pulling a `.py` from the HuggingFace
Hub into `HF_MODULES_CACHE`. Download remote code, then execute it — which
is, byte for byte, the behaviour a malware heuristic exists to catch. It
is not malware; it is one of the most-downloaded libraries on PyPI doing
something it documents and warns about. XProtect cannot tell the
difference from a static signature, and neither could any scanner.

This is a hypothesis, not a proof — XProtect's rules are private and its
detection cannot be reproduced off a Mac. But it is specific, it fits
every observation (why transformers, why "scripted", why "did not harm
your Mac", why the identical block each time), and it is a far better
answer than "a false positive on the run's pattern".

The irony worth stating: this project exists to read other people's code
without running it, and it was killed by a library whose feature is to
run other people's code. We were never in danger — `allow_inspection=False`
(§17) and `ast.parse` mean we only ever read `dynamic_module_utils.py` as
text. macOS flagged the file at rest, on write, not anything we did with it.

### 18.3 The fix, and honest accounting

`run_ingest.py` gains an `XPROTECT_BLOCKED = {"transformers"}` set. Blocked
packages are excluded on macOS, **recorded as a `skipped` failure row**
(never a silent gap), and marked done so a resume does not re-hit them.
`BREAKRANK_NO_SKIP=1` disables the list — which is how Linux runs, where
XProtect does not exist and transformers processes normally.

So transformers is not lost. Its rows are backfilled from the Linux
ingest (the cloud sandbox), where the same code reads the same file
without a scanner in the way, and concatenated into the dataset. The
skip is a macOS-only workaround, not a data decision, and the released
dataset contains transformers exactly as if the Mac had never balked.

## 19. The history features, measured (Day 13)

Dataset: 17,802 rows, 250 packages, one code path (fixed griffe, history
features, transformers skipped on macOS per §18). Strict label: 788
positives (4.43%). Temporal split at 2026-04-13. All numbers below are
from this run and are not comparable cut-by-cut to the frozen
`dataset-20260916` — different rows, different floor (§11.2, §15.4).

The model holds: PR-AUC 0.2375 (range 0.216–0.265 across 7 cut dates),
**1.68× lift over popularity, beating it at 7 of 7 cuts** and beating
the semver kill-date gate at 7 of 7. That is the robust claim.

### 19.1 `was_deprecated_before` — the plan's "single strongest feature" — is a dud

*[Superseded 30 Sep by §26. Counted once per change on today's dev rows,
under the label that ships, deprecated changes are used downstream MORE
often: 10.2% against 4.5%, +5.8 points (+0.6 to +14.3). Under the strict
label used here there is still no detectable difference, which says the
sample is small, not that the effect is zero (F9).]*

| | |
|---|---|
| rows where True | 199 of 17,802 (1.1%) |
| gain share | **0.1%** — 15th of 18 features, above only `is_private` and the two zero-gain columns |
| positive rate when True | 5.03% |
| positive rate when False | 4.42% |

That last pair is the finding. A deprecated-then-removed symbol is used
downstream at the **same rate** as everything else — 5.0% against 4.4%,
on 199 rows, is no difference at all. The plan's intuition was that a
maintainer's warning gives users time to migrate, so the removal breaks
fewer people. In this data it does not show up. Either people do not
act on deprecation warnings, or the ones who would have been broken
migrated *and are still counted as users* because the usage index reads
the latest version of downstream code (§4). Both are plausible; neither
rescues the feature.

It is not a broken reader. §16.6 tightened the matcher against 41,914
symbols and it fires correctly on real deprecations (`attr.validators.
provides`, urllib3's `format_header_param`). The feature works. The
*signal* is not there.

Reported as a negative result, which is worth more in a review than a
confirmation: the feature the plan was most confident about was built,
tested honestly, and found to contribute nothing. That is what testing a
hypothesis looks like.

### 19.2 `prior_breaks_in_module` — the one nobody bet on — works, and non-monotonically

*[Superseded 30 Sep by §26. Per change, the rise is at 1–5 earlier
breaks only, 1.65x the quiet modules (1.10–2.45); 6–20 shows no
detectable rise; the collapse at 21+ holds, 1 of 494 changes used.]*

Gain share 4.2%, 8th of 18. Modest, and real. The reason it earns a slot
is the shape of it:

| prior breaks in the module | positive rate | n |
|---|---|---|
| 0 | 3.38% | 10,162 |
| 1–5 | 8.86% | 2,970 |
| 6–20 | **10.13%** | 1,717 |
| 21+ | **0.27%** | 2,953 |

A first break in a quiet module is unremarkable. A break in a module
that has been *moderately* churning is **three times** as likely to hit
something people use — those are the actively-developed public
surfaces. And a break in a module with 21+ prior breaks is almost never
used by anyone: that is the giant-refactor signature, a library
rewriting its internals on symbols nobody imports (the same population
as the inherited-member repeats in §10.2 and `pandas.tests` in §4).

That U-shape is exactly what a tree model can exploit and a linear one
cannot, and it is a real property of how libraries evolve, not of how
the label is built. *[Withdrawn 2 Oct (§29.2). Measured: a logistic
regression on the same features gets 90% of the ranker's median lift,
and the trees' edge over it fell short of the bar fixed in advance.]*

### 19.3 What the model is actually made of

| feature | share |
|---|---|
| is_version_string | 20.2% |
| name_length | 14.4% |
| package_churn | 14.3% |
| module_depth | 10.2% |
| package_rank | 10.0% |
| kind | 8.0% |
| release_size | 7.9% |
| prior_breaks_in_module | 4.2% |
| … | |
| was_deprecated_before | 0.1% |
| inherited_by, bump | 0.0% |

Path shape and popularity, with the version-string flag on top. The
history idea contributed one modest, interpretable feature and one
null result.

### 19.4 The ablation is unreadable below 12.2%, and it says so

*[5 Oct: with the tuned model the floor is 9.7%, and one group clears
it; §30.3.]*

`ablate.py` reports a **noise floor of 12.2%**: removing `inherited_by`,
a feature the model never split on, moved PR-AUC by 12.2%. Every
per-group effect except two sits under that line, and the two that
clear it (`no history` −14.6%, `no popularity` −13.5%) clear it by a
hair. This is the `MIN_TREES = 20` clamp named in §15.3, still not
fixed: at 20 trees the fit is unstable enough that the ablation cannot
resolve anything smaller than a tenth of the score. The gain table and
the positive-rate breakdowns above are the evidence; the ablation
confirms only that history is not load-bearing.

One line in it deserves a note rather than a headline: "path shape
only" (3 features) scores 156% of the full model. Read with the noise
floor in mind, that is a real signal that 18 features at 20 trees is
over-featured for this dataset size, and a reason to revisit the tree
count — not a reason to ship a three-feature model.

## 20. The full top-500 ingest, and everything re-measured on it (Day 14)

The sandbox fill finished: all 500 packages attempted, `done.txt` = 500.
314 produced rows. **Correction (Day 15):** this section originally said
the other 186 were "wheels-only, namespace or pure-data packages with no
public Python API." That was an inference, never checked, and it is
wrong. The true accounting, from `failures.csv` and `done.txt`:

| outcome | packages | evidence |
|---|---|---|
| produced rows | 314 | `changes.csv` |
| analysed, zero breaking changes in window | 27 | in `done.txt`, absent from both other files (certifi, mdurl, …) |
| worker process killed (`BrokenProcessPool`) | 149 | all 149 `pipeline` failures; tracebacks in `ingest_fill.log`; memory pressure on the 2-core container — includes torch, transformers, reportlab; **retryable** |
| no importable module (compiled-only / not Python) | 4 | `resolve_module` |
| griffe error (numpy `CyclicAliasError` + 3 others) | 4 | `griffe`; numpy is NOT fixable by memory — needs a griffe workaround |
| fewer than 2 source releases | 2 | `list_releases` |

The 149 crashed packages are tail-biased (median download rank 426 vs
172 for successes; none of the top-50), so head coverage is intact. The
final dataset is **23,268 rows / 314 packages**, against 39,154 usage
symbols — §19 was measured on 281 / 21,285, so every headline number
was re-run rather than trusted.

Pipeline, in order, on the complete `changes.csv`: `labels.py` →
`build.py` (18 features, temporal split at 2026-06-13, 2,036 version
pairs) → `baselines.py` → `train.py` → `stability.py --label label` →
`ablate.py`. One trap worth recording: `train.py` prints a "across 6 cut
dates" line by READING the previous `stability_label_cv.csv`, so run in
this order it quoted the stale 281-set lift (1.45×). The number below is
from the fresh stability run, which is the only honest source for it.

### 20.1 The result got stronger, not weaker

Medians across the 6 usable cut dates (q=0.85 skipped, 6 rankable pairs):

| | 281 pkgs (§19) | 314 pkgs (full) |
|---|---|---|
| model PR-AUC | 0.206 | **0.236** (range 0.168–0.271) |
| popularity | 0.145 | 0.135 |
| semver gate | 0.083 | 0.058 |
| floor (positive rate) | 0.045 | 0.048 |
| lift vs popularity (median of per-cut ratios) | 1.45× | **1.78×** (1.16–1.97) |
| beats popularity / semver | 6/6, 6/6 | **6/6, 6/6** |
| precision@10 / nDCG@20 | — | 0.172 / 0.560 |

The semver gate now sits barely above the random floor — the version
bump is constant inside a release and cannot order anything, which is
the project's thesis stated as a number. Overall positive rate over all
rows is 3.69% (test-slice floor 4.8%; the two differ because the
temporal split concentrates positives unevenly — both are reported,
neither is "the" base rate without saying which).

### 20.2 Both findings hold, and sharpen

*[Superseded 30 Sep by §26, and the write-up and slides take §26.4's wording
in place of this section's. Neither finding held as written here: the
deprecation comparison ran the other way once version strings left the
"rest", and the middle peak shrank to 1.65x at 1–5 once each change was
counted once.]*

`was_deprecated_before`: 278 / 23,268 rows carry the marker. Used
downstream 3.60% when deprecated vs 3.69% when not — now marginally
LOWER, i.e. zero signal. Gain share 0.1%, the lowest of every feature
the model split on (`inherited_by` and `bump` are at 0.0% and were
never split on, so "dead last of the real features" is the exact claim).

`prior_breaks_in_module`: gain share **4.7% → 6.3%**, 7th of 18. The
U-shape is unchanged in form: 0 → 2.58% (n=14,387), 1–5 → 8.21%
(3,617), 6–20 → 8.69% (2,107), 21+ → 0.25% (3,157). Middle buckets are
3.2–3.4× the quiet bucket. A feature that grows with the dataset while
the rival shrinks to nothing is the cleanest version of §19's story.

Gain table, full set: is_version_string 22.6, package_churn 17.1,
module_depth 12.5, name_length 11.0, kind 8.0, package_rank 6.5,
prior_breaks_in_module 6.3, release_size 6.1, public_depth 4.3,
is_dunder 2.6, then the tail under 1%. module_depth and name_length
swapped places vs §19; nothing else moved order.

### 20.3 The ablation is still unreadable, and is not quoted

*[5 Oct: with the tuned model the floor is 9.7%, and one group clears
it; §30.3.]*

Noise floor at the primary cut rose to **16.8%** (control: dropping
`bump`, zero-gain, moved PR-AUC +16.8%). "path shape only" reports 116%
of the full model. Same diagnosis as §19.4 and §15.3: 20 trees is too
few for group ablation to resolve anything. The review slides, write-up and
Q&A deliberately quote only the cross-cut medians and the gain shares,
and the write-up's limitations now say so in one line so a reviewer who
runs `ablate.py` is not surprised.

### 20.4 What changed in the deliverables

Slides rebuilt to the required outline (Title, Problem
statement, Objectives, Introduction, Literature review, Methodology,
Block diagram, Work done till date, Weekly plan), 15 slides. Literature
slide cites Raemaekers et al. (Maven, 2014–17), Xavier et al. (SANER
2017), Decan & Mens (IEEE TSE 2019) and griffe — all four verified
against their publisher pages before being written in. Weekly plan no
longer lists "finish the ingest" (done); week 4 became the label-variant
experiment `labels.py` has been asking for since Day 3. Every number in
slides, report and Q&A is now the §20.1–20.2 figure.

## 21. Audit findings and the fix list (Day 15)

Two audit passes over the code and data after the 22 Sep review
materials were built. Every number below was computed against
`features.csv` / `labelled.csv` as they stand, and every experiment was
run then reverted, so the artifacts in the repo are unchanged. The
findings are ordered by how much they change a headline claim. Items
marked **[better]** were tested and IMPROVE the result when fixed.

### 21.1 Label validity — the deepest problems

**F1. 45% of positives are `__version__` incrementing. [better]**
*[Done 26 Sep, 99bd6e3. The [better] did not replicate: measured alone
on the frozen dev set it LOWERS the lift over popularity, median 3.22x →
2.29x (§23.4).]*
*[Narrowed 10 Oct at the API side's request: a changed value only, and the bare
names only directly in a module (§33.1).]*
1,760 of the 1,769 `is_version_string` rows are `ATTRIBUTE_CHANGED_VALUE`
on `pkg.__version__` / `VERSION`. Downstream code references the
constant, so usage > 0 and it is labelled positive — but a version
constant changing value breaks nobody. Version strings: 21.65% positive;
everything else: 2.21%. The model's top feature (22.6% gain) is
detecting this artifact. Re-run with those rows dropped: 21,499 rows,
476 positives, base rate 2.2%, PR-AUC median 0.177, **lift vs popularity
1.78× → 2.88×**, still 6/6 on both gates. Popularity was propped up by
version strings more than the model was.
*Fix:* drop `is_version_string == 1` rows in `labels.py` (or `build.py`)
before anything else; delete the feature. One filter line.

**F2. "Impact" means "one of 1,500 packages imports it."**
*[Done 30 Sep, by a rule fixed before the run (§25). Binary stays:
graded relevance beat binary on its own target measure at 3 of 7 dates,
and raised the worst-case lift by exactly the margin the rule calls a
tie (§25.5). Kept as the option `--relevance graded`.]*
`user_count` among the 859 positives: 55% have exactly 1 user, 68% have
≤ 2, only 9 rows (1%) exceed 50. The median "high-impact" change has one
user. Binarising at `user_count > 0` discards the ordering signal that
LambdaRank natively consumes.
*Fix:* graded relevance — pass `np.log1p(user_count)` (clipped to an
integer grade 0–4) as the lambdarank label instead of 0/1. Keep the
binary label for PR-AUC. This is the single biggest modelling change
available and it is ~10 lines in `train.py`.

**F3. The usage join is sparse and its failure rate is unmeasured.**
*[Done 30 Sep, ahead of items 3–5: `label_alias` ships, by a rule fixed
before the run (§24).]*
Only 430 of 12,489 distinct changed symbols (3.4%) appear in the usage
index at all. Some of that is genuine (internal symbols), but
`ablate.py`'s own docstring warns the strict join fails on deep
definition paths. `label_alias` finds 62% more positives (1,395 vs 859)
and has never been evaluated.
*Fix:* run `baselines.py`, `stability.py`, `train.py` with
`--label label_alias`; compare lift over the SAME-label baseline (PR-AUC
is not comparable across labels — floors differ). Ship whichever wins.

**F4. Usage is a Sept-2026 snapshot applied to changes up to 14 years old.**
17.3% of rows are > 2 years old; 4.8% > 5 years. Old rows have a HIGHER
positive rate (5.9% at 5+ y vs 3.2% at < 1 y) — survivorship, not signal.
*Fix (cheap):* restrict the ingest window to versions released within
24 months of the usage scan, and state the snapshot date in the write-up's
limitations. *Fix (proper):* scan usage at multiple historical dates —
out of scope for now.

### 21.2 Feature leakage and the model

**F5. `package_churn` leaks the future. [better]**
*[Done 26 Sep, 99bd6e3, with F1. Alone on the frozen dev set: median
lift 3.22x → 3.09x, worst cut 2.82x → 3.01x, range narrower (§23.4).]*
`build.py` computes it as `groupby("package").transform("size")` over
the WHOLE frame before `temporal_split`. Single constant per package; a
median 33% of it comes from releases after the cut. Not knowable at
serving time. #2 feature at 17.1% gain. Re-run with a past-only count
(`rank(method="min") - 1` over `released_at` within package): PR-AUC
median 0.236 → 0.265, **lift 1.78× → 2.02×**, min lift across cuts
1.16× → 1.73×.
*Fix:* replace the transform with the past-only cumulative count in
`add_features`. `release_size` is fine (within one pair — contemporaneous).

**F6. `package_rank` is a package identifier.**
314 distinct values for 314 packages. With `package_churn` constant per
package, the model can memorise "package X has positives." Test-set
split: PR-AUC **0.392 on packages seen in train vs 0.197 on unseen**
(lift over floor 6.2× vs 5.0×). Mitigations already present: 70% of test
rows are from unseen packages, and within-upgrade precision@10 is
identical (0.192 vs 0.188) — the memorisation is entirely in
cross-package ordering.
*Fix:* report both regimes separately, always. For the product the
"seen" regime is arguably the relevant one (new release of a known
package); say so.

**F7. Model complexity is set by a constant, not the data.**
*[Done 2 Oct (§30.2), by a rule fixed before the run (§30.1): the
setting and tree count are now chosen on the CV folds, each stopping on
PR-AUC, no clamp. At the seven dates, median lift 5.20x against 4.08x,
worst 2.20x against 2.30x; the shipped model sat on the clamp at 4 of
7.]*
CV folds chose [3, 10, 54, 6] trees; median 8; clamped to
`MIN_TREES = 20`. This is why the ablation noise floor is 17% and why
"path shape only" scores 116% of the full model. Nothing about the
ensemble size is tuned.
*Fix:* tune `n_estimators`, `num_leaves`, `learning_rate`,
`min_child_samples` on the time-ordered validation slice; remove the
clamp; re-run ablation and expect the noise floor to drop.

**F8. "Trees exploit the U-shape a linear model can't" is asserted, not tested.**
*[Done 2 Oct (§29.2). Trees on the same features were ahead of the line
at 6 of 7 dates by a median 1.2499x, under the 1.25x fixed before the
run, so the claim is withdrawn. The line alone beats popularity at
every date, median 3.68x against the ranker's 4.08x.]*
*Fix:* add a logistic-regression baseline in `baselines.py` on the same
18 features. If it matches LightGBM, the claim goes; if not, it is now
evidence.

### 21.3 Statistical honesty

**F9. Finding 1 (deprecation) is underpowered, not "no signal."**
*[Done 30 Sep (§26). Under `label_alias` the difference is detectable
and runs the other way: deprecated changes are used more often, +5.8
points (+0.6 to +14.3), 215 changes. Under `label`, not detectable.]*
278 deprecated rows, 10 positives. 95% CI on 3.60% is [1.4%, 5.8%]; the
comparison 3.69% sits inside it. The data cannot distinguish "no effect"
from a ±2-point effect either way.
*Fix:* rewrite §19.1, the write-up, and the slides note as "no detectable
effect at n = 278; the test cannot resolve effects smaller than ~2
points." A larger deprecated sample (a wider version window) is the only
way to actually answer the plan's question.

**F10. Finding 2's U-shape is mostly a version-string artifact.**
*[Done 30 Sep (§26). Per change, the rise is at 1–5 earlier breaks only,
1.65x (1.10–2.45); 6–20 shows none; the collapse at 21+ holds, 1 of 494
changes used.]*
With version strings: 2.58 → 8.21 → 8.69 → 0.25%. Without:
2.30 → 3.92 → 2.76 → 0.03%. The middle peak ("3× more likely") largely
evaporates; the feature keeps real gain (6.3% → 5.4%). What survives
robustly is the collapse: modules with 21+ prior breaks are used
downstream 0.03% of the time.
*Fix:* restate the finding as "mass-refactor modules are effectively
never used downstream," not "moderate churn triples risk." Re-measure
after F1.

**F11. No confidence intervals anywhere.**
*[Done 1 Oct (§27). Every cut's lift interval clears 1.0x, the lowest at
1.27x; the size of the lift is uncertain by a factor of 3 to 5 at each
cut. The single split: PR-AUC 0.232 (0.186–0.331), 2.08x popularity
(1.33–4.08).]*
Every number in the slides and report is a point estimate on one cut or a
median of six.
*Fix:* bootstrap over version pairs (resample groups, not rows — see
F12) for PR-AUC and lift; report 95% intervals. ~30 lines in
`stability.py`. This would have caught F9 automatically.

**F12. Row counts overstate the sample; rows are not independent.**
*[Done 1 Oct (§27). Every script says its changes and upgrades beside
its rows, and every interval resamples upgrades. Dev: 16,628 rows are
9,946 changes in 977 upgrades; the single split's test, 1,955 rows, is
1,511 changes in 191 upgrades.]*
23,268 rows collapse to 15,139 distinct (pair, symbol) changes. 8,129
rows are parameter-level entries sharing a symbol-level label (e.g.
`redis.client.Redis.__init__` with 49 "moved" parameters → 49 rows, one
label). 859 positive rows = 814 distinct positive changes. The 20,000-row
target is met on rows, not on independent observations.
*Fix:* state "15,139 distinct symbol-changes" alongside the row count;
bootstrap by group (F11); consider collapsing parameter rows into their
symbol row with a `n_param_changes` feature.

**F13. No untouched holdout.**
Every experiment — feature additions, ablations, stability, both
findings — evaluated on the same test split. The headline is optimistic
by an unknown amount.
*Fix:* freeze the last cut (`released_at >= 2026-08-04`) NOW as a
holdout; never evaluate on it until the final write-up; report it once.

### 21.4 Metric reliability and the product

**F14. The product-facing metrics stand on 96 of 2,036 upgrades (4.7%).**
*[5 Oct, measured (§30.3): three package-level features, constant inside
an upgrade, reach 78% of the tuned model's PR-AUC while ranking nothing
inside one. Pooled PR-AUC is largely "which upgrades are risky". Item 11
should lead with precision@10 and nDCG@20 beside it.]*
precision@10 / nDCG@20 are (correctly) restricted to pairs with ≥ 1
positive and > 10 rows. Per cut that is 12–38 groups; the latest cut's
precision@10 is a mean over 12 upgrades. PR-AUC (the headline) is global
across packages and does not match the product's within-upgrade question.
*Fix:* report the group count next to every p@10 / nDCG; give intervals
(F11); lead with within-upgrade metrics only where n ≥ 30 groups.

**F15. For 95% of upgrades there is nothing to rank — and that is a product.**
1,530 of 2,036 pairs have no positive; most of the rest have ≤ 10
changes. The most valuable output for a typical upgrade is "no changed
symbol in this release is imported by anyone in the top-1,500," which
the pipeline can already assert.
*Fix (the API side):* the live API should return an explicit `all_clear` state
with the count of scanned downstream packages, before any ranking.
*[Decided 9 Oct by the API side: the pipeline decides, option (b), once F1
is narrowed (§33.1). A release none of whose changes is imported is the API's,
in the API, worded as that count and not as "all clear" (§33.1).]*

### 21.5 Data quality

**F16. `PARAMETER_MOVED` is 30% of the data at 0.32% positive, and 44% are echoes.**
6,906 rows. 43.6% share a (pair, symbol) with an `OBJECT_REMOVED` /
`PARAMETER_REMOVED` / `PARAMETER_ADDED_REQUIRED` row — griffe reporting
the shift of every parameter after the one that actually changed.
*Fix:* drop `PARAMETER_MOVED` rows that co-occur with a sibling
removal/addition on the same symbol; keep the rest with a flag.

**F17. 10.7% of rows involve a prerelease / dev / post version.**
e.g. `opentelemetry-semantic-conventions 0.59b0 → 0.60b0`. Legitimate for
beta-only packages; noise otherwise.
*Fix:* add `is_prerelease_pair` as a flag; evaluate with and without.

**F18. numpy is absent, and memory will not bring it back.**
Failed with griffe `CyclicAliasError`, not `BrokenProcessPool`.
*Fix:* reproduce on the numpy sdist alone; try `griffe` with
`resolve_aliases=False` / a newer griffe; if unfixable, file it upstream
and note numpy's absence explicitly in the write-up.

**F19. The 149 `BrokenProcessPool` packages are retryable.**
Tail-biased (median rank 426), so head coverage is intact, but 149 is
149. *Fix:* re-run those packages only, `--workers 1`, on a machine with
≥ 8 GB free, then re-run §20's pipeline.

### 21.6 Reproducibility

**F20. griffe is pinned with `>=`.**
The dataset is a function of griffe's diff semantics; a 2.3 release could
silently change what counts as a breaking change.
*Fix:* `griffe==2.2.0` in `requirements.txt`; pin lightgbm and pandas
likewise; commit a `pip freeze` as `requirements.lock`.

**F21. `metrics.py` has no tests.**
It is correct (read line by line: tie-breaking is seeded, the rankable
filter is right, nDCG's ideal is computed properly) — but nothing proves
it stays correct.
*Fix:* `tests/test_metrics.py` with a 6-row hand-computed case for each
of the three metrics, plus the constant-score case that bit before.

### 21.6b Gaps against the project plan (Day 15, after re-reading it)

Compared the built system against the project plan, ignoring dates.
Kill-gate conditions (>= 20,000 rows; beat semver on PR-AUC) are both
met, and the plan's harder bar ("if you can't beat popularity you don't
have a project") is met 6/6. All eight ML-side components exist. The
project is AHEAD on ranking (Phase 4) and rolling evaluation (Phase 5).
What the plan asked for that was never built:

**F22. `symbol_age_in_releases` — the third "clever" history feature.**
Plan §4.6: "old, stable symbols have accumulated more users." Never
built. F4 found old rows have a HIGHER positive rate, which is exactly
this signal. Likely the strongest feature not yet in the model.
*Fix:* count releases (in the same chain) in which the symbol existed
before the current pair; past-only, from griffe, no leak.

**F23. Changelog text features — Phase 3 week 5, component 6.**
Plan §4.6: TF-IDF over the changelog line for a change ("BREAKING" is
rare and informative), sentence embeddings later. None exist. The
largest single scheduled item that was skipped.
*Fix:* fetch CHANGELOG / GitHub release notes per version_to; match a
line to a symbol by name; TF-IDF (start) → all-MiniLM-L6-v2 (later).

**F24. `days_since_prev_release` — in the plan's feature list.** Never
built. Cheap: diff of consecutive `released_at` within package.

**F25. The classifier → ranker comparison was never made.**
Plan §4.7 sequences LGBMClassifier (weeks 3–6) THEN LGBMRanker (7–8)
and says compare them. `train.py --objective binary` exists; no
recorded comparison. *Fix:* run it once, record in NOTES; ship whichever
wins on nDCG@20. *[Found 2 Oct: it could not have been made. The binary
objective was scored by its 0/1 class labels, not its probabilities, so
every classifier number since 5 Sep was wrong; fixed in
`train.score_with` (§29.1). Item 7's sweep prints the classifier beside
the ranker at seven dates; the shipping decision stays item 15's.
Measured 2 Oct (§29.2), for the record: classifier median lift over
popularity 4.14x, worst 2.03x; ranker 4.08x, worst 2.30x.]*

**F26. "One story of a real release it got right" — 30 Oct DoD.**
*[Done 9 Oct (§31.2): cryptography 46.0.7 -> 47.0.0, the model's top 10
holding 5 of its 7 used changes against 2.3 by chance. Its #1 is a
copyright notice: F39. After F39 (§32.3) the rule picks it again, and
its list starts with x509's RevokedCertificate. After F1's narrowing
(§33.3) the rule picks redis 7.3.0 -> 7.3.1, and cryptography's
PBKDF2HMAC becomes the failure.]*
Not produced. One hour with `features.csv` + the model's scores.

**F27. Provenance error, corrected Day 15:** the slides, write-up and study
notes called `prior_breaks_in_module` "added on a hunch / the feature
nobody bet on." The plan lists it explicitly as
`previous_breakages_in_this_module`, beside `was_deprecated_before`.
Corrected everywhere to: the plan named three history features and bet
on the wrong one.

**F28. Frontend is a placeholder skeleton (verified live, Day 15).**
`break-rank.vercel.app` loads over HTTPS with the BreakRank heading, but
the tab title is the Next.js default "Create Next App", the only metric
reads "187 changes analysed this week (placeholder)" — 187 being the
plan's own example number — and it hangs on "checking API…". No
requirements.txt upload, no ranked list, no navigation. Below the plan's
week-4 DoD ("plain HTML page showing the data"), well short of week 6
("real data from the database") and week 8 ("paste requirements.txt,
get an ordered list"). Owner: the API side.
*Fix:* set the title; replace the placeholder with a live count from
Neon (moves it to week-4 DoD in an hour); then the upload → rank flow.

**F29. API is on Render's free tier — the plan's warning §3.6 #2, verbatim.**
`breakrank.onrender.com` is a real FastAPI service (`/health` → 200,
`/docs` serves Swagger) but measured cold start was **32.1 s**; the plan
says 30–60 s and "do not use Render's free web service for the model."
Database is on Neon (correct — avoids warning #1). Owner: the API side.
*Fix:* move the API to Hugging Face Spaces (Docker SDK, port 7860) per
plan Part 8, or at minimum add the 6-hourly GitHub Actions keep-alive
ping. Until then: warm `/health` two minutes before any demo.
*[9 Oct (the API side): Hugging Face's Docker Spaces are now paid, so the API
stays on Render, with a free uptime monitor calling /health every 10
minutes.]*

**Direction summary after verifying the web half:** ML track at plan
Phase 4–5; web track at Phase 1–2 with a working but sleeping API. The
plan's second gate ("if the site is not live and working, stop adding
features") applies to the web half now.

**Previously not assessable from the ML side:** the plan's Phase 3 / second gate
("if the site is not live, stop adding features") and week-6 DoD (a
public HTTPS link showing real data). Owner: the API side. This is the largest
open direction risk if it is not met.

### 21.7 What the audits cleared (do not "fix" these)

- Duplicates: a first check without `sub_target` in the key showed 7,221;
  with it, **1** redundant row. Not a problem.
- Sampling bias of the crashes runs the RIGHT way (tail, not head).
- `released_at` is complete (0 missing) and is the correct boundary date.
- `release_size` is contemporaneous — not a leak.
- The model generalises to unseen packages at 5× floor. It is not
  memorising everything.
- `metrics.py` is correct.

### 21.8 Order of work

The eight-week plan in the slides should be replaced by this, in order.
Each of the first four both fixes a defect AND raises the headline.

1. F13 — freeze the holdout. Ten minutes; must precede everything else.
   **Done.** Frozen 25 Sep at 2026-08-04 (commit 7d0829c); the start moved
   to **2026-07-28** on 26 Sep (7c44fdd), by a counts-only rule committed
   before it was run (cead4a0). What is sealed, why it moved, and the
   post-freeze starting point: §22.
2. F1 + F5 — drop version strings, leak-free churn. Re-run §20. [better ×2]
   **Done 26 Sep, 99bd6e3; §23.** At fixed dates the lift over
   popularity FELL (median 3.22x → 2.38x), all of it F1's doing; F5 alone
   is close to neutral. The [better ×2] did not replicate.
3. F2 — graded relevance. Re-run.
   **Done 30 Sep; binary stays (§25.5).** Judged by a rule pushed
   before the run: graded won nDCG@20 with graded gains at 3 of 7
   dates, and its worst case rose by exactly the 0.25x tie margin.
4. F9 + F10 — rewrite both findings honestly against the new numbers.
   **Measured 30 Sep under rules fixed before the run (§26).**
   Deprecation turned round under `label_alias`; the U-shape comes down
   to a small rise at 1–5 and the collapse at 21+. The write-up and slides
   wording is §26.4.
5. F11 + F12 — bootstrap by group; report intervals and the 15,139 count.
   **Done 1 Oct (§27).** Beats popularity by more than its interval at
   7/7 cuts; the lift's size is uncertain by a factor of 3 to 5. The
   report and slides wording is §27.3.
6. F3 — evaluate the alias label; pick one.
   **Done 30 Sep, moved ahead of items 3–5; §24.** `label_alias`
   ships: worst-case lift 2.30x against `label`'s 1.91x.
7. F7 + F8 — tune the ensemble; add the linear baseline.
   **F8 done 2 Oct (§29.2): the trees missed the margin fixed in
   advance by 0.0001, and the U-shape claim is withdrawn; the line is
   now the strongest baseline. F7 done 2 Oct (§30.2): tuned ships,
   median lift 5.20x against 4.08x; its single split, sweep and
   ablation are §30.3.**
8. F16 + F17 — collapse echoes, flag prereleases; re-run.
9. F19 + F18 — retry the 149; chase numpy.
10. F20 + F21 — pin deps; test the metrics.
11. F6 + F14 — reporting: two regimes, group counts everywhere.
12. F15 — hand the `all_clear` state to the API. Then integrate.
   **Decided 9 Oct: the pipeline decides, after F1 is narrowed (§33).**
13. F22 + F24 — symbol age, days-since-previous-release. Re-run. (Likely [better].)
14. F23 — changelog TF-IDF. The plan's biggest skipped item.
15. F25 + F26 — the classifier comparison; one real-release story.
   *[10 Oct: F25 is now which ranker ships, against path length alone,
   which the model did not beat (§34.2). Its rule is §36.1. 11 Oct:
   path length alone ships (§36.2).]*
16. F28 + F29 (the API side) — real count on the frontend; move the API off Render or add keep-alive. Before any live demo.

Items 1–5 are about a week and turn the project from "good student
work" into something that survives a hostile reader.

Added 25 Sep, for the items in §21.9: F35 now; F30, F31 and F33 before
the next database load (done: loaded 25 Sep, see the end of §21.9); F32
with item 12; F34 with item 9; F37 with item 10; F36 to the API side alongside
item 16.

Added 26 Sep: F38 (§22.5) before item 2, so that item 2 is judged on a
sweep whose cut points are distinct measurements. **Done 26 Sep,
c037319; §22.6.**

Added 9 Oct: F39 (§31.2), module metadata ranked as breaking changes,
before the 30 Oct demo: it puts a copyright notice at the top of the
demo story's release. Its rule, fixed before the count: §32.1.
**Done 9 Oct (§32.3).** Found on the way, the same day: F40 (§32.3), a
cut date's lift can hinge on one release; with item 11.

Added 10 Oct: F1 narrowed at the API side's request (§33.1), before item 12's
database steps; F41, the path-length baseline (§34), in the same retrain;
F42, ties in PR-AUC (§35), measured in it, and the write-up moved to ties
averaged after it. **Retrained 10 Oct (§33.3).** F41's verdict (§34.2):
no difference the rule can see from path length alone, on either
measure, so item 15 (F25) moves up, with a rule of its own before
anything is fitted. F42 measured (§35.1): the lift over popularity rises
a little, median 4.44x to 4.73x. Found the same day: F43 (§33.3), a
retrain that changes a few rows moves a date's lift by up to 1.31x; with
item 15.

### 21.9 Found 25 Sep: what reaches the database, and which branch is real

A code review of `main` on 25 Sep, checked line by line against
`ml/db-writer` and against Neon. F30 and F31 were measured on the live
database the same day, and both were reproduced on a scratch Postgres
built from migrations 001–006 before anything was changed: same symptoms,
exactly.

**F30. The loader never loaded release statuses. [fixed 25 Sep, b75a347]**
Neon, 25 Sep: all 2,236 releases read `analysed`, n_changes 0. §14 built
`releases.csv` for exactly this, and nothing loaded it. A release that
changed nothing either said "analysed, 0 changes" or was not in the
database at all, so the newest release, if clean, answered 404
`not_tracked`. The loader now writes analysis_status and n_changes: from
changes.csv for every release with changes, and from releases.csv only
for packages where the two files agree exactly (same analysed releases,
same counts). Nothing is ever written as `analysed_clean` by guesswork.
`pre_release` and `dev_release` have no database value and are skipped;
the allowed values are read from the database's own CHECK constraint, so
a schema without migration 006 does not abort the load.

**F31. A re-load only refreshed `detail`. [fixed 25 Sep, b75a347]**
Neon: **18** breakage rows with inherited_by > 0; changes.csv: **647**.
Every column computed after a row's first load kept its first value,
inherited_by above all: the fold (§10) came after the 6 Sep load, and
migration 005 set every existing row to 0. A re-load now refreshes every
column the loader writes.

**F32. releases.csv and packages.csv come from one ingest run;
changes.csv from two.** releases.csv marks **939** releases `analysed`;
changes.csv has changes in **2,036** upgrades (§20), and there is exactly
one analysed release per upgrade with changes. The dry run of 25 Sep put
numbers on it. releases.csv agrees with changes.csv on **183** packages
(146 with changes, 37 that changed nothing), disagrees on **4** (boto3,
botocore, filelock, idna, each one release apart: the window moved
between runs), and has no rows at all for **164** of the 314 packages
with changes. packages.csv lists **187** packages, very likely the same
run.

The packages.csv half was the dangerous one. The loader built the package
table from packages.csv alone and writes releases and breakages only for
packages in that table, so the load would have written **10,006 of
23,268** breakage rows, silently. **Fixed 25 Sep:** every package in
changes.csv gets a row, and the loader says how many came from
changes.csv alone. Reproduced on the scratch Postgres first: the old
loader dropped the unlisted packages' rows, the new one wrote them all.

Still open: the statuses of the 164 packages' releases that changed
nothing. Only the other run's releases.csv can supply them. A fresh
ingest cannot, because the six-release window has moved since (§15.4)
and its releases.csv would disagree with the frozen changes.csv. Until
then those releases get `analysed` and a count where they changed
something. The **232** releases whose status nothing can establish get
no status from the loader, so they keep what the database has, and for
a new row that is the column's default: `analysed`, 0 changes. That is
the one place the site can still say "no changes" about a release nobody
compared. An `unknown` status value would end it; that is a migration,
and migrations are the API side's.

**F33. The API's sentences read `detail` keys the loader never wrote.
[fixed 25 Sep]** The changed-default sentence needs `old_value` and
`new_value`; the deprecation sentence needs `was_deprecated_in`. Neither
was written, so both fell back to "X changed in this release." and the
deprecation line never appeared. The values were already inside griffe's
message: `Parameter default was changed: ', ' -> ' -> '`. A default can
contain " -> " itself (that one is `sep=" -> "`), so every split point is
tried and kept only if both sides parse as Python expressions; exactly
one must survive, or nothing is claimed. `was_deprecated_in` is
version_from, the release that already carried the marker. The
deprecation itself may be older, so the accurate wording on the API side
is "already marked deprecated in". Checked end to end: loaded into the
scratch Postgres and rendered with the API's own `render()`. The
removed-base sentence was never broken: the API fills `base` from the
sub_target column.

**F34. run_usage.py's `ScanTimeout` subclasses `Exception`.** The retry
wrappers in download.py catch it and retry with the alarm already spent.
That is §2.8's bug, fixed in run_ingest.py with a `BaseException`
subclass and never carried over to the usage scan. Fix with item 9
(F19), which also needs failed packages to stop being marked done (§9.6).

**F35. `main` and `ml/db-writer` have diverged.** main's ML code stops at
6 Sep (merge base 38de42b). Every commit since (the fold, the alias
label, CV stopping, stability, the history features, releases.csv, the
holdout freeze, these loader fixes) exists only on ml/db-writer, which
lacks the API, migrations 005–006, tests and CI. The two branches
touch no file in common, and a trial merge on 25 Sep was clean. Anyone
reading main, a reviewer included, reads 6 Sep ML code. Fix: a pull
request from ml/db-writer into main. *[Re-checked 2 Oct: still a clean
merge; §28.6. Again 9 Oct, at 2493225: 52 commits and 47 files, none
under api/, web/, db/, tests/ or .github/, and still clean.]*

**F36. API, CI and web gaps (owner the API side).** Checked on main, 25 Sep:
- only 1 of the 4 contract endpoints exists; `POST /analyze`, which the
  25 Oct target needs, is missing;
- errors come back as `{"detail": ...}`; the contract says
  `{"error": {"code", "message"}}`;
- api/db.py and db/engine.py pass DATABASE_URL through unchanged
  (ml/db.py rewrites it to `+psycopg`), so the API works only while the
  Render secret already names the driver;
- a mistyped MODEL_VERSION silently falls back to usage ordering;
- "1 package in the ecosystem call it";
- CI runs the tests against the live database, and they depend on the
  fixture rows decisions.md plans to delete before the demo;
- pytest and its dependencies ship in api/requirements.txt;
- an unset NEXT_PUBLIC_API_URL shows up as "no record of X";
- README (duplicate heading, YOURUSERNAME, the Dockerfile's location),
  .env.example, the [date] placeholders and decision 7 against contract
  decision 11 in decisions.md, stale docs, CORS `*`.

**F37. Housekeeping.** A duplicate dict key in scripts/explore.py (line
54); unused imports in run_usage.py and stability.py; ml/contract.py
points at a renamed doc and a merged branch; ml/train and ml/eval are
empty. With item 10.

**F14 and F25, sharpened.** LambdaRank learns the order of changes inside
one upgrade and is never trained to compare scores across upgrades.
Pooled PR-AUC grades exactly that comparison, which makes the F25
classifier comparison matter more. No code change.

**The load, 25 Sep.** With F30, F31, F33 and the packages half of F32
fixed, the dry run predicted the package, release and breakage counts,
and the load and a query of Neon afterwards confirmed them:

| | before | after |
|---|---|---|
| breakage rows with inherited_by > 0 | 18 | **662** (the 647 in changes.csv, 15 from earlier loads) |
| release statuses | `analysed` on all 2,236 | analysed 2,915 · analysed_clean 636 · no_baseline 178 · analysis_failed 61 · yanked 37 · no_source 24 |
| packages written | 187 (first dry run) | 351 |
| breakage rows written | 10,006 (first dry run) | 23,267 |

The five statuses other than `analysed` match the dry run exactly.
`analysed` is 2,036 releases with changes, 232 of unknown status (F32),
and 647 releases from earlier loads that this one did not touch.

The breakage table now holds **27,900** rows: 23,267 from this load and
4,633 from earlier ones (packages this dataset does not cover, and rows
a re-analysis would no longer produce). Sorting the superseded from the
aged-out is what scripts/db_prune.py does (§13); not run yet. No
predictions were written, so a change loaded for the first time has no
model score until the next `--scores` load, after item 2's retrain.

## 22. The holdout, sealed, and moved once before anything used it (25–26 Sep)

Item 1 of the fix list (F13). This section records what is sealed, why
its start moved a week earlier the day after the freeze, a counting bug
the first post-freeze run exposed, and the numbers every later fix is
measured against. Everything here is a count or a dev-only score: no
model has been scored on the holdout, and data/holdout_ledger.csv does
not exist.

### 22.1 What is sealed

| | |
|---|---|
| rule | a version pair is holdout if its version_to was released on or after **2026-07-28** (`ml/holdout.py`) |
| frozen | 25 Sep at 2026-08-04 (7d0829c); start moved 26 Sep (7c44fdd) |
| size | **5,240 rows · 351 upgrades · 119 packages**, released 28 Jul – 19 Sep |
| fingerprint | **21f308721057** (the 25 Sep set was 3726748b8073) |
| pair list | data/holdout_manifest.csv, 351 pairs; the 25 Sep list is kept as data/holdout_manifest-20260925.csv |
| dev | 18,028 rows · 1,685 upgrades in features.csv |
| time order | 10 upgrades diff a release against one published after it; 1 crosses the start (a backport; KNOWN CROSSINGS in ml/holdout.py) |

Can it be measured at the end? The gates are the ones every stability
cut must pass: 30+ positives, and 10+ upgrades rankable at 10 and at 20.
Counted as built, and after the two fixes on the list that delete rows
(F1, item 2; F16, item 8), by `scripts/holdout_boundary.py`:

| label | as built | after F1 + F16 |
|---|---|---|
| `label` | 228 / 18 / 12 | 140 / 14 / 10 |
| `label_scoped` | 347 / 28 / 18 | 206 / 22 / 15 |
| `label_alias` | 406 / 25 / 16 | 263 / 18 / 13 |

(positives / rankable at 10 / rankable at 20.) Every label clears every
gate before and after, `label` exactly on the line at 20.

### 22.2 Why the start moved from 4 Aug to 28 Jul

The first build after the freeze sealed 4,671 rows (306 upgrades, 109
packages) and printed `label` as NOT FULLY MEASURABLE: its nDCG@20 would
average 8 upgrades. F1, next on the list, makes that worse. Counted after
F1 at the 4 Aug start:

- `label` falls from **110 positives to 38**. 72 of its 110 holdout
  positives are version strings: 65%, against 45% across the dataset
  (F1).
- **137 of the 306 upgrades** were nothing but a version bump, and vanish.

The start could still move: no model had been scored on the holdout and
no fix had run. Later, any move would be a choice made with results in
view. So the rule was written first and committed (cead4a0) before the
script that applies it was run:

> Move the start back only as far as it takes for every label to clear
> every gate, counted after F1 and F16, and never so far that the holdout
> holds more than 30% of the rows. A label that cannot clear them within
> that limit does not move the start; its short metrics are reported
> with their n, flagged.

Every label, because item 6 has not yet picked one, and a rule written
for one label would lean the exam toward it. After F1 and F16, because
they are the only fixes that delete rows and both land after the freeze.
30%, because dev must keep enough rows for the rest of the fix list; the
usual share for a test set is 20–30%.

The answer was **2026-07-28**, the latest start at which `label` clears
every gate (140 / 14 / 10). `label_scoped` and `label_alias` already
cleared them at 4 Aug. After F1 and F16 the holdout is 3,968 rows, 21.5%.
Run again under the new start, the script answers KEEP.

**One week carries much of the holdout's positives.** Moving the start
seven days added 45 upgrades and 569 rows as built, and **118 of
`label`'s 228 holdout positives** (after F1: 102 of 140; `label_scoped`
112 of 206; `label_alias` 114 of 263). The final PR-AUC under `label`
will lean on that week. precision@10 and nDCG@20 will lean on it much
less, because each upgrade counts once.

### 22.3 The first post-freeze sweep counted one split twice

`stability.py` places its seven cut points at quantiles of **rows**. A
release is many rows with one date, so when a single day holds more rows
than lie between two cut points, both land on it and produce the same
split, row for row: the same train half, test half, model and numbers.
In the first post-freeze sweep (4 Aug start), q=0.75 and q=0.80 both cut
at 5 Apr with the same 2,902 test rows. It printed "beats popularity at
7/7, median lift 2.01x" after measuring six splits: 6/6, median 2.04x.
The same line reached metrics.json.

Fixed in 7ef19af. A repeat is detected on the rows themselves, not on
the printed date (two cut points can differ in time of day and select
the same rows), kept in the stability file as a skipped row naming the
split it repeats, and counted by nothing downstream: not the write-up, not
train.py's notes, not the label-vs-label table. `scripts/test_stability.py`
pins it without fitting a model, and was broken five ways to watch it
fail: no check at all, a check on the printed date, a check on test size
rounded to ten rows, the repeat not marked skipped, and the header
counting every row.

At the new start the collisions are worse, and that is the data, not the
code: **7 cut points give 4 distinct splits.** 5 Apr holds **2,296** dev
rows (12.7%) and absorbs q=0.75, 0.80 and 0.85; 21 Jan holds **1,313**
(7.3%) and absorbs q=0.55 and 0.60. Of the four splits left, 23 Feb and
27 Feb differ by 58 test rows. See F38.

### 22.4 The starting point for the fix list

Dev rows only, `label`, 18 features, CV stopping. This is the "before"
that item 2 is measured against.

Single split at 5 Apr (train 15,695 rows, 2.99% positive; test 2,333,
6.94%):

| | PR-AUC | precision@10 (18 upgrades) | nDCG@20 (11 upgrades) |
|---|---|---|---|
| **model** | **0.304** | **0.139** | **0.610** |
| kind_prior (best baseline) | 0.131 | 0.111 | 0.222 |
| popularity | 0.128 | 0.083 | 0.093 |
| floor (positive rate) | 0.069 | | |
| semver (kill-date gate) | 0.056 | 0.083 | 0.093 |

2.3x the best baseline, 2.4x popularity, 4.4x the floor. Semver sits
**below the floor**: the order it imposes (major, minor, patch) runs
against the data in this window, because the releases it ranks first
hold proportionally fewer used changes.

Across the sweep's 4 distinct splits: lift over popularity **median
2.71x (2.37–2.98x)**, beats popularity 4/4 and semver 4/4, PR-AUC median
0.271 (0.259–0.304).

The model: CV folds chose [79, 36, 1, 2] trees, so its 20 trees are the
MIN_TREES clamp, not a choice (F7). is_version_string is 19.4% of gain
and package_churn 14.9%, the two things item 2 removes;
was_deprecated_before and bump have zero gain.

**This is not progress on §20.** It is the same model as the first
post-freeze run: the same 15,695 training rows, the same trees, the same
gain table to the decimal. Only the test half changed, when the week of
28 Jul left it. That one week, 569 rows holding 118 of the old test
half's 280 positives, moved every number:

| split | test rows | popularity PR-AUC | model PR-AUC | lift over popularity |
|---|---|---|---|---|
| 21 Jan, with the week → without | 7,734 → 7,165 | 0.124 → 0.095 | 0.291 → 0.259 | 2.34x → 2.73x |
| 23 Feb | 6,024 → 5,455 | 0.132 → 0.101 | 0.288 → 0.270 | 2.19x → 2.68x |
| 5 Apr | 2,902 → 2,333 | 0.158 → 0.128 | 0.317 → 0.304 | 2.01x → 2.37x |

Popularity did unusually well that week at every cut, so lift rose by
0.36–0.49x the moment the week left, and the best single-split baseline
flipped from popularity (0.158) to kind_prior (0.131). That week is now
in the holdout. Its scores were seen once, in a dev run with the pre-fix
model, before the move; it is recorded here so the write-up can say so,
and so that nothing is ever tuned toward it.

### 22.5 Still open from this section

**F38. The sweep's cut points follow rows, so the biggest release days
swallow them. [done 26 Sep, c037319; §22.6]** Two days hold a fifth of dev (§22.3), and seven cut
points measure about three windows. Which points collide also moves
whenever the row count does: it changed when 569 rows left dev. *Fix
(proposed):* place cut points at quantiles of upgrades, one date per
version pair, instead of rows, so a 2,296-row release counts once when
choosing where to cut. Decide on that reasoning before running it,
re-run §22.4 with it, and judge item 2 on the same sweep. Until then,
say "4 distinct splits", never "7 cut dates".

Also: the header of this file still describes the 14 Sep dataset; §20
and §22 are current. `artifacts/ranker.txt` is the §22.4 model, committed
with this section. metrics.json stays local, and nothing new was loaded
into Neon.

### 22.6 F38 done: the sweep on upgrades, and the starting point for item 2

c037319. The same dev rows, the same model code and the same gates; only
where the seven cut points fall changed. They are now quantiles of
upgrades (one date per version pair), and `scripts/test_stability.py`
case 4 pins the difference: one 600-row release among 200 small ones
takes all seven cut points over rows and one vote over upgrades.

| cut | test rows | floor | trees | rankable at 10 | PR-AUC | popularity | lift |
|---|---|---|---|---|---|---|---|
| 2025-09-29 | 11,006 | 0.028 | 20 | 35 | 0.199 | 0.062 | 3.22x |
| 2025-11-28 | 10,649 | 0.026 | 20 | 33 | 0.192 | 0.059 | 3.24x |
| 2026-01-13 | 8,642 | 0.029 | 23 | 28 | 0.257 | 0.062 | 4.18x |
| 2026-02-27 | 5,397 | 0.038 | 20 | 21 | 0.272 | 0.091 | 2.98x |
| 2026-03-29 | 4,994 | 0.034 | 32 | 20 | 0.334 | 0.110 | 3.05x |
| 2026-04-24 | 2,105 | 0.062 | 20 | 17 | 0.356 | 0.108 | 3.31x |
| 2026-05-18 | 1,576 | 0.072 | 37 | 13 | 0.325 | 0.115 | 2.82x |

- **7 distinct splits**, where the same seven quantiles over rows gave 4.
  None was skipped; the latest still has 13 rankable upgrades.
- The cut dates now run 29 Sep 2025 – 18 May 2026 (over rows: 21 Jan –
  5 Apr 2026). Older releases are smaller, so the early cuts are early in
  time and train on only 39% of the rows (7,022 at 29 Sep); the latest
  tests on 9%.
- Lift over popularity **median 3.22x (2.82–4.18x)**, beats popularity
  7/7 and semver 7/7. PR-AUC median 0.272 (0.192–0.356).
- The script warns that the PR-AUC spread exceeds half the median. That
  spread is mostly the floor moving, 0.026 to 0.072 (2.7x) across the
  cuts; lift is the number that compares across them.

**3.22x against §22.4's 2.71x is not an improvement.** The same model
code on the same rows, measured over different windows: seven instead of
four, five of them earlier than any cut before. Neither number is quoted
against the other.

**The starting point for item 2**, the numbers item 2 is judged against:
the sweep above (7/7, median lift 3.22x, 2.82–4.18x), and the single
split at 5 Apr, unchanged because `build.py` makes it, not the sweep:
PR-AUC 0.304, 2.3x kind_prior, precision@10 0.139 over 18 upgrades,
nDCG@20 0.610 over 11.

**For F7, found on the way.** `cv_tree_count` places its four validation
windows at row quantiles inside train (0.40, 0.55, 0.70, 0.85, 1.00).
At the 5 Apr split, the newest window (the top 15% of train, about 2,355
rows) is about 97% the 2,296 rows dated 5 Apr, and chose 2 trees; the
0.55–0.70 window is about 56% the 1,313 rows dated 21 Jan, and chose 36;
the window that chose 1 tree has no such day in it. So one crowded day is
at most part of why the folds disagree ([79, 36, 1, 2]), not the whole
of it. Spacing the folds by upgrades is F38's fix applied to F7, and it
waits for item 7, because it changes every model's tree count.

## 23. Item 2: version strings out (F1), churn from the past only (F5) (26 Sep)

99bd6e3, with `scripts/test_features.py`. Both fixes are right on their
own terms: F1 removes rows that are not breaking changes, and F5 removes
a feature that could see the future. Neither was kept or dropped for what
it did to the score, and the score went down.

### 23.1 What changed in the data

- F1 dropped 1,769 version-string rows, 383 of them positive under
  `label` (45% of its positives). **868 of the 2,036 upgrades (43%) held
  nothing else**, and are gone: in those releases griffe found no
  breaking change except the version constant. They are clean releases,
  which is exactly F15's all_clear state; after F1 the site can say so
  for them (the API side).
- Dev: 16,628 rows in 977 upgrades. The single split still cuts at 5 Apr:
  train 14,673 rows (1.87% positive), test 1,955 (3.17%). 100 of that
  test half's 162 `label` positives had been version strings.
- Holdout: 4,871 rows, 191 upgrades, 91 packages (fingerprint
  9b524ece19cf). The frozen list reads 191 of 351 still there, 160
  emptied by F1, none added, as §22.1 projected, and every label still
  clears every gate (`label` 140 / 14 / 10). holdout_boundary.py: KEEP.
- The one backport that crossed the holdout start was a version-bump-only
  upgrade; time order now reads 7 upgrades, 0 across.
- package_churn's share of gain fell from 14.9% to 9.3% once it stopped
  counting later releases.

### 23.2 Before and after, on the same seven windows

§22.6's sweep against the same seven dates after item 2
(`stability.py --at`, d19a3bf):

| cut | lift before → after | floor | model ÷ floor | popularity ÷ floor | rankable at 10 |
|---|---|---|---|---|---|
| 2025-09-29 | 3.22x → 2.21x | 0.028 → 0.013 | 7.2 → 5.9 | 2.2 → 2.7 | 35 → 25 |
| 2025-11-28 | 3.24x → 2.40x | 0.026 → 0.013 | 7.3 → 6.7 | 2.3 → 2.8 | 33 → 23 |
| 2026-01-13 | 4.18x → 2.13x | 0.029 → 0.014 | 8.8 → 5.6 | 2.1 → 2.7 | 28 → 19 |
| 2026-02-27 | 2.98x → 3.10x | 0.038 → 0.017 | 7.2 → 8.2 | 2.4 → 2.6 | 21 → 14 |
| 2026-03-29 | 3.05x → 1.24x | 0.034 → 0.015 | 9.7 → 5.1 | 3.2 → 4.1 | 20 → 13 |
| 2026-04-24 | 3.31x → 3.18x | 0.062 → 0.030 | 5.7 → 6.6 | 1.7 → 2.1 | 17 → 11 |
| 2026-05-18 | 2.82x → 2.38x | 0.072 → 0.036 | 4.5 → 4.6 | 1.6 → 1.9 | 13 → 10 |

- Lift over popularity fell at 6 of the 7 dates: **median 3.22x → 2.38x**,
  worst 2.82x → **1.24x** (29 Mar). It still beats popularity 7/7 and
  semver 7/7.
- Two things moved, and the last columns separate them. The model fell
  relative to chance (median 7.2x → 5.9x the floor), and popularity ROSE
  relative to chance at all seven dates (median 2.2x → 2.7x). F1's note
  in §21 read the version strings as propping popularity up; on this
  data they were diluting it.
- nDCG@20, median over the cuts, 0.58 → 0.42; precision@10 0.153 → 0.150.
- The single split, cut at 5 Apr in both runs: PR-AUC 0.304 → 0.161, on
  a floor of 0.069 → 0.032; lift over popularity 2.37x → 2.36x, over
  kind_prior 2.32x → 2.16x; 4.4x → 5.1x the floor.

**The audit's prediction did not hold.** §21 marked both fixes [better]:
F1 1.78x → 2.88x and F5 1.78x → 2.02x, measured on §20's setup (a split
at 13 Jun, cuts reaching into what is now the holdout, and the leak still
in every row). On the frozen dev set, at fixed dates, together they lower
the lift at six dates of seven. Which of the two did it is §23.4.

### 23.3 What is now thin, and where it points

- Under `label` the sweep's test halves hold 48–138 positives and 10–25
  rankable upgrades per cut; the latest sits exactly on the gate. The
  single split's nDCG@20 averages 8 upgrades, under the gate, and is not
  quoted; its precision@10 averages 12.
- `label_alias` keeps far more: 154 positives in the single split's test
  half against `label`'s 62. With `label` this thin, item 6 (F3) may need
  to come before items 3–5.
- CV chose [11, 2, 7] trees, from three folds rather than four, because
  the validation slice is now 0.41% positive (12 in 2,909 rows). The
  model's 20 trees are still the clamp (F7).
- Gain after item 2: name_length 21.5%, release_size 16.1%, package_rank
  15.5%, module_depth 11.5%, package_churn 9.3%, kind 8.7%, then the
  tail; bump at zero.

### 23.4 Which half of item 2 moved the lift: F1

F1 and F5 went in together. `scripts/item2_effects.py` (d3bfb3e) builds
the pipeline four ways from the same labelled.csv (neither fix, F1 only,
F5 only, both) and runs each at the seven dates above. It checks itself,
and on the real data both checks passed: "neither" reproduced §22.6's
sweep and "both" the `--at` run, lift for lift. So the two middle
columns are the real pipeline with one fix each.

| cut | neither | F1 only | F5 only | both |
|---|---|---|---|---|
| 2025-09-29 | 3.22x | 1.62x | 3.49x | 2.21x |
| 2025-11-28 | 3.24x | 2.29x | 3.01x | 2.40x |
| 2026-01-13 | 4.18x | 1.31x | 3.02x | 2.13x |
| 2026-02-27 | 2.98x | 3.48x | 3.09x | 3.10x |
| 2026-03-29 | 3.05x | 2.27x | 3.04x | 1.24x |
| 2026-04-24 | 3.31x | 3.36x | 3.48x | 3.18x |
| 2026-05-18 | 2.82x | 2.87x | 3.18x | 2.38x |
| **median** | **3.22x** | **2.29x** | **3.09x** | **2.38x** |
| worst | 2.82x | 1.31x | 3.01x | 1.24x |

- **F1 is the drop.** Alone it takes the median from 3.22x to 2.29x and
  the worst cut to 1.31x, lower at four dates and level or higher at
  three. It accounts for all of item 2's fall in the median.
- **F5 is close to neutral.** Alone: median 3.22x → 3.09x, but its worst
  cut is better (2.82x → 3.01x) and its range much narrower (3.01–3.49x
  against 2.82–4.18x). A model that no longer sees the future is less
  often lucky and never as unlucky. That is the direction F5's audit
  note reported (its minimum lift rose); its median gain did not appear.
- Single cuts swing hard between variants (29 Mar: 3.04x with F5 alone,
  2.27x with F1 alone, 1.24x with both), which is §5.6 again: read the
  medians, never a cut.

**What it means.** The version strings were an easy win the model could
take and popularity could not. is_version_string was the model's top
feature, and once those rows left, popularity's multiple of the floor
rose at every date (§23.2): they had been diluting it. On this dataset
they were worth about 0.9x of the 3.22x median. Every lift quoted before item 2 included them, §1's and
§20's among them, and the slides and report still quote §20. On breaking
changes alone, `label` beats popularity by a **median 2.38x at these
dates, 1.24x at the worst**. That is the number to build on, and the one
item 4 rewrites the findings against.

### 23.5 The starting point for item 3

- The sweep after item 2, on its own quantile dates (F1 removed 708 dev
  upgrades, and every date moved): 2025-08-07, 2025-10-06, 2025-12-03,
  2026-01-18, 2026-03-02, 2026-04-02, 2026-05-04. Beats popularity 7/7,
  median lift 2.47x (1.91–3.01x). Item 3 (F2) changes what the ranker
  trains on, not which rows exist, so these dates should hold; run its
  sweep with `--at` them to be sure.
- The single split, 5 Apr: PR-AUC 0.161 against a floor of 0.032,
  kind_prior 0.075 (best baseline), popularity 0.068, precision@10 0.150
  over 12 upgrades.
- `artifacts/ranker.txt` is this model: 17 features.

## 24. Item 6, moved up: `label_alias` ships (29–30 Sep)

Taken ahead of items 3–5 for the reason §23.3 gave. After F1, `label` is
at the edge of measurable (the single split's nDCG@20 rests on 8
upgrades), and items 3 and 5 produce numbers for one label; done on
`label` first, they would have had to be done again.

### 24.1 The rule, fixed before the run

- The contest is `label` against `label_alias`, as F3 frames it.
  `label_scoped` is measured and reported but cannot ship: a large share
  of its extra positives have no import statement behind them (§9.3), and
  its labels can be flipped by holdout rows (KNOWN CROSSINGS in
  ml/holdout.py).
- The label with the better worst-case lift over popularity (lift_MIN),
  on the cut dates both are measured on, ships. That is the rule §1 and
  §15.1 settled; lift is each label's model over the same label's
  popularity baseline, because raw PR-AUC is not comparable across labels
  (each one's floor is its own positive rate).
- If the two worst cases are within 0.25x, this sweep cannot tell them
  apart, and `label_alias` ships: its positives are import paths griffe
  can show, and it has more of them to measure with.

### 24.2 The result

`stability.py --all-labels`, the seven cut dates of §23.5. No label was
skipped at any cut, so all three sat the same seven exams.

| cut | `label` | `label_scoped` | `label_alias` |
|---|---|---|---|
| 2025-08-07 | 2.29x | 4.00x | 4.42x |
| 2025-10-06 | 2.79x | 4.71x | 4.86x |
| 2025-12-03 | 2.99x | 3.79x | 5.70x |
| 2026-01-18 | 2.47x | 4.76x | 4.02x |
| 2026-03-02 | 1.91x | 2.90x | 3.01x |
| 2026-04-02 | 1.95x | 2.34x | 4.08x |
| 2026-05-04 | 3.01x | 2.13x | 2.30x |
| **worst** | **1.91x** | 2.13x | **2.30x** |
| median | 2.47x | 3.79x | 4.08x |
| test positives per cut | 50–146 | 90–355 | 139–310 |
| rankable at 10 per cut | 10–26 | 12–31 | 15–35 |

**`label_alias` ships.** Its worst case beats `label`'s by 0.39x, more
than the 0.25x margin, so it wins by the rule itself and not the
tie-break. Every label beats popularity at 7/7 and semver at 7/7. The
script's "median lift does NOT separate these" concerns `label_scoped`
and `label_alias` (3.79x against 4.08x); `label_scoped` was out before
the run, and its worst case is lower anyway.

### 24.3 The shipped numbers

The sweep, `label_alias`: beats popularity 7/7 and semver 7/7, lift
median **4.08x (2.30–5.70x)**, PR-AUC median 0.234 (0.170–0.283), floor
0.028–0.086.

The single split at 5 Apr (train 14,673 rows, 3.11% positive; test 1,955,
7.88%):

| | PR-AUC | precision@10 (17 upgrades) | nDCG@20 (11 upgrades) |
|---|---|---|---|
| **model** | **0.232** | **0.253** | **0.550** |
| kind_prior (best baseline) | 0.122 | 0.224 | 0.436 |
| popularity | 0.112 | 0.176 | 0.255 |
| semver (kill-date gate) | 0.090 | 0.176 | 0.255 |
| floor (positive rate) | 0.079 | | |

1.9x the best baseline, 2.1x popularity, 2.9x the floor.
*[2 Oct: the best baseline is now the line, a logistic regression on
the same features, at PR-AUC 0.191, and the model is 1.22x it (95%
interval 0.96–1.55). "1.9x the best baseline" is withdrawn; §29.2.]*
The single split's 2.08x over popularity is **below every cut of the
sweep** (the
lowest is 2.30x): one more window, and the reason the sweep's range, not
a single split, is what gets quoted.

The model: CV folds chose [2, 46, 10] trees, so the 20 is still the
clamp (F7). public_depth leads the gain table at 18.3%, reachability
again (§9.4), then release_size 17.2%, name_length 17.0%, package_rank
10.5% and kind 9.6%; inherited_by and bump at zero.

The holdout can measure it: 263 positives, 19 upgrades rankable at 10 and
13 at 20 as built (§23.1).

### 24.4 What changed

- train.py, baselines.py and ablate.py default to `label_alias`, as
  stability.py, final_eval.py, label_blindspot.py and fold_effect.py
  already did. item2_effects.py keeps `label`: the result it re-measures
  was about `label`. test_holdout.py now names `label` for the one check
  whose fixture file is `label`'s, so no test depends on a default.
- `artifacts/ranker.txt` is the `label_alias` model; metrics.json (local)
  reads `lambdarank-label_alias`.
- `label` stays everywhere as a column and an option, and §23 stays as
  written: it is the record of what the version strings did.

### 24.5 The starting point for item 3

- The sweep above for `label_alias`, on the dates of §23.5: median 4.08x,
  2.30–5.70x, 7/7.
- The single split above.
- Item 3 (F2) grades relevance by how many packages use a change. For
  `label_alias` that count is alias_user_count, the one the label is
  built from. It changes what the ranker trains on, not the rows, so it
  is judged at these same dates.

## 25. Item 3: graded relevance (F2). Binary stays, by a rule fixed before the run (30 Sep)

§25.1–25.4 were written and committed before any graded model was fitted
on the real data (026475f, pushed 30 Sep at 20:11, before the run). The
only graded fits before then were on the synthetic fixtures the tests
build. The result is §25.5.

### 25.1 What changes, and what does not

- `--relevance graded` (train.py, stability.py, final_eval.py, ablate.py)
  changes what lambdarank is taught. `binary`: every positive is worth
  the same, so one package using a change counts as much as forty.
  `graded`: a positive gets a grade by how many packages use it, read
  from the count its label is built from (`alias_user_count` for
  `label_alias`).

  | packages using the change | grade | gain |
  |---|---|---|
  | none (a negative) | 0 | 0 |
  | 1 | 1 | 1 |
  | 2 to 6 | 2 | 3 |
  | 7 to 19 | 3 | 7 |
  | 20 or more | 4 | 15 |

  The grade is ceil(ln(1 + n)), a log scale because one user against
  five matters more to the ranking than 100 against 104. The gain is
  2^grade − 1, LightGBM's default and the usual nDCG gain: when the
  ranker decides what goes first, a change 20 or more packages use
  counts 15 times one that a single package uses.
- What stays: the rows, the 17 features, the baselines, the CV scheme
  and its 20-tree clamp (F7), and the 0/1 label. The label still decides
  which rows are positive, the skip gates, PR-AUC, precision@10 and
  nDCG@20, so binary and graded sit the same exams. Under graded, each
  CV fold stops on graded nDCG@10, the target it is fitting.
- `binary` stays the default until the rule below says otherwise
  (`SHIPPED_RELEVANCE` in train.py, which all four scripts read). With
  `binary`, every output is what it was before item 3, checked on the
  test fixture against the pushed code: the same stability numbers, the
  same ranker.txt byte for byte, the same ablation table and the same
  holdout ledger row. What is added: two columns in the stability file
  (`relevance`, and the measure below), `relevance=binary` in
  model_run's notes, and a few printed lines.
- A graded model is written as its own model_run version,
  `lambdarank-label_alias-graded`, so loading it never overwrites the
  binary row. train.py quotes a stability range only from a sweep whose
  models were taught the same way (each row now says its relevance).
- One new measure: **nDCG@20 with graded gains**. The same upgrades as
  nDCG@20 (a positive, and more than 20 changes), with each change's
  gain 1, 3, 7 or 15 instead of 1. Plain nDCG@20 cannot see the order
  among positives: "the change 25 packages use, then the one a single
  package uses" and the reverse score the same. This is what graded
  training aims at. stability.py records it for every model, binary or
  graded (`ndcg_20_graded`), and train.py and final_eval.py print it.
- Tested by `scripts/test_relevance.py` (seven cases, on the synthetic
  fixture) and a sixth case in `test_stability.py`. Among them: every fit
  each script makes under `graded` is watched at LightGBM itself, and the
  rule is tested at each of its edges. Every guard was also broken on
  purpose, one at a time, 21 breaks in all: the refit, the CV folds, the
  validation rows, the early check, the grade edges, each script's
  pass-through under both stopping rules, the row stamp, the version
  name, the sweep file name, the metric, and both of the rule's
  thresholds. Each break turned at least one check to FAIL.

### 25.2 How it is judged

`scripts/item3_relevance.py` fits both on `label_alias` at the seven cut
dates of §23.5, where §24 measured the model that ships, and compares
them date by date. It checks itself first: the binary run must reproduce
§24.2's `label_alias` column (4.42, 4.86, 5.70, 4.02, 3.01, 4.08,
2.30x) exactly, or it prints no verdict.

### 25.3 The rule

Graded ships only if both of these hold:

1. **It loses nothing that matters.** Its worst lift over popularity
   across the seven dates is at most 0.25x below binary's (at least
   2.05x, if binary reproduces 2.30x), and it beats popularity at all
   seven.
2. **It wins clearly somewhere.** Its worst lift is more than 0.25x
   above binary's (above 2.55x), or its nDCG@20 with graded gains is
   higher than binary's at 6 or more of the 7 dates (a tie, to four
   places, is not higher).

Otherwise binary stays, and graded remains an option in the code.

Why these numbers:

- 0.25x is §24.1's margin: two worst cases closer than that are more
  than this sweep can tell apart. Graded may cost that much on the ship
  metric and still ship, because the ship metric cannot see what graded
  is for. Losing more than that is a real loss.
- 6 of 7: a coin would come up 5 or more of 7 about one time in four,
  and 6 or more about one time in sixteen. The seven dates share most of
  their data, so that is a floor on how often chance could do it, not a
  p-value.
- precision@10 and plain nDCG@20 are printed beside the rule and are not
  in it. Graded training moves weight from "any positive above the
  negatives" to "the widest positives first", so those two can move
  either way for reasons that are the point of the change. The ship
  metric in part 1 already guards the overall ranking.

### 25.4 What each outcome leads to

- **Graded ships.** `SHIPPED_RELEVANCE` becomes `"graded"`, one line.
  Then `stability.py --relevance graded` for the range train.py quotes,
  and train.py for the graded ranker.txt. The write-up quotes nDCG@20 with
  graded gains beside the three headline numbers.
- **Binary stays.** Nothing ships. The option and the new measure stay
  in the code.

Either way the table and the verdict go into §25.5, and item 4 (F9 and
F10, the two findings rewritten) comes next.

### 25.5 The result: binary stays

`scripts/item3_relevance.py`, run 30 Sep straight after the rule was
pushed. Self-check passed: the binary sweep reproduced §24.2 lift for
lift.

The grades, over the 611 dev positives under `label_alias`:

| packages using the change | grade | positives | share |
|---|---|---|---|
| 1 | 1 | 272 | 44.5% |
| 2 to 6 | 2 | 262 | 42.9% |
| 7 to 19 | 3 | 47 | 7.7% |
| 20 or more | 4 | 30 | 4.9% |

At the seven dates of §23.5:

| cut | lift, binary | lift, graded | nDCG@20 graded gains, binary | graded | change |
|---|---|---|---|---|---|
| 2025-08-07 | 4.42x | 4.01x | 0.5684 | 0.4992 | −0.0692 |
| 2025-10-06 | 4.86x | 5.64x | 0.5384 | 0.5483 | +0.0099 |
| 2025-12-03 | 5.70x | 6.01x | 0.5084 | 0.5064 | −0.0020 |
| 2026-01-18 | 4.02x | 5.03x | 0.5110 | 0.4776 | −0.0334 |
| 2026-03-02 | 3.01x | 2.95x | 0.4888 | 0.5336 | +0.0448 |
| 2026-04-02 | 4.08x | 3.91x | 0.5839 | 0.5290 | −0.0549 |
| 2026-05-04 | 2.30x | 2.55x | 0.5730 | 0.6242 | +0.0512 |
| **worst** | **2.30x** | **2.55x** | | | |
| median | 4.08x | 4.01x | 0.5384 | 0.5290 | |

Medians of the other numbers: PR-AUC 0.2344 binary, 0.2491 graded;
precision@10 0.2800 and 0.2686; nDCG@20 0.5592 and 0.5630. Trees:
graded's CV chose 49 and 40 at the two earliest dates, where binary sat
at the 20-tree clamp; at the other five, both chose between 20 and 36.

The rule, part by part:

1. Loses nothing that matters: **yes**. Worst lift 2.55x, above the
   2.05x floor, and it beats popularity at 7/7.
2. Wins clearly somewhere: **no**. Its worst lift is 2.55x against a bar
   of more than 2.55x: exactly the 0.25x margin, which the rule counts
   as a tie, because §24.1 set 0.25x as the gap this sweep cannot
   resolve. Its nDCG@20 with graded gains is higher at 3 of 7 dates,
   and its median on that measure is lower, 0.5290 against 0.5384.

**Binary stays.** `SHIPPED_RELEVANCE` is unchanged, so is ranker.txt, and
the numbers of §24.3 are still the shipped ones. `--relevance graded`
stays in the code as an option, and every sweep keeps recording
`ndcg_20_graded`.

What this says:

- Graded training did not do what it is for. On the one measure it aims
  at, it won 3 dates and lost 4, by as much as 0.07. On lift it won 4 and
  lost 3. Two coin-flip patterns are not an improvement.
- The worst case landed exactly on the line. Had the rule been written
  after the run, "graded raised the worst case by 0.25x" would have
  been an easy sentence to write. It was written before, and it says
  that is a tie.
- F2 called graded relevance "the single biggest modelling change
  available". It is the second audit expectation in a row that did not
  replicate on the frozen dev set, after item 2's [better ×2] (§23).
  Audit predictions made on §20's setup are hypotheses, not results.
- Possible reasons, not tested: 87% of positives are grade 1 or 2, so
  most of the time the only thing graded training can learn is "one
  package against a handful", and there are 30 grade-4 positives in all
  of dev. How widely a change is used is a property of downstream code,
  which none of the 17 features describes.

## 26. Item 4: the write-up's two findings, measured again (F9, F10)

### 26.1 What is measured, and the wording rules, fixed before the run

Written and committed before `scripts/item4_findings.py` was first run
on the real data.

The two findings the write-up and slides carry are §20.2's:

- **Deprecation.** A symbol deprecated before it was removed is used
  downstream 3.60% of the time, against 3.69% for the rest, over 278
  rows: "zero signal".
- **Earlier breaks in the module**, U-shaped: 2.58% with none, 8.21% and
  8.69% with 1–5 and 6–20, 0.25% with 21 or more. "Middle buckets are
  3.2–3.4x the quiet bucket."

The audit found both saying more than the data can. F9: 278 rows with
10 positives cannot tell "no effect" from two points either way. F10:
the middle peak was mostly version strings; without them the middle
buckets were 3.92% and 2.76% against 2.30%, and what held was the
collapse at 21+.

How they are measured now:

- **Dev rows only** (`features.csv`). Version strings are already gone
  (F1), and the holdout stays sealed: these are descriptive numbers, but
  they read labels, so the holdout's labels stay out of them too.
- **Once per change**, a symbol in one upgrade, not once per row. A
  symbol's parameter rows share its label, so counting rows counts one
  observation several times (F12).
- **95% intervals from 2,000 resamples of whole upgrades.** The changes
  in one release tend to be used or ignored together, so the upgrade is
  the unit that can be treated as independent. Resampling changes would
  give intervals narrower than the data supports.
- **Both labels**: `label_alias`, which ships and which the rewritten
  findings quote, and `label`, which §19 and §20 used, so each old
  number has a like-for-like successor.
- §19.2's buckets: 0 | 1–5 | 6–20 | 21+. The gain shares come from the
  shipped model's `artifacts/importance.csv`, checked against
  `metrics.json` to be `lambdarank-label_alias`.

The wording rules:

1. **Deprecation.** If the interval for the difference (deprecated minus
   the rest) contains 0, the finding is "no detectable difference",
   stated with the range of differences the data cannot rule out. If it
   excludes 0, the finding says which way and by how much, with the
   interval.
2. **The middle peak** ("moderate churn raises the rate") is claimed
   only if 1–5 or 6–20 is above the 0 bucket with an interval that
   excludes 0.
3. **The collapse** ("modules with 21+ earlier breaks are almost never
   used") is claimed only if 21+ is below all other changes with an
   interval that excludes 0.

The write-up and slides say only what these rules allow, with each rate's
interval and its count of changes beside it.

Tested by `scripts/test_findings.py`, five cases, among them that the
intervals come out wide when one release decides a rate, against a
control that resamples changes. Each guard in the script was broken on
purpose, eight breaks in all, and each turned a check to FAIL.

### 26.2 The result

`scripts/item4_findings.py`, run 30 Sep straight after the rules were
pushed (0a3b316). The 16,628 dev rows are 9,946 changes in 977 upgrades.

**Deprecated before it was removed**

| | changes | used | rate | 95% interval |
|---|---|---|---|---|
| `label_alias`, deprecated | 215 | 22 | 10.23% | 5.04–18.98% |
| `label_alias`, not deprecated | 9,731 | 434 | 4.46% | 3.53–5.56% |
| **difference** | | | **+5.77 points** | **+0.58 to +14.33** |
| `label`, deprecated | 215 | 8 | 3.72% | 0.63–9.57% |
| `label`, not deprecated | 9,731 | 287 | 2.95% | 2.20–3.87% |
| difference | | | +0.77 points | −2.49 to +6.38 |

Rule 1: under `label_alias` the interval excludes 0, so the finding
says which way: deprecated changes are used downstream **more** often,
not less. Under `label` there is no detectable difference.

**Earlier breaks in the same module**, `label_alias`

| earlier breaks | changes | used | rate | 95% interval | against 0 earlier breaks |
|---|---|---|---|---|---|
| 0 | 7,018 | 306 | 4.36% | 3.30–5.53% | |
| 1–5 | 1,504 | 108 | 7.18% | 5.04–9.62% | 1.65x (1.10–2.45) |
| 6–20 | 930 | 41 | 4.41% | 2.09–9.27% | 1.01x (0.45–2.21) |
| 21+ | 494 | 1 | 0.20% | 0.00–1.14% | 0.05x (0.00–0.26) |

Under `label`: 2.59%, then 5.19% (2.00x, 1.19–3.23), 3.66% (1.41x,
0.58–3.32) and 0.20% (0.08x, 0.00–0.46).

Rule 2, the middle peak: supported under both labels, by 1–5 alone.
Rule 3, the collapse: supported under both. Under `label_alias`, 21+
sits 4.61 points below all other changes (−5.74 to −3.44).

Gain shares in the shipped model (`lambdarank-label_alias`):
`was_deprecated_before` 0.1%, rank 14 of 17; `prior_breaks_in_module`
5.0%, rank 8.

### 26.3 What changed, and why

**Deprecation turned round.** §19.1 and §20.2 called it a dud: 3.60%
against 3.69%. Three things moved it.

1. **Version strings.** §20.2's "not deprecated" group held the version
   strings: 1,769 rows in that file, 21.65% positive, when everything
   else was 2.21% (F1). That is what lifted it to 3.69%. Counted per row
   today, without them, it is 3.58% under `label_alias` and 2.00% under
   `label`.
2. **The label.** 14 of the 22 used deprecated changes are found only
   through an alias path (22 under `label_alias`, 8 under `label`).
   Under the exact join they looked unused.
3. **The counting.** Per change, with upgrades resampled, the interval
   is as wide as 215 changes with 22 used can support. Its lower end,
   +0.58 points, is close to 0. The direction is the finding; the size
   is known only to lie somewhere between half a point and fourteen.

A possible reason, not tested: maintainers deprecate what people use
and simply delete what nobody does, so a deprecation marks a used API.

The model gives the feature 0.1% of its gain. A difference in the data
and a feature the model can use are different things: 215 of 9,946
changes carry the flag (2.2%).

**The U-shape mostly goes; the collapse holds.** The rise with moderate
churn is at 1–5 earlier breaks only, 1.65x the quiet modules, not
§20.2's 3.2–3.4x, and at 6–20 there is no detectable rise. Per row,
6–20 reads 8.42%; per change, 4.41%: a few used symbols with many
parameter rows made that bucket (F12). The collapse is the robust part:
of 494 changes in modules with 21 or more earlier breaks, one is used.

### 26.4 The two findings, as the write-up and slides should now say them

The write-up and slides quote §20.2 today. These replace it, in
`label_alias`'s numbers, per the rules of §26.1.

**Finding 1, deprecation.**

> A deprecation warning did not make the break safer. Under the label
> BreakRank ships, breaking changes to symbols that had been deprecated
> were used downstream more often than other breaking changes: 10.2% of
> 215 deprecated changes (95% interval 5.0–19.0%) against 4.5% of 9,731
> others (3.5–5.6%), a difference of +5.8 points (+0.6 to +14.3). The
> interval is wide, so the size is uncertain; the direction is the
> opposite of the expectation that a warning lets users migrate first.
> Under the stricter exact-path label the difference is not detectable
> (+0.8 points, −2.5 to +6.4). Each symbol counts once per upgrade, and
> the intervals resample whole upgrades.

**Finding 2, earlier breaks in the module.**

> Breaking changes in modules that had already broken 21 or more times
> are almost never used downstream: 1 of 494 (0.2%, 95% interval
> 0.0–1.1%), against 4.4% (3.3–5.5%) in modules with no earlier breaks.
> Modules that break this often are most likely being refactored
> wholesale. Moderate churn raises the rate only a little: 7.2% with 1
> to 5 earlier breaks, 1.65 times the quiet modules (1.10–2.45); with 6
> to 20 there is no detectable difference.

For a slide:

- Deprecated before the break: used **more** downstream, not less. 10.2%
  against 4.5%; +5.8 points (95% CI +0.6 to +14.3), 215 changes.
- Modules with 21+ earlier breaks: 1 of 494 changes used (0.2%).
  1–5 earlier breaks: 1.65x the quiet modules (1.10–2.45).

## 27. Item 5: intervals on the headline numbers, and changes counted (F11, F12)

### 27.1 What is added, and how it is read, fixed before the run

Written and committed before the scripts below were run on the real data
with intervals.

- **Every headline number gets a 95% interval**: PR-AUC for the model
  and for popularity, the lift over popularity, precision@10 and
  nDCG@20. From 2,000 resamples of the test half's upgrades (version
  pairs), every row of an upgrade kept together (`metrics.intervals`).
- **What an interval is here**: how far the number would move on
  another draw of upgrades to test on, with the models held fixed. It is
  not how far it moves with another training set, and not the spread
  across cut dates, which stability.py's range already shows. The two
  are different questions, and the write-up names which it quotes.
- **Upgrades, not rows** (F12). A symbol's parameter rows share one
  label, and a release's changes tend to be used or ignored together,
  so resampling rows would make every interval narrower than the data
  supports. On the test fixture, with how well the model does decided
  upgrade by upgrade, resampling rows gave an interval a third as wide.
- **Where**: train.py prints them for the single split and writes
  `pr_auc_95` and `lift_95` into model_run's notes. stability.py writes
  each cut's `lift_lo`, `lift_hi` and PR-AUC interval, and counts the
  cuts where the lift's interval clears 1.0x; train.py quotes that
  count. final_eval.py prints them for the holdout and puts them in its
  NOTES block, not in the ledger, whose columns stay as they are.
- **Counts** (F12). train.py, stability.py and final_eval.py now say how
  many distinct changes (a symbol in one upgrade) and upgrades their rows
  are. Today's dev set: 16,628 rows, 9,946 changes, 977 upgrades
  (§26.2).
- **The reading rule.** "Beats popularity" at a cut stays what it was,
  the point comparison. "Clearly beats popularity" is said only where
  the lift's 95% interval has its lower end above 1.0x, and the write-up
  quotes that count beside the other.
- **Nothing a model is trained on changes.** Checked on the test fixture
  against the pushed code: the same ranker.txt byte for byte, the same
  stability numbers in every column the file already had, the same
  PR-AUC, precision@10 and nDCG@20. What is added: six columns in the
  stability file, five fields in model_run's notes and the count of
  cuts clear of 1.0x in its quoted range, and printed lines.
- Tested by `scripts/test_intervals.py`, six cases. Among them: one
  resample is recomputed by hand for all five numbers, and "clear of
  1.0x" is shown to read each cut's lower bound and not its lift. Every
  guard was broken on purpose, ten breaks in all, and each turned a
  check to FAIL.

### 27.2 The result

`stability.py` and `train.py`, run 1 Oct after the rule was pushed
(2aa26ca). Both check out: the sweep's seven lifts are §24.2's exactly,
and `git status` was empty afterwards, so ranker.txt came out byte for
byte the same.

**The sweep**, `label_alias`, each cut's lift with its own 95% interval:

| cut | lift over popularity | 95% interval | PR-AUC | floor |
|---|---|---|---|---|
| 2025-08-07 | 4.42x | 1.69–8.00 | 0.2109 | 0.0281 |
| 2025-10-06 | 4.86x | 1.87–8.32 | 0.2344 | 0.0289 |
| 2025-12-03 | 5.70x | 2.13–9.50 | 0.2680 | 0.0288 |
| 2026-01-18 | 4.02x | 1.84–6.87 | 0.1990 | 0.0324 |
| 2026-03-02 | 3.01x | 1.27–5.71 | 0.1704 | 0.0360 |
| 2026-04-02 | 4.08x | 1.78–7.23 | 0.2554 | 0.0362 |
| 2026-05-04 | 2.30x | 1.55–4.72 | 0.2828 | 0.0857 |

Beats popularity at 7/7, and clearly, with the interval's lower end
above 1.0x, at 7/7. The lowest lower end is 1.27x.

**The single split**: test is 1,955 rows, which are 1,511 changes in
191 upgrades.

| | value | 95% interval |
|---|---|---|
| PR-AUC | 0.232 | 0.186–0.331 |
| popularity PR-AUC | 0.111 | 0.069–0.176 |
| lift over popularity | 2.08x | 1.33–4.08x |
| precision@10, 17 upgrades | 0.253 | 0.165–0.344 |
| nDCG@20, 11 upgrades | 0.550 | 0.397–0.706 |

What this says:

- **"Beats popularity" is now a measured claim** at every cut and on
  the single split, not only a point comparison: no interval reaches
  1.0x.
- **The size of the lift is much less certain than its point.** Each
  cut's interval runs over a factor of 3 to 5 from end to end (1.69 to
  8.00 at the first). "About 4x" is the honest reading of the 4.08x
  median; at the first cut alone, another draw of test upgrades could
  have given anything from 1.7x to 8.0x.
- **The per-upgrade numbers are the least certain**, resting on 17 and
  11 upgrades: precision@10 could be anywhere from 0.17 to 0.34. F14
  said so in words; this is the number.
- 1,955 test rows are 191 upgrades, and only 17 of those can be ranked
  at 10. That, more than the row count, is the size of this exam.

### 27.3 For the write-up and slides

*[2 Oct: these are the fixed model's numbers. The tuned model ships
(§30.2), and §30.3 replaces them for the write-up.]*

> On the held-back test window (1,955 rows: 1,511 distinct changes in
> 191 upgrades), the ranker reaches PR-AUC 0.232 (95% interval
> 0.186–0.331) against a floor of 0.079, 2.1 times the popularity
> baseline (1.3–4.1). Across seven cut dates its lift over popularity
> has a median of 4.1x (2.3x to 5.7x across the dates), and at every
> date the lower end of its own 95% interval stays above 1.0x; the
> lowest is 1.27x. The size of the lift is uncertain: at one date,
> another draw of test upgrades could move it by a factor of three to
> five. Precision@10 is 0.253 (0.165–0.344) over 17 upgrades and
> nDCG@20 0.550 (0.397–0.706) over 11. Intervals come from 2,000
> resamples of whole upgrades, the model held fixed.

For a slide:

- PR-AUC 0.232 (95% CI 0.186–0.331); floor 0.079.
- 2.1x popularity (1.3–4.1x). Median 4.1x across 7 cut dates; every
  date's interval stays above 1.0x.
- precision@10 0.253 (0.165–0.344, 17 upgrades); nDCG@20 0.550
  (0.397–0.706, 11 upgrades).

The strongest baseline on this split, kind_prior (PR-AUC 0.122), has no
interval of its own yet; the write-up quotes the lift over popularity,
the comparison every cut uses. *[2 Oct: the strongest baseline is now
the line, a logistic regression on the same features (PR-AUC 0.191),
and train.py prints its paired interval: 1.22x (0.96–1.55). The write-up
quotes it beside popularity; §29.3.]*

## 28. The site's scores: one model's, loaded 1 Oct (1–2 Oct)

### 28.1 The load

`python ml/db.py --scores` on 1 Oct, with the model §24 ships:
`lambdarank-label_alias`, the ranker.txt §27.2 re-ran byte for byte.

| | |
|---|---|
| breakage rows sent | 23,267, of 27,900 in the table |
| scored | **21,498**: every row sent except the 1,769 version-string rows F1 took out of the model (§23.1) |
| no score from this model | those 1,769, and the 4,633 rows from earlier loads (§21.9) |
| model_run | positive_rate 0.078772, §24.3's floor; trained_at still 2026-09-12 |

trained_at is the day the name was first loaded, and a re-load never
moves it (§13.5). It is still the newest model_run row, ahead of
`lambdarank-label_scoped` (6 Sep, 19,134 scores) and the fixture's
`v0-fake` (2020, 6), so it is the model the API picks.

On the site a release's rows sort by score. Rows with no score come
after every scored row, by how many packages use them (the API's
`NULLS LAST`, then user_count).

### 28.2 Found the same day: two models' scores under one name

The first check after the load (`scripts/db_model_check.py`, 6517d06)
counted **27,184** scores under `lambdarank-label_alias`. The load had
written 21,498.

The loader's insert reached only the rows it scored, so a row that an
earlier load of the same name had scored, and this one did not, kept
the earlier score. 5,686 rows did, out of the 6,402 this model does not
score (27,900 − 21,498). The name was first loaded on 12 Sep, two weeks
before F1, when every model still scored version strings.

The API ranks a release's rows by score, so for those rows the site put
an older model's score in one list with the new model's, and two
models' scores are not on one scale. How many of the 5,686 were
version-string rows was never counted: the check that counts them came
with the fix, and first ran after the fix had deleted them.

### 28.3 The fix: a load replaces the version's scores, whole

a7914b4, 1 Oct. `ml/db.py` deletes the version's scores and writes the
run's in one transaction, so a reader sees the old set or the new one,
never a mix and never none. Before writing anything it refuses two
runs: one whose scores match no breakage row, and one with under half
the scores the version holds. The second is a smaller dataset loaded
under a name the site already serves, which would wipe the rest of its
scores; it needs a name of its own (`train.py --version <name>`).
`scripts/test_db_loader.py` case 8 checks each of these, and the count
of replaced scores the load prints.

`scripts/db_model_check.py` (7593756) now also lists the day each of a
version's scores was written, and counts version-string rows with a
score. After any load the first should read one day and the second 0.

### 28.4 Checked

The fixed loader has run twice. The first run, right after a7914b4 on
1 Oct, deleted all 27,184 and wrote 21,498. That is inferred, not
printed: by the second run the check already read 21,498 from one day,
and the only other code that deletes a score, `scripts/db_prune.py`,
has not been run (the table still holds 27,900 rows, as on 25 Sep).

The second run, just after 7593756 (01:23 on 2 Oct, India time),
printed `prediction 21,498 (replacing 21,498 from earlier loads of this
version)`. db_model_check.py read the same before and after it. The
database dates in UTC, so a load in the early hours of 2 Oct in India
reads 2026-10-01:

```
version                    trained_at            pr_auc  predictions
lambdarank-label_alias     2026-09-12 06:55:27   0.2317       21,498
lambdarank-label_scoped    2026-09-06 09:35:06   0.3465       19,134
v0-fake                    2020-01-01 00:00:00   0.0000            6

lambdarank-label_alias's scores, by the day they were written:
  2026-10-01     21,498
version-string rows with a score: 0
```

### 28.5 Which model the site serves: no restart needed

The API picks its model once, when it starts (`resolve_model`,
api/config.py on main: MODEL_VERSION if set, else the newest
trained_at), and reads that model's scores on every request.
`lambdarank-label_alias` has been the newest row since 12 Sep. The API
that picks a model went up on 18 Sep (6d4d122), and every start since,
each deploy and each wake from the free tier's sleep (F29), resolves to
it unless MODEL_VERSION pins another. So each load's scores were live
the moment it committed: the new scores, and from the first 1 Oct load
until the fix, the leftovers beside them. A restart is needed only
after a load that adds a new name.

To see the model it serves: `curl -s https://breakrank.onrender.com/health`
returns `model_version`. If that names another model, restart the API.
If it still does, MODEL_VERSION is pinning it: set it to
`lambdarank-label_alias` on Render, or remove it. A mistyped pin serves
no model at all (`model_version` null, every list in usage order; F36).
db_model_check.py says this from 2 Oct; on 1 Oct it asked for a restart,
which a re-load under the served name never needs.

### 28.6 Still open

- **The 4,633 rows from earlier loads** have no score from the served
  model, so on the site they sort after every scored row of their
  release. db_prune.py (§13) sorts
  the superseded, which it deletes, from the aged-out, which it keeps.
  Not run yet, and its 5% guard stands.
- **The 1,769 version-string rows** stay in the breakage table,
  unscored. In 868 upgrades they were the only change (§23.1): clean
  releases, F15's all_clear, for which the API still lists the version
  constant as a breaking change. Either the API reports those releases
  as all clear, or the loader stops writing version strings and
  db_prune removes the ones in the table. The API side's call, with item 12.
  *[The API side's call, 9 Oct: the loader, once F1 is narrowed, and a deletion
  step of its own rather than db_prune (§33.1).]*
- **F35, the pull request** from ml/db-writer into main. Re-checked 2
  Oct: main (9b52815) and the branch (7593756) still change no file in
  common, and a trial merge is clean. It brings every commit since
  38de42b (6 Sep) and touches nothing under api/, web/, db/, tests/ or
  .github/.

## 29. Item 7, first half: the linear baseline (F8). The rule, fixed before the run (2 Oct)

§29.1 was written and committed before the line was fitted on the real
data. The only fits before then were on the fixtures the tests build.
The result is §29.2. F7, the tuning, is the second half and gets its own
rule after this one has an answer, because tuning changes the trees and
the comparison below is with the trees as they ship (§24).

### 29.1 What is compared, how it is judged, and what each outcome means

**The claim under test.** The write-up says the trees exploit a U-shape a
linear model cannot (`prior_breaks_in_module`, §19.2, §26). F8: that was
asserted, never measured. The honest form of the question is whether a
straight line through the same 17 features does as well as the trees.

**The line.** A logistic regression (`baselines.linear_scores`) on the
ranker's feature list exactly: the 8 numbers, 7 booleans and 2
categories train.py uses. Numbers are median-imputed and standardised;
`inherited_by`, `prior_breaks_in_module`, `package_rank`, `release_size`
and `package_churn` are log1p'd first, because one transformers release
with inherited_by 3,242 would otherwise set the scale for every other
row. log1p is monotone, so it gives the line nothing a line could not
already express; a U-shape stays out of its reach. `kind` and `bump` are
one-hot, a value unseen in training scoring as all zeros. Classes are
weighted to balance. Nothing is tuned: it is a baseline, and the trees'
settings are constants too (F7). It is fitted on train only, on exactly
the rows the ranker is refitted on, and it joins `add_baseline_scores`,
so every script that prints the baselines prints it.

**Three models at the seven cut dates of §23.5**, by
`scripts/item7_linear.py`, each fitted on everything before a date and
scored on what follows:

| | what it is | why it is here |
|---|---|---|
| line | the logistic regression above | F8 |
| classifier | LightGBM, binary objective, same features, tree count by the same CV | trees, pointwise: the like-for-like test |
| ranker | LightGBM lambdarank, the model that ships | what the write-up describes |

The like-for-like test is **classifier against line**. Both score each
change on its own, so the only difference between them is trees against
a line. The ranker is trained to order changes inside one upgrade and
never to compare them across upgrades, and pooled PR-AUC grades exactly
that comparison (F14 and F25, §21.9), so ranker-against-line mixes two
questions. The ranker is printed beside the other on PR-AUC and on
nDCG@20, the within-upgrade measure it is fitted for, and read, not
ruled on.

**The rule**, for the classifier against the line, on PR-AUC. At each
date r = classifier PR-AUC / line PR-AUC.

1. **The trees win**: r > 1 at 6 or more of the 7 dates, and the median
   r is 1.25 or more. The claim stays in the write-up, as a measurement:
   the line's number beside the trees'.
2. **The line wins**: r < 1 at 6 or more of the 7 dates, and the median
   r is 0.80 or less. The claim is withdrawn, and whether the line
   should ship becomes a question, item 15's (F25), with a rule of its
   own.
3. **No difference the rule can see**: anything else. The claim is
   withdrawn; the result is in the features, not the model class, and
   the write-up says so.

Why these numbers:

- A ratio, not a difference. PR-AUC's floor is the positive rate, and
  the floors differ across the seven dates (0.028 to 0.086, §27.2). On
  one date's test half the two models share a floor, so their ratio is
  on one scale, and the median of seven ratios is comparable where the
  median of seven differences is not.
- 1.25 is a quarter, §24.1's and §25.3's margin, as a ratio. §27.2's
  intervals say a single date's PR-AUC is uncertain by far more than a
  quarter, but the comparison here is paired: both models are scored on
  the same test half at each date, and the question is whether one is
  consistently ahead. The count of dates carries the consistency; the
  margin says the gap is worth a sentence.
- 6 of 7, as in §25.3: a coin comes up 6 or more of 7 about one time in
  sixteen, and the dates share most of their data, so that is a floor on
  how often chance could do it, not a p-value.
- A tie at four places is neither a win nor a loss.

**It checks itself.** The lambdarank sweep must reproduce §24.2's
`label_alias` column lift for lift (4.42, 4.86, 5.70, 4.02, 3.01, 4.08,
2.30x), as §27.2 did on 1 Oct; otherwise the ranker is not the one that
ships and no verdict is printed. The line is fitted twice, once in each
sweep, on the same rows, and must agree at every date.

**Also on the single split.** train.py prints the line in its table and
the paired 95% interval of the ranker's lift over it (each resample of
test upgrades scores both), and writes `linear`, `lift_vs_linear` and
`lift_vs_linear_95` into model_run's notes. Where the best baseline on
the split is neither popularity nor the line, its lift gets an interval
too, which closes §27.3's open line about kind_prior.

**Found on the way, fixed first.** `train.score_with` scored a
classifier by `predict()`, which for LightGBM's classifier returns the
class, 0 or 1, not a probability. A column of 0s and 1s ranks nothing,
so every `--objective binary` number since 5 Sep was wrong, and F25's
comparison could not have been made. On the test fixture a 20-tree
classifier scores PR-AUC 0.150 by its probabilities and 0.097 by its
labels, floor 0.084. The ranker has no `predict_proba` and its
`predict()` is already a score, so nothing the shipped model reports
changes. And `stability.py --objective binary` wrote over the lambdarank
sweep file; another objective now gets its own name
(`train.stability_name`, `stability_label_alias_cv_binary.csv`), and the
shipped sweep keeps the name it always had.

**Nothing a model is trained on changes.** Checked on the test fixture:
the four earlier baselines come out of `add_baseline_scores` as the
formulas they were, the ranker's scores are its `predict()` as before,
and a sweep's existing columns are unchanged. What is added: `linear`,
`linear_ndcg_20`, `lift_vs_linear` and `beats_linear` in each sweep row,
three fields in model_run's notes, and printed lines. Tested by
`scripts/test_linear.py`, eight cases: the line is fitted on train only
(flipping every test label moves no score), learns a straight signal
(3.5x the floor on a fixture built to have one) and not a middle bump
(1.06x the floor where twenty trees reach 4.5x), scores values training
never showed, and the rule at every edge. Nine guards were broken on
purpose and each turned a check to FAIL.

**What each outcome leads to.** Whatever the verdict, the table goes
into §29.2, the write-up's F8 sentence follows the rule above, and F7 (the
tuning) comes next with its own rule. If the line wins, item 15 moves up,
as item 6 did.

### 29.2 The result: no difference the rule can see, by 0.0001

`scripts/item7_linear.py`, run 2 Oct after the rule was pushed (fdd3697,
11:29). Both self-checks passed: the ranker reproduced §24.2 lift for
lift, and the line fitted in each sweep agreed at every date. `git
status` was clean afterwards, so ranker.txt is byte for byte the same.

PR-AUC at each date, every model fitted on the same rows:

| cut | floor | line | classifier | ranker | classifier / line | ranker / line |
|---|---|---|---|---|---|---|
| 2025-08-07 | 0.0281 | 0.1983 | 0.1946 | 0.2109 | 0.981 | 1.064 |
| 2025-10-06 | 0.0289 | 0.1988 | 0.2104 | 0.2344 | 1.058 | 1.179 |
| 2025-12-03 | 0.0288 | 0.2069 | 0.2586 | 0.2680 | **1.2499** | 1.295 |
| 2026-01-18 | 0.0324 | 0.1823 | 0.2374 | 0.1990 | 1.302 | 1.092 |
| 2026-03-02 | 0.0360 | 0.1853 | 0.2161 | 0.1704 | 1.166 | 0.920 |
| 2026-04-02 | 0.0362 | 0.1920 | 0.2596 | 0.2554 | 1.352 | 1.330 |
| 2026-05-04 | 0.0857 | 0.1941 | 0.2494 | 0.2828 | 1.285 | 1.457 |
| **median** | | 0.1941 | 0.2374 | 0.2344 | **1.2499** | 1.179 |

**Verdict: no difference the rule can see.** The classifier was ahead
of the line at 6 of 7 dates, which meets the first half of the bar. Its
median ratio is 1.2499 (2025-12-03, 0.2586 / 0.2069), and the second
half needs 1.25: it misses by 0.0001. The script printed the median as
"1.25x", to two places, above the verdict; it prints four places from
2 Oct. The rule read the value.

That is the closest any rule here has come to its edge, and it is read
as written, as §25.5 was when graded relevance landed exactly on its
margin. A bar set in advance has to be allowed to fall on the wrong
side of a hair; deciding again after seeing which side would undo the
reason it was set. Nor is the hair hiding a clear result. On the
single split, the paired 95% interval of the ranker's lift over the
line is 0.96–1.55x (train.py, below): it includes 1.

What the line shows:

- **It gets most of the result.** It beats popularity at every date,
  median lift 3.68x (1.58–4.39x), against the ranker's 4.08x
  (2.30–5.70x): a straight line through the same 17 features carries
  90% of the ranker's median lift. Its PR-AUC is 5.6x its floor at the
  median, the ranker's 7.1x.
- **It ranks inside an upgrade as well as the ranker does.** nDCG@20:
  the ranker is ahead at 3 of 7 dates, medians 0.565 (line) and 0.559
  (ranker). On the single split the line's precision@10 is 0.259
  against 0.253 and its nDCG@20 0.573 against 0.550. Those rest on 17
  and 11 upgrades (§27.2), so they say "no better", not "worse".
- **Where the trees are ahead is pooled PR-AUC**, the comparison across
  upgrades, which the classifier is fitted for and the ranker is not
  (F14, F25).
- **A likely reason, not measured.** Of §26's two shapes in
  `prior_breaks_in_module`, the collapse at 21+ is a fall at one end,
  which a line through log1p(breaks) can draw; only the small rise at
  1–5 needs a bend. The line doing nearly as well suggests the bend
  carries little.

**The single split** (train.py, 2 Oct): the line is now the strongest
baseline, PR-AUC 0.191 (kind_prior 0.122). The ranker's 0.232 is 1.22x
it, 95% interval 0.96–1.55x. §24.3's "1.9x the best baseline" is
withdrawn. Every other number train.py printed is §27.2's, unchanged.

**Classifier against ranker, for the record** (not a decision: F25 is
item 15's, with its own rule). With the classifier scored by its
probabilities (§29.1), its median lift over popularity is 4.14x and its
worst 2.03x, against the ranker's 4.08x and 2.30x; it is ahead of the
ranker on PR-AUC at 3 of 7 dates. CV chose it 35–144 trees, and the
ranker 20–36, a range that starts at the 20-tree clamp (F7).

**What changes**, by §29.1:

- "Trees exploit a U-shape a linear model can't" leaves the write-up and
  the slides (§19.2 marked). The shapes themselves (§26) are still
  measured facts about the data; what is withdrawn is that the model's
  edge comes from them.
- The best baseline in the write-up becomes the line (§29.3).
- Item 15 does not move up: the line did not win. Its question is
  sharper, though: on the within-upgrade measures the ranker is fitted
  for, it shows no advantage over the line.
- F7, the tuning, is next, and its rule should judge a tuned model
  against the line as well as popularity, since the line is now the
  baseline to beat.
- model_run in the database still carries 1 Oct's notes
  (best_baseline=kind_prior). metrics.json now says linear; the next
  `--scores` load writes it. Nothing on the site reads that field.

### 29.3 For the write-up and slides

*[2 Oct: the withdrawn claim stands, but the ranker's numbers below are
the fixed model's; §30.3 gives the tuned model's.]*

> To test whether the trees matter, we fitted a logistic regression on
> the same 17 features, on the same rows. It beats the popularity
> baseline at all seven cut dates as well, by a median of 3.7x against
> the ranker's 4.1x, and on the within-upgrade measures (precision@10,
> nDCG@20) it does as well as the ranker. Gradient-boosted trees were
> ahead of it on PR-AUC at 6 of 7 dates, by a median factor of 1.2499,
> just under the 1.25 we fixed before running the comparison, so we do
> not claim the trees capture structure a linear model cannot: most of
> the result comes from the features. On the held-back test window the
> ranker's PR-AUC is 1.22 times the logistic regression's (95% interval
> 0.96–1.55).

For a slide:

- A logistic regression on the same 17 features: 3.7x popularity
  (median, 7 dates). The ranker: 4.1x.
- Trees ahead of it at 6/7 dates, median 1.2499x, under the 1.25x bar
  set in advance. "Trees exploit a U-shape": withdrawn.
- Strongest baseline is now the line: the ranker is 1.22x it (95% CI
  0.96–1.55).

Replaces, wherever it appears: "1.9x the best baseline", and any
sentence crediting the trees with the U-shape.

### 29.4 Still open from item 7

- **F7, the tuning.** A rule first, judged against the line and
  popularity at the seven dates, then the run. The CV tree counts above
  are its starting point: the ranker's 20–36 starts at the clamp, the
  classifier chose 35–144.

## 30. Item 7, second half: the trees sized by the data (F7). The rule, fixed before the run (2 Oct)

§30.1 was written and committed before any tuned model was fitted on the
real data. The only tuned fits before then were on the fixtures the
tests build. The result is §30.2.

### 30.1 What changes, how it is judged, and what each outcome means

**The defect (F7).** The shipped ranker's size is a constant. Its tree
count is the median of four CV folds inside train, the folds disagree
widely ([2, 46, 10] on the single split, §24.3), and when the median
falls below 20 the clamp `MIN_TREES = 20` decides. Its setting (31
leaves, learning rate 0.05, smallest leaf 30) was set by hand on 5 Sep
and never chosen by the data.

**Why the folds disagree, found 2 Oct.** Each fold stops when
LightGBM's nDCG@10 on its window stops improving, and LightGBM scores an
upgrade with no positive at nDCG 1.0 whatever the model does to it (on
a toy fit, an all-negative group's implied score is exactly 1.0). Most
upgrades have no positive, so the number the folds stop on is mostly a
constant, moved by the few upgrades that have one. item7_tuning.py
prints, for the four folds of all dev rows, how many validation upgrades
have no positive.

**What `--tuning cv` does** (`train.cv_tune`):

- The same four expanding folds inside train (`train.cv_folds`, which
  the shipped path now uses too, unchanged).
- 18 settings (`train.GRID`): 7, 15 or 31 leaves; smallest leaf 100, 30
  or 10; learning rate 0.05 or 0.02. The shipped setting is one of them,
  so tuning can keep it and change only the tree count.
- Each fold grows up to 1,000 trees and stops when PR-AUC on its window
  has not improved for 60 rounds. LightGBM's `average_precision` is used
  for speed; it equals scikit-learn's (checked 2 Oct).
- A fold's score is its PR-AUC over its window's floor, so folds with
  different floors count alike; a setting's score is the median over its
  folds. The best wins, and a tie goes to the simpler setting.
- Its tree count is the median of its folds' stopping points. No clamp.
- Then the refit on all of train, as now. No test row and no holdout row
  is seen by any choice.
- Binary relevance and CV stopping only: PR-AUC is a 0/1 measure, and
  the choice is made on the folds. Anything else is refused.

**The comparison.** `scripts/item7_tuning.py` fits fixed and tuned at
the seven dates of §23.5. It checks itself first: fixed must reproduce
§24.2's lifts (4.42, 4.86, 5.70, 4.02, 3.01, 4.08, 2.30x), or no verdict
is printed.

**The rule.** Tuned ships only if all three hold:

1. It beats popularity at all 7 dates.
2. Its worst lift over popularity is at most 0.25x below fixed's (at
   least 2.05x, if fixed reproduces 2.30x).
3. Its median lift is at most 0.50x below fixed's (at least 3.58x, if
   fixed reproduces 4.08x).

Otherwise fixed stays. Exactly at a margin holds: lifts are stored to
two places.

Why these numbers, and why tuned does not have to win:

- 0.25x is §24.1's margin for worst cases, and 0.50x is stability.py's
  for medians ("median lift does NOT separate these" inside 0.5x). Two
  models closer than that are more than the sweep can tell apart.
- What F7 fixes is not a score. The shipped model's size is set by a
  constant and its setting by hand; a model whose size and setting the
  data chose is the one to defend in a review. So tuned only has to cost
  nothing the sweep can see. That is §24.1's tie-break: within the
  margin, the choice with the better reason wins (there, the label built
  from facts).

**Printed beside the rule, not in it:** the share of validation upgrades
with no positive; each date's chosen setting, and how often it sat at
the grid's simplest corner (7 leaves, smallest leaf 100) or its most
flexible (31 leaves, smallest leaf 10), which would say the best setting
may lie beyond the grid; nDCG@20 and precision@10; and the tuned model
against the line. F8 (§29.2) judged the shipped trees and is not
reopened: whatever the tuned model does against the line is recorded,
and the write-up's F8 sentence stays as §29.3 has it.

**Nothing the shipped model does changes.** `--tuning fixed` is the
default everywhere and fits byte for byte the model it did, checked
against a LightGBM ranker built from the literal setting. What is added:
`--tuning` in train.py, stability.py and final_eval.py; a `_tuned`
stability file; `tuning` and `setting` columns in each sweep row;
`tuning=` in model_run's notes, and train.py quotes a sweep only for a
model sized the same way; a tuned model named apart
(`lambdarank-label_alias-tuned`); "+tuned" and the setting in the
holdout ledger. Tested by `scripts/test_tuning.py`, seven cases: among
them, a hand-checked choice where the winning setting's folds stop at
3, 9, 4 and 5 trees and the refit has 4, not 20. Twelve guards were
broken on purpose and each turned a check to FAIL. test_stability.py
gains a case 7.

**What each outcome leads to.**

- **Tuned ships.** `SHIPPED_TUNING` becomes `"cv"`, one line. Then
  `stability.py --tuning cv` for the range train.py quotes, `train.py
  --tuning cv` for ranker.txt, and a `--scores` load under the new name.
  A new name needs one API restart to be served (§28.5), so the API side is
  told. Then F7's other half: the ablation re-run on the tuned setting,
  where the noise floor of §19.4 and §20.3 should drop (ablate.py gets
  `--tuning` then).
- **Fixed stays.** Tuning remains an option, and §19.4's and §20.3's
  ablation notes stand.

Either way the table and the verdict go into §30.2.

### 30.2 The result: tuned ships

`scripts/item7_tuning.py`, run 2 Oct after the rule was pushed (06e95f4).
The self-check passed: fixed reproduced §24.2 lift for lift. `git status`
was clean afterwards. The fixed sweep took 0.8 minutes, the tuned one 4.2.

**The diagnosis, measured.** In the four CV folds of all dev rows, 76% to
88% of validation upgrades have no positive (45 of 58, 30 of 34, 48 of
59, 145 of 191). Each of those scored nDCG 1.0 in the number the shipped
model's folds stopped on.

| cut | lift, fixed | lift, tuned | trees, fixed | trees, tuned | tuned setting | nDCG@20, fixed | nDCG@20, tuned | tuned / line |
|---|---|---|---|---|---|---|---|---|
| 2025-08-07 | 4.42x | 5.80x | 20 | 80 | 15/0.02/10 | 0.6039 | 0.5798 | 1.40x |
| 2025-10-06 | 4.86x | 5.43x | 20 | 18 | 31/0.05/100 | 0.5592 | 0.6089 | 1.32x |
| 2025-12-03 | 5.70x | 6.04x | 28 | 22 | 31/0.05/100 | 0.5449 | 0.5535 | 1.37x |
| 2026-01-18 | 4.02x | 5.20x | 20 | 87 | 31/0.05/100 | 0.5248 | 0.5869 | 1.41x |
| 2026-03-02 | 3.01x | 3.07x | 23 | 78 | 7/0.05/10 | 0.5119 | 0.5279 | 0.94x |
| 2026-04-02 | 4.08x | 4.39x | 36 | 17 | 7/0.05/10 | 0.6093 | 0.6118 | 1.43x |
| 2026-05-04 | 2.30x | 2.20x | 20 | 93 | 7/0.05/30 | 0.5963 | 0.5893 | 1.39x |
| **worst** | 2.30x | 2.20x | | | | | | |
| **median** | 4.08x | **5.20x** | | | | 0.5592 | 0.5869 | 1.39x |

Settings are leaves/learning rate/smallest leaf. Medians of the other
numbers: PR-AUC 0.2344 (fixed) and 0.2697 (tuned), precision@10 0.2800
and 0.2853.

**Verdict: tuned ships.** All three parts of §30.1 hold: it beats
popularity at 7 of 7 dates; its worst lift, 2.20x, is above the 2.05x
floor; its median, 5.20x, is above 3.58x.

What it says:

- **The shipped model's size was the clamp's, not the data's.** It sat
  at exactly 20 trees at 4 of the 7 dates. Tuned, the counts run from
  17 to 93.
- **Tuned is ahead at 6 of the 7 dates** on lift over popularity, and
  its median is 1.12x higher (4.08x to 5.20x). It is behind at the last
  date, 2.20x against 2.30x, inside the 0.25x the sweep cannot resolve.
  nDCG@20 is higher at 5 of 7.
- **No single setting won.** 31/0.05/100 at three dates, 7/0.05/10 at
  two, 15/0.02/10 and 7/0.05/30 once each, and neither corner of the grid
  at any. The choice moves with the training window, so no one setting
  is "the" answer; what tuning changes is that each date's size and
  setting are the data's choice.
- **Against the line, for the record.** The tuned ranker's PR-AUC is a
  median 1.39x the line's, ahead at 6 of 7 dates (behind at 2026-03-02,
  0.94x). By §30.1 this is recorded and not ruled on. F8's test was the
  pointwise classifier against the line, fixed before its run, and its
  verdict (§29.2) stands: the write-up does not claim the trees capture
  structure a line cannot. §30.3 says how to give the number without
  that claim.

**What follows**, by §30.1:

- `SHIPPED_TUNING` is `"cv"` from the next commit, and train.py,
  stability.py, final_eval.py and ablate.py default to it. `--tuning
  fixed` keeps the 5 Sep model; the tests of other things are pinned to
  it, so their fixtures still mean what they did. `--relevance graded`
  now needs `--tuning fixed`.
- Then three runs: `stability.py` for the tuned range train.py quotes,
  `train.py` for the tuned ranker.txt (`lambdarank-label_alias-tuned`),
  and `ablate.py`, F7's other half. Their numbers go into §30.3, which
  replaces §27.3's and §29.3's model numbers for the write-up.
- Then the database: a `--scores` load under the new name, served after
  the API's next start (§28.5), and the API side told, with §30.3's page copy.
- §24.3, §27 and §29 stay as the record of the fixed model.

### 30.3 The tuned model's numbers, and what the write-up says now

Run 5 Oct on the code of 5c745ca: `stability.py`, `train.py` and
`ablate.py`, all tuned by default. The sweep reproduced §30.2's tuned
column lift for lift (5.80, 5.43, 6.04, 5.20, 3.07, 4.39, 2.20x).
`git status` showed only `artifacts/ranker.txt`, the new model.

**The sweep**, `label_alias`, tuned, each cut's lift with its own 95%
interval:

| cut | lift over popularity | 95% interval | PR-AUC | the line | trees | setting |
|---|---|---|---|---|---|---|
| 2025-08-07 | 5.80x | 2.15–9.55 | 0.2772 | 0.1983 | 80 | 15/0.02/10 |
| 2025-10-06 | 5.43x | 2.31–9.21 | 0.2620 | 0.1988 | 18 | 31/0.05/100 |
| 2025-12-03 | 6.04x | 2.39–9.64 | 0.2842 | 0.2069 | 22 | 31/0.05/100 |
| 2026-01-18 | 5.20x | 1.77–9.54 | 0.2576 | 0.1823 | 87 | 31/0.05/100 |
| 2026-03-02 | 3.07x | 1.20–6.20 | 0.1734 | 0.1853 | 78 | 7/0.05/10 |
| 2026-04-02 | 4.39x | 1.78–7.93 | 0.2750 | 0.1920 | 17 | 7/0.05/10 |
| 2026-05-04 | 2.20x | 1.33–5.04 | 0.2697 | 0.1941 | 93 | 7/0.05/30 |

Beats popularity at 7/7, and by more than its interval at 7/7 (lowest
lower end 1.20x); beats semver 7/7; beats the line 6/7, median ratio
1.39x. Median lift 5.20x (2.20–6.04x). Each date's interval spans a
factor of 4 to 5.

**The single split** (5 Apr; test 1,955 rows, 1,511 changes, 191
upgrades). CV chose 7/0.05/10, its folds stopping at [6, 28, 35]: 28
trees.

| | tuned | 95% interval | fixed (§27.2) |
|---|---|---|---|
| PR-AUC (floor 0.079) | **0.283** | 0.223–0.399 | 0.232 |
| lift over popularity | **2.53x** | 1.65–5.10x | 2.08x |
| lift over the line (0.191) | **1.48x** | 1.14–1.86x | 1.22x (0.96–1.55) |
| precision@10, 17 upgrades | 0.271 | 0.186–0.367 | 0.253 |
| nDCG@20, 11 upgrades | 0.575 | 0.391–0.735 | 0.550 |

3.6x the floor. Gain shares: public_depth 32.0%, kind 19.9%,
name_length 15.5%, module_depth 8.2%, release_size 8.0%, the rest under
5%; six features at zero (has_export_path, was_deprecated_before,
is_private, is_top_level, inherited_by, bump).

**The ablation, tuned** (one setting and 28 trees for every run, as
§30.1 required):

- **Noise floor 9.7%** (dropping is_top_level, zero gain, moved PR-AUC
  by 9.7%). The fixed model on the same data and split, `ablate.py
  --tuning fixed` run the same day: **16.7%** (dropping inherited_by),
  at 20 trees. So tuning cut the floor from 16.7% to 9.7%, as F7
  expected, and the fixed table showed why it was unreadable: dropping
  popularity "improved" PR-AUC by 39%, dropping history by 24%.
- **One group clears it: reachability** (public_depth,
  has_export_path). Removing it costs 28.3% of PR-AUC (2.9x the floor),
  path shape and reachability together 30.8%. Path shape, blast radius,
  history and popularity each move less than the floor.
- **Reachability alone scores as well as all 17 features**: 0.288
  against 0.283 (102%), with the same precision@10 (0.271) and nDCG@20
  0.540 against 0.575. On this split the model is largely "how short is
  this symbol's public name". That carries the circularity ablate.py
  names: downstream code imports by short public names, and label_alias
  matches export paths, so a short-named symbol also has more ways to
  be counted as used.
- **Pooled PR-AUC is largely "which upgrades are risky"** (F14). The
  three popularity features are constant inside an upgrade, so they rank
  nothing inside one (precision@10 and nDCG@20 equal the popularity
  baseline's, 0.176 and 0.255), yet a model on them alone reaches 78% of
  the full PR-AUC, 1.97x the popularity baseline's. History alone reaches
  83%, again with almost no within-upgrade ranking (nDCG@20 0.338). What
  separates the model from those is the within-upgrade numbers.

What this changes:

- **The write-up quotes the tuned model.** The paragraph and slide below
  replace §27.3's numbers and §29.3's model figures. §27.2, §29.2 and the
  fixed rows above stay as the record.
- **The write-up states the reachability result and its circularity** as
  a limitation, beside the label's blindness to methods (§11.6: the
  usage index sees imports, not attribute access). It is one split, and
  102% against 100% is inside the floor: "as well as", not "better
  than".
- **Item 11 (F6 + F14) gets sharper**: lead with precision@10 and
  nDCG@20 beside PR-AUC, because PR-AUC alone credits a model for
  telling risky upgrades from quiet ones, which package-level features
  do without ranking any change.

**For the write-up**, replacing §27.3:
*[Superseded 9 Oct: after F39 the numbers and the wording are §32.3's.]*

> On the held-back test window (1,955 rows: 1,511 distinct changes in
> 191 upgrades), the ranker reaches PR-AUC 0.283 (95% interval
> 0.223–0.399) against a floor of 0.079: 2.5 times the popularity
> baseline (1.65–5.10) and 1.5 times the strongest baseline, a logistic
> regression on the same features (1.14–1.86). Across seven cut dates
> its lift over popularity has a median of 5.2x (2.2x to 6.0x across the
> dates), and at every date the lower end of its own 95% interval stays
> above 1.0x; the lowest is 1.20x. Each date's interval spans a factor of
> four to five, so the size of the lift is much less certain than the
> fact of it. Inside an upgrade, precision@10 is 0.271 (0.186–0.367)
> over 17 upgrades and nDCG@20 0.575 (0.391–0.735) over 11. The model's
> size and settings are chosen by time-ordered cross-validation inside
> each training window; intervals come from 2,000 resamples of whole
> upgrades, the model held fixed.

And replacing §29.3's model figures (the withdrawn claim stays
withdrawn):

> A logistic regression on the same 17 features also beats popularity
> at every cut date, by a median of 3.7x against the ranker's 5.2x. We
> tested in advance whether boosted trees capture structure a linear
> model cannot: a tree classifier was ahead of the regression at 6 of 7
> dates by a median factor of 1.2499, just under the 1.25 we had fixed,
> so we make no such claim. The shipped ranker, tuned afterwards, scores
> 1.48 times the regression on the held-back window (1.14–1.86).

And the ablation, which the write-up can now quote in part:

> With the model's size chosen by cross-validation, removing a feature
> the model never uses moves PR-AUC by up to 9.7% (16.7% at the old
> fixed size of 20 trees), so smaller effects are not interpreted. One
> group clears that floor: the two reachability features, how short a
> symbol's public import path is and whether it is
> re-exported under a shorter name. Removing them costs 28% of PR-AUC,
> and on their own they score as well as all 17 features. We state the
> circularity this carries: code imports symbols by their shortest
> public names, so a symbol with a short public path also has more ways
> to be matched by the usage label.

For a slide:

- PR-AUC 0.283 (95% CI 0.223–0.399); floor 0.079.
- 2.5x popularity (1.65–5.10x); 1.5x a logistic regression on the same
  features (1.14–1.86x).
- Median 5.2x popularity across 7 cut dates; every date's interval
  above 1.0x (lowest 1.20x).
- precision@10 0.271 (17 upgrades); nDCG@20 0.575 (11 upgrades).
- What it rests on: reachability (how short the public import path is).

**For the site** (the page copy the API side has is 16 Sep's):
*[Superseded 9 Oct by §32.3's copy, which quotes no median (F40).]*

> Beats a popularity baseline at all 7 evaluation cut dates, by a median
> of 5.2x (2.2x to 6.0x), and at every date the lower end of its 95%
> interval stays above 1x. Measured on releases published before 28 July
> 2026; later releases are held back, unseen, for the final evaluation.

model_run's notes for `lambdarank-label_alias-tuned` carry the same
range ("across 7 cut dates: beats popularity 7/7, lift vs popularity
median 5.20x min 2.20x max 6.04x, lift's 95% interval above 1.0x at
7/7").

### 30.4 Still open from item 7

- **Commit ranker.txt and load it.** *[Done 5 Oct, §30.5.]*
- **`ablate.py --tuning fixed` on today's data**, for the fair
  comparison of the noise floor. *[Done 5 Oct: 16.7%, against 9.7%
  tuned; §30.3.]*
- Item 7 is otherwise done. Next on the list: item 8 (F16, F17), item 11
  (F6, F14) with the measurement above, and F26's real-release story for
  the 30 Oct demo.

### 30.5 Loaded and served (5 Oct)

39a726d commits the tuned ranker.txt. `python ml/db.py --scores` the same
day wrote `lambdarank-label_alias-tuned` (positive_rate 0.078772) and
21,498 scores, all written 2026-10-05, none on a version-string row
(db_model_check.py). It is the newest model_run row (trained_at
2026-10-05 08:36 UTC), ahead of `lambdarank-label_alias` (1 Oct's scores,
kept as the fallback), `lambdarank-label_scoped` and `v0-fake`.

`curl -s https://breakrank.onrender.com/health` right after the load
answered `{"ok":true,"model_version":"lambdarank-label_alias-tuned"}`:
the API had started since the load (it sleeps when idle, §28.5), so the
site serves the tuned model now. `MODEL_VERSION=lambdarank-label_alias`
on Render rolls it back without touching data.

The other numbers the load printed are the 1 Oct load's, unchanged:
23,267 breakage rows sent, 27,900 in the table, the same release
statuses (§21.9), 232 releases with no status the files can establish.

## 31. F26: one release the model got right, and one it got wrong (5 Oct)

§31.1 was written and committed before `scripts/stories.py` read the
real data. The stories are §31.2.

### 31.1 Where the stories come from, and how they are chosen

The project plan asks for two (§11.9): "a real release your model
ranked correctly, with the GitHub issues that followed", and "a case it
got wrong, and why you think it did". It adds that the failure story
matters more. F26 makes the first part of the 30 Oct definition of done.

- **Only releases the model never trained on.** The test half of the
  development data: upgrades released after the single split's cut
  (5 Apr) and before the holdout (28 Jul). ranker.txt was fitted on the
  train half, and the site ranks these releases with that same model, so
  each story can be shown live. The holdout is not read: choosing a
  story from it would mean looking at its labels.
- **The list the site shows.** One release's changes, private symbols
  left out as the API does by default, ranked by the model's score.
- **Candidates:** releases with at least one used change and at least 20
  changes, so ranking has something to do.
- **The success story:** the most used changes in the model's top 10
  above what a random order would put there (used x 10 / changes).
  Popularity and semver score every change of one release alike, so
  inside a release they are a random order. A tie goes to the release
  whose found changes more packages use.
- **The failure story:** the most-used change the model put in the
  bottom half of its list, the change people most needed to see,
  buried. With none in a bottom half, the used change ranked lowest
  relative to its list. Its features are printed, for the why.
- **Printed with them:** how the model did on every candidate, so the
  two are read against the rest; the site's address for each release;
  and a GitHub issue search for the change, for "the issues that
  followed".
- Tested by `scripts/test_stories.py`, five cases. Seven rules were
  broken on purpose (the tie-break, the bottom-half rule both ways, the
  train half, private symbols, the random expectation, the size filter)
  and each turned a check to FAIL.

A story shows what the numbers mean; it is not more evidence than they
are. The write-up quotes the summary line beside it.

### 31.2 The stories (9 Oct)

`scripts/stories.py`, run 9 Oct after its rules were pushed (2493225),
on the tuned model the site serves.

**The summary, quoted beside any story.** 9 releases in the test half
have a used change and 20 or more public changes. At all 9 the model's
top 10 holds more used changes than a random order would. Across them it
finds 29 of 85 used changes in the top 10, where a random order would
find 13.0. (Inside one release, popularity and semver are a random
order.)

**The success story: cryptography 46.0.7 -> 47.0.0** (released 24 Apr
2026). 31 public changes, 7 used downstream. The model's top 10 holds 5
of the 7, against 2.3 by chance:

| rank | used by | change |
|---|---|---|
| 1 | - | `__about__.__copyright__`, value changed |
| 2 | 1 package | `x509.base.RevokedCertificate`, kind changed |
| 3 | - | `utils.DeprecatedIn46`, removed |
| 4 | 6 | `hazmat.primitives.asymmetric.types.PrivateKeyTypes`, value changed |
| 5 | 3 | `...asymmetric.types.PublicKeyTypes`, value changed |
| 6 | **10** | `hazmat.primitives.kdf.pbkdf2.PBKDF2HMAC`, kind changed |
| 8 | 3 | `hazmat.primitives.kdf.concatkdf.ConcatKDFHash`, kind changed |
| 20 | 1 | `hazmat.primitives.asymmetric.ec.SECT163R2`, removed |
| 30 | 1 | `hazmat.primitives.kdf.kbkdf.KBKDFHMAC`, kind changed |

Ranks 7, 9 and 10 are unused (`ConcatKDFHMAC`; two `EllipticCurveOID`
binary-curve entries). The four most-used changes (10, 6, 3 and 3
packages) are all in the top 8.

**The failure story, by the rule:** `KBKDFHMAC`, used by 1 package,
ranked 30 of 31 (public_depth 5, module_depth 5, not in `__all__`, no
shorter export path: everything about it reads "obscure"). It is the
same release, and it is a mild failure: across all 9 releases, every
used change the model put in the bottom half of its list is used by a
single package. Its misses are the long tail.

**What the changelog says**, read after the run (cryptography.io,
changelog for 47.0.0). Its backwards-incompatible list names the removal
of binary elliptic curves (the `SECT*` classes), the end of OpenSSL
1.1.x support, and errors that changed type. The key-derivation classes
the model ranked high appear only as gaining `derive_into` methods. So
their "kind changed" is most likely the classes being reimplemented,
which griffe sees as a change of kind, rather than a break for the 10
packages that use PBKDF2HMAC. The label says "used", not "broken"
(F2), and this release shows the gap: the documented break, the binary
curves, sits at ranks 9, 10 and 20, used by one package between them.

**The failure a viewer sees first, outside the rule.** Rank 1 is
`cryptography.__about__.__copyright__`: a copyright notice whose text
changed, used by nobody. That is F1's kind of row, module metadata,
under a name `VERSION_LEAVES` does not list. Recorded as found, not as
the rule's pick.

**F39. Module metadata is ranked as breaking changes.**
`__copyright__`, and by the same reasoning `__author__`, `__license__`,
`__email__`, `__title__`, `__summary__`, `__uri__`, `__url__`,
`__maintainer__`, `__credits__` and `__status__`, are what `__version__`
is: package metadata, not API anyone calls. F1 took version strings out
of the model because they are not breaking changes; these are not
either. *Fix:* count them, then treat them as F1 treats version strings
(out of the model, sorting last, and in the all-clear of F15), decided
on what the rows are and not on the score, then measured before and
after at the same seven dates, as item 2 was. Before the demo: the demo
story's list starts with one. *[Rule fixed 9 Oct, before the count:
§32.1. Fifteen names, a changed value only. Done 9 Oct (§32.3): 58 rows,
two names added after the count.]*

**For the demo and the write-up**, once F39 is done and the list no
longer starts with the copyright notice:
*[F39 is done, and the retrained model reordered the list. The wording
is now §32.3's.]*

> cryptography 46.0.7 -> 47.0.0 changed 31 public names. Downstream
> code uses 7 of them. BreakRank's top 10 holds 5 of those 7, and its
> top 8 holds the four that the most packages use; reading the list in
> any fixed order would find 2.3 of them in the first 10. Across the 9
> comparable releases the model never trained on, its top 10 beats that
> random order at every one.

And the honest coda, for a review: the label measures use, not
breakage. The changelog's real break, the binary curves, is used by
almost nobody, and the widely used classes the model ranked high were
probably reimplemented rather than broken. Telling those apart needs
what griffe cannot see, which is why the plan's February hand-audit of
200 labels is the table a reviewer will remember.

## 32. F39: package metadata out of the model (9 Oct)

§32.1 was written and pushed before `scripts/metadata_count.py` read the
real data. The count goes in §32.2, and the fix with its before and
after in §32.3.

### 32.1 The rule, fixed before the count

**Which rows.** A row is package metadata when the last part of its
symbol is one of these 15 names and griffe reports that its value
changed (`ATTRIBUTE_CHANGED_VALUE`). The names are `METADATA_LEAVES` in
`ml/features/build.py`, taken from the places that define them, not
from the data:

| where the names come from | names |
|---|---|
| pydoc, which prints a module's DATE, AUTHOR and CREDITS | `__author__`, `__credits__`, `__date__` |
| the `__about__.py` convention (pypa's packaging 21.3; cryptography today) | `__title__`, `__summary__`, `__uri__`, `__email__`, `__license__`, `__copyright__` |
| requests' `__version__.py`, the same idea under other names | `__description__`, `__url__`, `__build__`, `__author_email__` |
| the module-header fields §31.2 named | `__maintainer__`, `__status__` |

`__version__` is F1's and stays there. `__build__` is requests' version
number written in hexadecimal, so it changes with every release, as a
version string does.

**Only a changed value.** A changed string breaks nobody. A removed one
can: code that reads `pkg.__author__` would fail. So a removal, or any
other kind of change to these names, stays in the model, and the count
says how many there are. F1 went by name alone; it is left as it is.
*[10 Oct: a value changed to `unset`, a removal in effect, stays too;
and F1 now works this way (§33.1).]*

**Where the rows go: where F1 sends version strings.** Out in build.py
before any feature is computed, so release_size and package_churn do not
count them; from features.csv and holdout.csv alike; with no score, so
they sort last on the site; and into the all-clear beside the version
strings (F15, the API side's decision). labelled.csv keeps them, as it keeps
version strings.

**A name the count turns up** joins only if it is package metadata by the
same test: it describes the package (who made it, its licence, its
links, its release) and no code calls it. §32.2 marks any such name as
added after the count. The count lists those candidates by name, row
count and one example, with no labels, so their labels cannot steer the
choice.

**What the count reports** (read only, nothing fitted or scored): the
rows each name loses in dev and in the holdout, and how many of the dev
ones are used; the other changes to those names, which stay; the
upgrades F39 empties; where the dev rows sit (the single split's test
half, and §31.1's story candidates); their reachability features against
every row's; and whether each label still clears the holdout's gates.
The holdout is counted, never scored, which ml/holdout.py allows.

**What follows, whatever the count says** (§32.3): the drop in build.py;
the seven cut dates before and after (`stability.py --at`, as item 2 was
measured, §23) and the single split; then the tuned model retrained and
reloaded. The fix ships either way, as F1 did: it corrects what counts as
a change, and is not a model choice. Then stories.py runs again under
§31.1's rules. If a release other than cryptography 46.0.7 -> 47.0.0
wins, that release is the demo story, and §31.2's demo wording follows
it.

Tested by `scripts/test_metadata.py`, three cases. Twelve guards were
broken on purpose (the kind test, a name dropped from the list, used
rows counted from the holdout, the emptied upgrades, section 6 filtered
on labels, the holdout tripwire, the F1 check, private rows among the
story candidates, the gates' "more than", the test half, the used count,
a file written) and each turned a check to FAIL.

### 32.2 The count, and two names added after it (9 Oct)

`scripts/metadata_count.py`, run 9 Oct after §32.1 was pushed (c7019dd),
on the files the tuned model was built from.

| | rows F39 takes out | of them used (`label_alias`) |
|---|---|---|
| dev | **31** of 16,628 (0.19%) | **0** (dev has 611 used rows) |
| holdout | **0** of 4,871 | |

- By name, all in dev: `__copyright__` 10 (6 packages, packaging 23.1
  -> 23.2 among them), `__date__` 7 (one package, deprecated),
  `__credits__` 6 (pathspec), `__license__` 4 (dill), `__author__` 3
  (3 packages), `__url__` 1. The other nine never changed value here.
- 25 other changes to these names stay, all removals: `__url__` 17,
  `__author__` 2, `__license__` 2, and one each of `__copyright__`,
  `__email__`, `__summary__` and `__title__`.
- **16 dev upgrades held nothing else.** After F39 they changed nothing
  anyone could feel, and they join the all-clear (F15).
- The single split's test half holds 2 of the rows, neither used. The
  story candidates stay at 9, and one of them holds a metadata row:
  cryptography 46.0.7 -> 47.0.0, its `__copyright__`.
- The holdout's gates do not move: `label` 140/14/10, `label_scoped`
  206/23/15, `label_alias` 263/19/13.

**Why the model put one first.** Against every dev row, these rows sit at
the top of their packages: median public_depth 1 against 3, top level
54.8% against 3.1%, in `__all__` 41.9% against 2.9%. That is what the
model reads as important (reachability, §30.3), and a package's metadata
always sits there. So the copyright notice at #1 is not a random miss: it
is the model's main signal applied to a row it should never have been
shown.

**Added after the count**, by §32.1's test, from what each name is.
Section 6 showed no labels, and its counts take dev and the holdout
together:

| name | rows | why it is package metadata |
|---|---|---|
| `__version_info__` | 18 | the version as a tuple: F1's `__version_tuple__` under another name |
| `__version_time__` | 9 | when the release was built, as `__date__` is |

**Not added**, because code uses each of these, or because it describes
something other than the package: `__slots__` (142, a class's
attributes), `__protobuf__` (37, proto-plus's module manifest, read at
import), `__all__` (7, what a module exports), `__array_api_version__`
(4, the array-API standard a namespace implements, which callers check),
`__tabversion__` (2, PLY's table format, which PLY checks), and the
class-level `__str__`, `__bound__`, `__contains__`, `__elements__` and
`__match_args__`. `__doc__` (9) is a docstring set as an attribute: a
changed one breaks nobody either, but it describes an object, not the
package, so it is not F39's. Noted for the hand audit.

**F39 is small.** 31 rows plus the added names' 27, none of the 31 used,
against 611 used rows in dev. It matters for what a viewer sees first
more than for the headline: the demo story's list starts with one of
them. The model's numbers are expected to move little.

**Step 2, and how it is read**, fixed here before it runs. build.py drops
these rows where F1 drops version strings (`drop_metadata`, after
`drop_version_strings` and before `add_features`, so release_size and
package_churn never count them). Then:

1. The seven cut dates again (`stability.py --at` them), set beside the
   5 Oct sweep by `scripts/compare_sweeps.py`: the lift before -> after at
   each date, a date counting as moved only by more than 0.25x (§24.1).
2. The sweep at its own dates, which train.py quotes, and train.py for
   the single split and ranker.txt, read beside §30.3's numbers.
3. stories.py again, under §31.1's rules. Whichever release it picks is
   the demo story.
4. The load, under the same name. It replaces the model's scores whole
   (§28.3), so the metadata rows lose theirs and sort last.
   `db_model_check.py` counts metadata rows with a score; after the load
   it should read 0.

Tested by `scripts/test_metadata.py`, four cases now (the rule; build.py's
drop, before the features; the count on files built before step 2; what
the count refuses), and `scripts/test_compare_sweeps.py`, three cases.
Sixteen guards in the first and five in the second were broken on
purpose, and each turned a check to FAIL. db_model_check.py's new count
was run against a scratch Postgres built from migrations 001-006: it
counted the two metadata value changes among six rows (not a removed
`__author__`, a version string or `__slots__`), and read 0 once their
scores were gone.

### 32.3 Step 2: the drop, before and after, and F40 (9 Oct)

Run 9 Oct after §32.2 was pushed (0540102). ranker.txt committed in
83c45ec and loaded the same evening.

**What went.** build.py printed F1's 1,769 rows and 868 upgrades as
before, then **F39: 58 rows and 29 more upgrades**, all in dev. The two
names added after the count brought 27 of the rows, and `__version_info__`
brought **9 used ones** (docutils among its 2 packages): code reads it as
it reads `__version__`, and a new value breaks nobody. Dev is now 16,570
rows in 948 upgrades, with 602 used rows. The single split's test half
is 1,952 rows (1,508 changes, 190 upgrades), floor 0.0784. The holdout
is untouched: 4,871 rows, 191 pairs, fingerprint 9b524ece19cf.
metadata_count.py on the rebuilt files: "F39 finds no rows".

**At the seven reference dates (§23.5), before and after**
(`scripts/compare_sweeps.py`):

| cut | lift over popularity | PR-AUC | test rows | nDCG@20 |
|---|---|---|---|---|
| 2025-08-07 | 5.80x -> 5.67x | 0.2772 -> 0.2730 | 11,043 -> 11,023 | 0.5798 -> 0.5876 |
| 2025-10-06 | 5.43x -> 5.85x (up) | 0.2620 -> 0.2841 | 10,284 -> 10,268 | 0.6089 -> 0.5925 |
| 2025-12-03 | 6.04x -> 5.19x (down) | 0.2842 -> 0.2452 | 9,677 -> 9,663 | 0.5535 -> 0.5553 |
| 2026-01-18 | 5.20x -> 5.23x | 0.2576 -> 0.2599 | 7,963 -> 7,956 | 0.5869 -> 0.6283 |
| 2026-03-02 | 3.07x -> 3.11x | 0.1734 -> 0.1764 | 4,915 -> 4,911 | 0.5279 -> 0.4904 |
| 2026-04-02 | 4.39x -> 4.34x | 0.2750 -> 0.2737 | 4,254 -> 4,251 | 0.6118 -> 0.6180 |
| 2026-05-04 | 2.20x -> 2.27x | 0.2697 -> 0.2783 | 1,622 -> 1,621 | 0.5893 -> 0.6464 |

Median lift 5.20x -> 5.19x, worst 2.20x -> 2.27x. Beats popularity 7/7,
and by more than its interval 7/7, before and after; beats the line 6/7
-> 7/7 (median 1.44x). Two dates moved by more than 0.25x, one each way,
and the median did not: **F39 left the sweep where it was.** *[10 Oct,
F43 (§33.3): a median is no longer read as a fix's effect. What still
says F39 left the sweep where it was is the two counts the write-up rests
on, beats popularity and interval above 1.0x, at 7/7 before and
after.]* At
2025-12-03 CV chose another setting than on 5 Oct (31/0.05/10 and 83
trees, against 31/0.05/100 and 22).

**The sweep at its own dates.** The quantile dates (F38) moved 1 to 5
days when 29 upgrades left, and there the median lift is **3.23x**
(2.25x–5.96x): beats popularity 7/7, interval above 1.0x at 7/7, beats
the line 6/7 (median 1.31x). train.py quotes this sweep, so model_run's
notes now read "median 3.23x min 2.25x max 5.96x".

| reference date | lift | moved date | lift | what left the test half |
|---|---|---|---|---|
| 2025-08-07 | 5.67x | 2025-08-08 | 5.26x | 7 rows |
| 2025-10-06 | 5.85x | 2025-10-11 | 5.96x | 65 rows |
| 2025-12-03 | 5.19x | 2025-12-07 | 5.28x | 4 rows |
| 2026-01-18 | 5.23x | 2026-01-21 | 2.55x | 1,319 rows, 59 used: pandas 3.0.0 (974, 48 used), pycparser 3.0 (309, 4), pyparsing 3.3.2 (15, 6) and five small ones |
| 2026-03-02 | 3.11x | 2026-03-06 | 3.23x | 51 rows |
| 2026-04-02 | 4.34x | 2026-04-07 | 2.25x | 2,299 rows, none used: sglang 0.5.10 (2,296) and three one-row releases |
| 2026-05-04 | 2.27x | 2026-05-06 | 2.34x | 120 rows |

Two releases halve the lift at their dates, for opposite reasons:

- **pandas 3.0.0** (21 Jan 2026; 974 changes, 48 used), which the model
  ranks well. With it in the test half the model's PR-AUC is 0.260;
  without it and the rest of those three days, 0.146, and the line beats
  the model there (0.164).
- **sglang 0.5.10** (5 Apr 2026; 2,296 changes, none used), which drags
  the baseline down. Popularity scores every change of a release alike,
  so it puts all 2,296 at sglang's place in its list: its PR-AUC is
  0.063 with them in the test half and 0.112 without. The model's barely
  moves (0.274 -> 0.252). The lift halves because the baseline recovers.

And with neither involved, a one-day shift that moved 7 rows changed a
date's lift by 0.41x under the same setting and tree count (2025-08-07 ->
08-08). A single date's lift moves by more than §24.1's 0.25x with no
fix at all.

**F40. A cut date's lift can hinge on one release.** The median over
seven dates is 5.19x at the reference dates and 3.23x four days later,
on the same data, the same model and the same code. Every claim that
held at all 14 dates: the model beats popularity, and the lower end of
each date's 95% interval is above 1.0x (it beats the line at 13).
*Fix:* report the lift as its range across dates with the count of
dates that clear 1.0x, never as a median alone; name the two releases
when the range is given (*[10 Oct, §33.3: after the retrain pandas
3.0.0 moves its date far less, so the write-up names sglang 0.5.10
alone]*); and lead with the within-upgrade numbers
(item 11, F14), where each upgrade counts once and one release cannot
outweigh the rest by its size. Done in the wording below; item 11
measures the rest.

**The single split** (5 Apr, both releases on the train side): PR-AUC
**0.252** (0.192–0.397), floor 0.078; lift over popularity **2.25x**
(1.30–4.85); over the line **1.38x** (1.08–1.83); precision@10 0.247
(0.155–0.347) over 17 upgrades; nDCG@20 0.576 (0.425–0.726) over 11.
Against 5 Oct's 0.283, 2.53x and 1.48x, each inside the other's interval.
CV chose 7/0.05/30 and 20 trees (folds [8, 22, 20]), against 7/0.05/10
and 28: most of the move is that choice, not the 55 training rows F39
took out. Gain: public_depth 34.7%, kind 19.8%, name_length 13.8%,
release_size 8.6%, module_depth 7.0%; the same six features at zero.

**The ablation, again** (one setting and 20 trees for every run): the
**noise floor is 21.2%** (dropping inherited_by, zero gain), against
9.7% on 5 Oct at 28 trees. Removing reachability costs 21.9%, now at the
floor, so **no group clears it**. Reachability alone scores 0.290, **115%
of the full model**; on 5 Oct it scored 0.288 and 102%. The full model
moved between the two runs (0.283 -> 0.252) and the two-feature model did
not. So §30.3's "one group clears the floor" was one run's; "the two
reachability features alone do as well as all 17" has held in both. On
this split they also match it inside an upgrade: precision@10 0.282
against 0.247, nDCG@20 0.584 against 0.576. Whether a two-feature model
should ship is item 15's question (F25). A sweep of it across the seven
dates would answer it; none has been run.

**The stories again** (§31.1's rules, the retrained model). Still 9
candidates; the top 10 beats a random order at 8 of them (was 9), and
finds 25 of 85 used changes against 13.1. The rule picks **cryptography
46.0.7 -> 47.0.0** again: 30 public changes now, 7 used, 5 of them in
the top 10 against 2.3 by chance. The list starts with
`x509.base.RevokedCertificate` (1 package); `PrivateKeyTypes` (6) is
4th, `PublicKeyTypes` (3) 5th, `PBKDF2HMAC` (10) 8th, and the binary
curves are still 9th, 10th and 20th. The failure story is sharper:
`kdf.concatkdf.ConcatKDFHash`, used by 3 packages, is **last of 30** (it
was 8th): public_depth 5, not in `__all__`, no shorter export path.

**The load**, 9 Oct, from 83c45ec: `lambdarank-label_alias-tuned`
re-loaded under its own name, 21,440 scores (replacing 21,498), all
written 2026-10-09; version-string rows with a score 0, package-metadata
rows with a score 0. trained_at is unchanged (2026-10-05), so the API
needed no restart, and /health named the model. model_run's pr_auc now
reads 0.2520.

**For the write-up**, replacing §30.3's paragraph:
*[Superseded 10 Oct, with the slide, the site copy and the demo below:
§35.2. "1.38 times the strongest baseline" is withdrawn; path length
alone is the strongest (§34.2).]*

> On the held-back test window (1,952 rows: 1,508 distinct changes in
> 190 upgrades), the ranker reaches PR-AUC 0.252 (95% interval
> 0.192–0.397) against a floor of 0.078: 2.25 times the popularity
> baseline (1.30–4.85) and 1.38 times the strongest baseline, a logistic
> regression on the same features (1.08–1.83). Across fourteen cut
> dates, seven fixed in advance and seven placed a few days later by the
> same procedure, it beats popularity at every one, and at every one the
> lower end of its own 95% interval stays above 1.0x. How large the lift
> is depends on where a cut falls, from 2.25x to 5.96x: a date's lift
> halves when one large release leaves its test half, whether a release
> the model ranks well (pandas 3.0.0) or one whose 2,296 unused changes
> pull the popularity baseline down (sglang 0.5.10). Inside an upgrade,
> precision@10 is 0.247 (0.155–0.347) over 17 upgrades and nDCG@20 0.576
> (0.425–0.726) over 11. The model's size and settings are chosen by
> time-ordered cross-validation inside each training window; intervals
> come from 2,000 resamples of whole upgrades, the model held fixed.

And the ablation, replacing §30.3's:

> With the model's size chosen by cross-validation, removing a feature
> the model never uses moves PR-AUC by up to 21% (10% in an earlier run
> that chose more trees), so no feature group's effect can be read from
> the table. One result held in both runs: the two reachability features,
> how short a symbol's public import path is and whether it is
> re-exported under a shorter name, score as well as all 17 on their own
> (102% and 115%). We state the circularity this carries: code imports
> symbols by their shortest public names, so a symbol with a short public
> path also has more ways to be matched by the usage label.

For a slide:

- PR-AUC 0.252 (95% CI 0.192–0.397); floor 0.078.
- 2.25x popularity (1.30–4.85x); 1.38x a logistic regression on the same
  features (1.08–1.83x).
- Beats popularity at all 14 cut dates, every date's interval above
  1.0x; the lift runs 2.25x–5.96x with the date.
- precision@10 0.247 (17 upgrades); nDCG@20 0.576 (11 upgrades).
- What it rests on: reachability. Two features alone match all 17.

**For the site**, replacing §30.3's (no median, F40):

> Beats a popularity baseline at every evaluation cut date, by 2.2x to
> 6.0x depending on the date, and at every date the lower end of its 95%
> interval stays above 1x. Measured on releases published before 28 July
> 2026; later releases are held back, unseen, for the final evaluation.

**For the demo**, replacing §31.2's:

> cryptography 46.0.7 -> 47.0.0 changed 30 public names. Downstream code
> uses 7 of them. BreakRank's top 10 holds 5 of those 7, the one ten
> packages use among them; reading the list in any fixed order would
> find 2.3 of them in the first 10. Across the 9 comparable releases the
> model never trained on, its top 10 beats that random order at 8.

And the failure, from the same list: `ConcatKDFHash`, used by 3
packages, is ranked last. Its path is deep, it is not exported and it
has no shorter name; everything the model reads says "obscure", and the
model trusts how short a name is above everything else. §31.2's coda
stands: the label measures use, not breakage, and the changelog's real
break, the binary curves, is used by almost nobody.

## 33. F1 narrowed, and the all-clear moves into the pipeline (10 Oct)

The API side answered on 9 Oct. The all-clear (F15, item 12) is decided by the
pipeline, option (b), once F1 has been changed in two ways. §33.1 was
written and pushed before `scripts/version_count.py` read the real data.
The count goes in §33.2, the retrain in §33.3 and the load in §33.4.

### 33.1 The rule, fixed before the count

**What changes.** F1 (§23) took out any change to six names, judged by
the last part of the symbol alone: `__version__`, `__VERSION__`,
`__version_tuple__`, `version`, `VERSION` and `version_tuple`. The two
changes are to WHERE those names count, not WHICH names:

1. **Only a changed value**, as F39 does (§32.1). A removed `__version__`
   breaks every line that reads `pkg.__version__`. Flask and Werkzeug
   have both deprecated theirs, and it is one of the most imported names
   there is, so it is the last change the site should hide. A removal,
   or any other kind of change to these names, stays in the model. So
   does one more case, found in review before the count: griffe reports
   `__version__ = "1.0"` turned into the bare annotation
   `__version__: str` as a changed value, `'1.0' -> unset`. The value is
   gone and code that reads it fails, as after a removal, so a value
   changed to `unset` stays. For F39's own reason (§32.1, a removal stays
   a change) the same holds for its names from today.
2. **The bare names only directly in a module.** `version`, `VERSION`
   and `version_tuple` are also a submodule (`packaging.version`), a
   method, or a class's own attribute. setuptools-scm writes `version` and
   `version_tuple` beside the dunders in a package's `_version.py`, and
   there they are the package's version, so they go; anywhere else they
   stay. The dunders go wherever they sit. The API side named `version` and
   `VERSION`; `version_tuple` is the same case and follows them.

**How "directly in a module" is judged: by griffe's own words.** griffe
names the changed object by its path inside its module, just before its
sentence for the kind:

    .../pkg/_version.py:5: version: Attribute value was changed: ...
    .../requests/adapters.py:193: HTTPAdapter.max_retries: Attribute ...

A bare name there is an attribute of the module itself. That is griffe's
statement, not a guess from the spelling: a rule that took CapWords for a
class would call `PIL.Image` one, and it is a module. griffe resolves an
alias to its target before it reports a changed value, so the symbol is
always the module's path and that name. An explanation that is empty or
cannot be read leaves the row in the model. When in doubt the row stays,
because hiding a real change is the worse mistake for a tool whose job is
to warn. The database keeps the same text as `detail.griffe_message`,
usually with the file and line taken off (ml/db.py), and the rule reads
either form. build.py and `db_model_check.py` decide with one function,
`version_strings()` in build.py, and the loader and the deletion step
will use it too (step 3 below).

**What the count reports** (`scripts/version_count.py`, read only, from
labelled.csv):

- F1's and F39's rules until 10 Oct and from it, side by side: rows in
  dev and in the holdout, the used ones (dev only), and the upgrades
  each leaves with nothing in it;
- what comes back into the model, by name and by why, with an example;
- what still goes, by name, and every symbol behind the bare names (up
  to 40, most downloaded first), so anyone can check that each is the
  package's own version;
- the all-clear before and after: releases with nothing left once F1 and
  F39 have run, the ones that leave it, and the most downloaded
  packages' all-clear releases, for the site's analysed_clean preset
  (the API side asked for one);
- what the loader will stop writing;
- the holdout, counts only: the rows and pairs that come back, its
  fingerprint before and after, how it stands against the frozen list,
  and whether each label still clears the gates.

**What follows, whatever the count says.** The narrowing ships: it
corrects what counts as a change, and the all-clear is the API owner's
call (item 12). It is not a model choice. No name is added or removed
after the count. If a module-level `version` turns out to be something
other than the package's version, a file format's say, §33.2 lists it
for the hand audit and the rule stands. Then:

1. **One retrain**, measured as F39 was (§32.3): build.py; the seven
   reference dates (`stability.py --at`) set beside 9 Oct's by
   `compare_sweeps.py`; the sweep at its own dates; train.py; stories.py;
   the load under the same name. The path-length baseline the API side asked
   about (§30.3) rides the same retrain, by its own rule fixed before it
   runs (§34).
2. **The holdout.** Rows coming back into it change its pair set and its
   fingerprint. ml/holdout.py allows that, on condition that the fix is
   named wherever the numbers are quoted; §33.2 names it.
3. **The database**, after the API side applies migration 007 (10 Oct). The
   loader stops writing F1 and F39 rows, and writes a release with
   nothing else as analysed_clean with n_changes 0. A deletion step of
   its own, not db_prune, removes the rows already there, so db_prune's
   5% guard stands: its dry run prints the count, and it deletes only
   when given that count as `--expect`, in one transaction, after a Neon
   branch has been made as a restore point. db_prune then runs on what
   is left, after its dry run and the API side's OK. Nothing writes the status
   'unknown' before 007 is on Neon, or its CHECK rejects it.
4. **The second all-clear**, a release none of whose changes is imported
   by a scanned package, is the API side's, in the API, and is not called all
   clear. It reads: "None of these N changes is imported by any of the
   ~1,500 packages we scanned." Zero imports is not zero use: the usage
   index is built from import statements and is close to blind to
   methods (§11.6).

Tested by `scripts/test_version_count.py`, four cases: the rule, written
out again in the test; build.py's drop; the count, checked against counts
made in the test, including a holdout fingerprint equal to the one
build.py's holdout.csv has; and what the count refuses. Twenty-eight
guards were broken on purpose, ten in build.py's rules and eighteen in
the count, and each turned a check to FAIL. An independent review before
the count found the `unset` case, and a title spelled in letters the
first pattern missed; both are in the rule above and in the test.
`test_features.py`'s version rows now carry griffe's explanation, as
changes.csv's do. `db_model_check.py` counts version-string and
metadata rows with a score by build.py's two functions. On a scratch
Postgres built from migrations 001-006, with eleven scored rows, it
counted the two version strings (a changed `__version__` and a module's
`version`; not a removed `__version__`, one changed to `unset`, a removed
submodule, a class's `VERSION`, or a `VERSION` with no griffe message)
and the two metadata changes (`__copyright__` and `__version_info__`; not
an `__author__` changed to `unset`), and read 0 for each once those
scores were gone.

### 33.2 The count (10 Oct)

`scripts/version_count.py`, run 10 Oct after §33.1 was pushed (9dd095b),
on the labelled.csv the 9 Oct model was built from.

| | rows | dev (used) | holdout | upgrades emptied |
|---|---|---|---|---|
| F1 until 10 Oct | 1,769 | 1,400 (378) | 369 | 868 |
| F1 from 10 Oct | **1,757** | 1,390 (375) | 367 | 866 |
| F39, unchanged by today's rule | 58 | 58 (9) | 0 | 29 more, with F1 |

**12 rows come back into the model**, 10 in dev (3 used) and 2 in the
holdout:

- 5 removed `__version__`, 1 of them used (iniconfig 0.1 -> 1.0.0 among
  them), and 1 whose kind changed (aioitertools 0.7.0 -> 0.7.1);
- prompt_toolkit 3.0.52 -> 3.0.53's `__version__` and `VERSION`, both
  changed to `unset` and both used: the case the review found, in a
  package downstream code reads;
- 3 removed objects named `version` (the submodule `mcp.shared.version`
  in mcp 1.30.0 -> 2.0.0 among them), 1 in dev and 2 in the holdout;
- 1 class attribute, babel's `CommandLineInterface.version` (2.11.0 ->
  2.12.0).

**What F1 still takes**: `__version__` 1,459 rows (167 packages),
`version` 118, `VERSION` 99, `version_tuple` 45, `__version_tuple__` 36.
The bare names come from 33 symbols, all listed by the count. Each sits
in a version or metadata module (`_version`, `version`, `consts`,
`__about__`) or at the top of its package, and each reads as that
package's own version; pydantic.v1's is the bundled v1's.
`kubernetes.aio.setup.VERSION`, the one in a setup module, is for the
hand audit to confirm. No name was added or removed.

**The all-clear**: 897 releases before, **895** now (735 in dev, 160 in
the holdout). Two leave it, each because its only change now stays:
iniconfig 0.1 -> 1.0.0 (`__version__` removed) and aioitertools 0.7.0 ->
0.7.1 (`__version__` changed kind).

**The holdout** takes back 2 rows and no pair: still 191 pairs,
fingerprint 9b524ece19cf, 191 of the 351 frozen pairs, 160 gone (F1), 0
added. The gates do not move: `label` 140/14/10, `label_scoped`
206/23/15, `label_alias` 263/19/13.

**What the loader will stop writing**: 1,815 rows of labelled.csv, where
the old rules gave the API side's 1,827. Against the 27,900 rows it counted in
the database that is still 6.5%, over db_prune's 5%, so the deletion
step of its own (§33.1, step 3) stands. It counts again in the database
itself, which also holds rows from earlier loads.

**The analysed_clean preset** sent to the API side (its item h): cryptography
50.0.0 -> 50.0.1 (25 Aug 2026), whose only change is `__version__`. It is
the same package as the first preset, 46.0.7 -> 47.0.0, with nothing to
fix. Others on the list: boto3 1.43.95 -> 1.43.96, packaging 26.1 ->
26.2, idna 3.18 -> 3.19.

10 dev rows come back, 3 of them used, among 16,570. The retrain (§33.3)
measures what that does, at the seven reference dates, with the
path-length baseline beside it (§34).

### 33.3 The retrain (10 Oct)

Run 10 Oct on the code of dab0f26, which pushed §34.1 and §35 before
anything was scored. `git status` afterwards showed only
`artifacts/ranker.txt`.

**What went.** build.py printed F1's **1,757 rows** (380 positive under
`label`) and **866 upgrades**, then F39's 58 rows and 29 more upgrades,
as §33.2 counted. Dev is 16,580 rows, 10 more. The single split still
cuts at 5 Apr: train 14,626 rows (3.08% used), test 1,954 (1,510
changes, 190 upgrades), 2 rows more than 9 Oct's and 2 used ones more
(155 against 153), floor 0.0793. The holdout is 4,873 rows, 2 more: 191
pairs, fingerprint 9b524ece19cf, every label clearing its gates as
before.

**At the seven reference dates, before and after**
(`compare_sweeps.py`, 9 Oct's sweep against today's, PR-AUC by
scikit-learn's convention, as §35 kept it for this comparison):

| cut | lift over popularity | PR-AUC | test rows | nDCG@20 | CV's choice today |
|---|---|---|---|---|---|
| 2025-08-07 | 5.67x -> 4.80x (down) | 0.2730 -> 0.2308 | 11,023 -> 11,027 | 0.5876 -> 0.5611 | 15/0.02/100, 17 trees |
| 2025-10-06 | 5.85x -> 5.38x (down) | 0.2841 -> 0.2607 | 10,268 -> 10,271 | 0.5925 -> 0.5796 | 15/0.02/10, 11 |
| 2025-12-03 | 5.19x -> 6.50x (up) | 0.2452 -> 0.3068 | 9,663 -> 9,666 | 0.5553 -> 0.5817 | 15/0.02/10, 236 |
| 2026-01-18 | 5.23x -> 4.19x (down) | 0.2599 -> 0.2080 | 7,956 -> 7,959 | 0.6283 -> 0.6094 | 31/0.05/100, 7 |
| 2026-03-02 | 3.11x -> 3.05x | 0.1764 -> 0.1728 | 4,911 -> 4,914 | 0.4904 -> 0.5352 | 15/0.05/10, 80 |
| 2026-04-02 | 4.34x -> 4.44x | 0.2737 -> 0.2788 | 4,251 -> 4,253 | 0.6180 -> 0.6748 | 15/0.05/30, 18 |
| 2026-05-04 | 2.27x -> 2.03x | 0.2783 -> 0.2509 | 1,621 -> 1,623 | 0.6464 -> 0.6691 | 31/0.05/10, 36 |

Median lift 5.19x -> 4.44x, worst 2.27x -> 2.03x; four dates moved by
more than 0.25x, three down and one up. Before and after, the model
beats popularity at 7/7, by more than its interval at 7/7, and the line
at 7/7 (median 1.33x today). precision@10's median is 0.277 both times.

**What it says about F1's narrowing: nothing that can be read.** 12 rows
came back, 10 of them in dev and 3 of those used; 2 to 4 sit in each
test half, and the holdout's 2 enter no sweep. Across the two retrains
since 5 Oct (F39's on 9 Oct, and this one), CV has picked another
setting at six of the seven dates, and at the seventh (2026-01-18) the
same setting with 7 trees instead of 87 (§30.3). At 2025-12-03, where
the lift rose by 1.31x today, it picked 31/0.05/100 with 22 trees on
5 Oct, 31/0.05/10 with 83 on 9 Oct and 15/0.02/10 with 236 today. The
narrowing ships by §33.1 whatever the sweep did: it corrects what counts
as a change.

**F43. A retrain that changes a few rows moves a date's lift by more
than the fix being measured.** Each date's model is refitted, its
setting and size chosen again by CV (F7, §30.1), on training data a fix
changes by a few rows. Today 10 dev rows moved a date by up to 1.31x; on
9 Oct F39's 58 moved one by 0.85x; and in §32.3 a one-day shift of 7
rows moved one by 0.41x under the same setting and tree count. The 95%
intervals resample upgrades with the model held fixed, so none of this
is in them. What held through every retrain is the two counts the
write-up rests on: the model beats popularity, and its interval stays
above 1.0x, at 7/7 (against the line the count went from 6/7 to 7/7).
*Fix:* a fix's effect on the tuned model is read from counts at every
date, never from one date's move or from a median (F40's rule, now for
fixes too), and compare_sweeps.py's "moved by more than 0.25x" line says
how far the sweep moved, not what the fix did; the write-up says the
intervals leave refits out, with today's 5.2x to 6.5x (§35.2); and item
15 (F25) weighs it, since path length alone has nothing to refit.

**The sweep at its own dates**, which train.py quotes: 2025-08-07,
2025-10-10, 2025-12-05, 2026-01-21, 2026-03-05, 2026-04-05, 2026-05-06.
The first falls on a reference date and repeats its numbers, so the two
sweeps hold thirteen distinct dates. Five of the seven moved a day or two
from 9 Oct's (§32.3), so these are not a before and after. Median lift
3.53x (2.28x–6.29x); beats popularity 7/7, interval above 1.0x at 7/7,
the line 7/7 (median 1.29x). model_run's notes read "median 3.53x min
2.28x max 6.29x".

F40's two releases still sit between the two sets of dates (numbers in
this paragraph by the old convention, the only one 9 Oct has). sglang
0.5.10 leaves the test half between 2026-04-02 and 04-05, and the lift
falls from 4.44x to 2.61x, as on 9 Oct (4.34x to 2.25x). pandas 3.0.0
leaves it between 2026-01-18 and 01-21, with pycparser 3.0, pyparsing
3.3.2 and five small releases (1,319 rows in all, §32.3), and the lift
now falls only from 4.19x to 3.53x, against 5.23x to 2.55x on 9 Oct. The
model's PR-AUC moved at both dates since 9 Oct: 0.260 to 0.208 at
2026-01-18, and 0.146 to 0.201 at 2026-01-21. F43 again: the refit moved
both, so how much of 9 Oct's halving was pandas's own cannot be read.

**The single split** (5 Apr). CV chose 7/0.05/30 as on 9 Oct, its folds
stopping at [28, 30, 62]: 30 trees against 20.

| | today | 95% interval | 9 Oct (§32.3) |
|---|---|---|---|
| PR-AUC (floor 0.079) | 0.294 | 0.239–0.427 | 0.252 |
| lift over popularity | 2.61x | 1.65–5.22 | 2.25x |
| lift over the line | 1.59x | 1.25–2.04 | 1.38x |
| precision@10, 17 upgrades | 0.282 | 0.190–0.380 | 0.247 |
| nDCG@20, 11 upgrades | 0.595 | 0.439–0.746 | 0.576 |

Each number is inside the other's interval, and F43 says how to read the
move. With ties averaged (§35.1): PR-AUC 0.289, lift over popularity
2.79x (1.73–5.41), path length alone 0.265 (§34.2). Gain: public_depth
34.1%, kind 19.8%, name_length 15.2%, release_size 7.9%, module_depth
5.5%; four features at zero (was_deprecated_before, is_private,
inherited_by, bump).

**The stories again** (§31.1's rules, today's model). Still 9
candidates; the top 10 beats a random order at all 9 (8 on 9 Oct),
finding 28 of 85 used changes against 13.1. **The rule picks redis 7.3.0
-> 7.3.1** (5 Jun 2026): 42 public changes, 3 used, and the model's top
3 are those 3, where a random order would put 0.7 in the top 10. All
three are new
default values for parameters of one constructor,
`redis.client.Redis.__init__` (`driver_info`, `lib_name`,
`lib_version`), each "used by 2 packages" because 2 scanned packages
import `Redis`. The label cannot see whether either passes those
arguments, so the story is one symbol found three times, and it is told
that way (§35.2). By §32.1 the demo story follows the rule.

**The failure is sharper.** In cryptography 46.0.7 -> 47.0.0,
`PBKDF2HMAC`, the change the most packages use (10), is 27th of 30 (8th
on 9 Oct): public_depth 5, module_depth 5, not in `__all__`, no shorter
export path, everything the model reads saying "obscure". The list now
starts with x509's `RevokedCertificate` (1 package), `DeprecatedIn46`
(none), `PublicKeyTypes` (3) and `PrivateKeyTypes` (6). Ranks 5 to 10
are six `EllipticCurveOID` entries for binary curves, part of the
removal the changelog names, which no scanned package uses; the one
binary-curve class among the ranks printed, `SECT163R2`, used by 1
package, is 16th.
§31.2's coda stands: the label measures use, not breakage, and
PBKDF2HMAC's change of kind is probably a reimplementation.

### 33.4 The load (10 Oct)

From acd7dbf: `lambdarank-label_alias-tuned` re-loaded under its own
name, 21,452 scores (replacing 21,440), all written 2026-10-10. The 12
rows that came back hold scores now, and by the narrowed rules
version-string rows with a score read 0, package-metadata rows 0.
trained_at is unchanged (2026-10-05), so the API needed no restart, and
/health named the model. model_run's pr_auc reads 0.2938, scikit-learn's
convention, until evaluate()'s default moves (§35.1); the write-up's
number is 0.289. The rest is 9 Oct's: 23,267 breakage rows sent, 27,900
in the table, 232 releases with no status the files can establish, and
F32's four packages on which releases.csv and changes.csv disagree.

### 33.5 The database, step 3 of §33.1: 'unknown', the rows the loader stops writing, the deletion step (12 Oct). The rule, fixed before the run

The API side applied migration 007 on 12 Oct: `release.analysis_status` accepts
`unknown` and it is the column's default. Written before any of it ran,
and pushed first. Nothing here adds, renames or drops a column; tables,
the key, the upsert and the scores stay as they are.

**What the loader writes from this round (ml/db.py).**

1. **A release the files cannot establish is written as `unknown`.**
   That is a release changes.csv names only as the older side of a pair
   and releases.csv gives no usable row for (§14's agreement rule, in
   release_plan): 232 of them on 9 Oct (§33.4). Until now the loader
   wrote them with no status, a new row took the column's default,
   `analysed` before 007, and the site read "diffed, changes found, 0
   changes" for a release nobody compared; 007's own comment names the
   232. From today they are written `unknown`, n_changes 0, where the
   database's CHECK accepts the value, which the loader reads from the
   constraint as before. On a row already in the table, `unknown`
   replaces only the pair `analysed` with n_changes 0, which was never a
   verdict but the old default on a row written without one; a real
   status (analysed_clean, no_baseline, analysis_failed, no_source,
   yanked) stays, since an earlier load's files established it and
   today's merely do not. On a database without 007 the loader writes no
   status for them, as before, and says so. After the release upsert the
   load counts the rows still reading `analysed` with 0 changes, which
   should be 0, or name releases outside today's files, each of which is
   then looked at (cryptography 48.0.1, the API side's question of 12 Oct, is
   either one of the 232 or one of these).
2. **The loader stops writing the rows F1 and F39 take out of the
   model.** build.py's own two functions decide, `version_strings()` and
   `metadata_strings()` (§33.1, §32.1), from the symbol, the kind and
   griffe's explanation: the functions build.py drops by before any
   feature is computed, and db_model_check.py counts by. A release left
   with nothing is written **analysed_clean with n_changes 0**: it was
   diffed, and what the diff found was its version string, which is not
   a change. n_changes counts the rows written, once per database key
   (`written_counts`): griffe reports pygments' `CppLexer.tokens` twice
   for one release and the loader drops the second before the insert
   (§8), so until today that release's n_changes was one more than its
   rows; now the count is the rows the table holds, which is also what
   the deletion step recounts to. The agreement check between
   releases.csv and changes.csv (release_plan) still compares the
   ingest's own counts, which include those rows, because both files came
   from the ingest; only what is written changes. Expected from today's
   files: 1,815 rows fewer than changes.csv holds (§33.2's count, made
   on labelled.csv, which has changes.csv's rows) and 895 releases
   analysed_clean that read `analysed` today (§33.2's all-clear, the
   holdout's 160 among them).
3. **The dry run says the same**: the rows it would not write, by rule,
   and the releases it would write as unknown. **db_extras.py** (read
   only) builds "what we sent" from the same rows, so after the deletion
   step it does not report 1,815 rows as sent and missing; the ones still
   in the table it counts on a line of their own.

**What the deletion step removes (scripts/db_drop_versions.py, new).**
Every breakage row already in the table that the same two rules mark,
reading `symbol_path`, `kind` and `detail.griffe_message`, whichever load
wrote it: the rows of today's files and the rows of earlier loads alike,
since the rule is about what a row is, not which run wrote it. Not the
rows of the package `breakrank-fixture`, which are the API side's (§8.1, §13.3);
they are counted and left. With a row go its prediction rows, which are
earlier models' (path length's and the model's current scores exclude
these rows: 0 and 0 in db_model_check on 10 and 12 Oct, §33.4, §36.4).
In the same transaction every release that lost rows has n_changes
recounted from the table, and one left with none and reading `analysed`
becomes analysed_clean, as the loader would write it. The script's
default is a dry run of SELECTs only, which prints the count by rule and
by name, its share of the table, the releases affected and the ones left
with nothing, and the predictions by model version. `--expect N` deletes,
and only when N is the count the script computes at that moment, so the
number the API side read is the number that goes; any other N stops it before
the transaction opens. What to expect: at least §33.2's 1,815, since
those rows are in the table, plus the same kind of row from earlier
loads, so between 1,815 and about 2,800 of the 27,900, 6.5% to 10%. A
count outside that bracket means the rule read something the two
functions would not, and the run stops there. The order on Neon: the dry
run; its output to the API side; a Neon branch made as the restore point; the
delete with `--expect`; then `python ml/db.py` without `--scores`, since
the scores stand, which writes the 232 as unknown and the counts the
table now has; then db_prune's dry run. db_prune's 5% guard is untouched,
because none of this went through it.

**db_prune.py** names the rows the deletion step is for as a category of
its own, counted and never deleted there. Until today it could not see
them: the ones in today's changes.csv counted as "ours" and were skipped
without a word, and the ones from earlier loads were split between
superseded and aged out (an independent review of this section checked
the first wording, which said a dry run would have refused at 6.5%, and
found it false: against a scratch table holding the 62 rows of a test
dataset, the old db_prune read "would delete 0 rows"). It reads the
explanation from the table for that. **db_model_check.py** counts them in
the whole table too, not only among the rows with a score, so the
deletion's effect is one number: 0 after.

**Tested by** `scripts/test_db_loader.py`, three cases added (9 to 11,
23 checks): the rows not written and the release left clean, with the
agreement check on the ingest's counts and n_changes once per key, on a
second fixture that has one row of each kind the rule distinguishes (a
changed `__version__`, a module's changed `version`, a changed
`__copyright__`, a removed `__version__`, a `version` changed to `unset`,
a class's `VERSION`, and that one reported twice under one key); the dry
run on a file of nothing but version strings; the `unknown` upsert with
007, without it, and without 005; and check_schema reading the CHECK
constraint, assuming `unknown` only when it names it. And
`scripts/test_db_drop.py`, new, seven cases and 34 checks: the rule
applied to rows as the table holds them, a row with no explanation
included (a dunder goes on its name, a bare `VERSION` stays); the fixture
skipped and counted; the plan (which releases lose rows, which are left
with none, and that a `no_baseline` release left with none does not
become clean); the transaction's order and the guard on the clean
update; `--expect` (none: a dry run that opens no transaction; wrong:
refused before one opens; right: deletes and reads the table again; an
empty table: nothing opened); db_prune's category, first whatever else
the row is, the fixture's rows left in the aged-out group as before; and
db_extras's count, reading the griffe message out of `detail` as a dict,
a string or nothing. Both files pass on pandas 2.2.3 and 3.0.2.
Thirty-seven guards were broken on purpose, twenty in the loader, twelve
in the deletion step, three in db_prune and two in db_extras, and each
turned a check to FAIL; two first made the test crash instead, and the
test was changed to fail cleanly. The independent review also found the
rows of this section's first draft that the code did not match: the
second fixture had no module-level `version` whose value changed to
another value, db_extras had not been changed and would have reported
every row the loader stopped writing as "sent and not in the table", the
dry run crashed on a file of nothing but version strings, and n_changes
counted a duplicate key twice; each is fixed above and tested.

**And against a real Postgres**, the whole sequence, on a 7,874-row
dataset made for it (dbint's synthetic changes.csv with griffe-shaped
explanations and 71 rows added: 51 version strings, 11 metadata strings
and 9 that look like them and stay; 7 of the 62 are all that 6 new
releases have): migrations 001 to 006, the old loader (3b9c469), which
wrote 486 releases, 60 of them `analysed` with 0 changes, and 7,874
rows; then by hand what Neon has and the files do not: a
`breakrank-fixture` release with a version string among its rows, two
releases from an earlier load with one such row each (`analysed` and
`no_baseline`), and an earlier model's 1,176 scores, 58 of them on such
rows; then migration 007. On that table: db_prune's dry run read 64
in the new category, 2 aged (the fixture's), 0 to delete;
db_model_check 52 version-string and 12 metadata rows in the table; the
deletion step's dry run 64 (0.8% of 7,878), 48 releases losing rows, 8
left with none, 7 of them to become clean; `--expect 63` refused with
nothing deleted; `--expect 64` deleted 58 predictions and 64 rows,
recounted 48 releases, 7 now analysed_clean, and read 0 marked rows
after. What stayed is exactly the 9 that should (removed `__version__`s,
`Config.VERSION`s, `version` to `unset`, removed `__author__`s) and the
fixture's. Then the loader: 60 `analysed`/0 became `unknown`, the 6
only-a-version-string releases were written analysed_clean, every
release's n_changes equals its rows in the table, the earlier-load
`analysed` release reads analysed_clean and the `no_baseline` one still
`no_baseline`; a second load changed nothing. And the upsert's CASE on
its own: an unknown release set by hand to `no_baseline` stayed, one set
to `analysed`/0 became `unknown`, one set to analysed_clean stayed. The
sequence was run three times, the last on the code delivered, and once
more by the independent review on a server and a dataset of its own,
rebuilt from the same script byte for byte, with the same numbers every
time; db_extras before the deletion step read 2 rows not sent (the
fixture's) and 64 the loader no longer writes, 0 sent and missing, and
after it 2 and 0. The Neon runs go in §33.6.

### 33.6 The runs on Neon (13 and 15 Oct)

Code: 0920244 (§33.5, pushed first), 5ed6683 (the loader, the deletion
step, db_prune, db_extras, db_model_check and the two test files), both
13 Oct after all 20 test files passed on the Mac; c9f6f23 (15 Oct,
`scripts/db_drop_split.py`, read only, for the API side's question below).
Everything below was run from the Mac against production, in the order
§33.5 fixed, and every number it predicted came out as predicted.

**The dry runs, 13 Oct, read only.** The deletion step: 27,900 rows in
the table; **2,336 marked** (8.4%), 2,270 version strings and 66
package-metadata strings; by name `__version__` 1,924, `version` 140,
`VERSION` 120, `version_tuple` 45, `__version_tuple__` 36,
`__version_info__` 18, `__copyright__` 13, `__date__` 12; no
`breakrank-fixture` row among them; 1,812 releases lose rows, 1,131 are
left with none, 1,120 of those read `analysed`; the prediction rows on
them are two old runs', lambdarank-label_alias 58 and
lambdarank-label_scoped 1,465, none path length's or the tuned
fallback's. Inside §33.5's bracket of 1,815 to about 2,800. db_prune: 14
un-importable, 58 superseded, 4,040 aged out, **2,336 in its new
category**, would delete 72 (0.3%). db_model_check: path-length 21,452
predictions from one day, 0 and 0 with a score, and in the whole table
2,270 and 66. The API side read the dry run's numbers (the raw output reached
it with the results) and made the Neon branch
`pre-version-drop-2026-10-15` from production as the restore point, set
never to auto-delete, and said go.

**The split (15 Oct, `db_drop_split.py`, before the delete), the API side's
question**: of the 2,336, **1,815 are rows of today's changes.csv**,
§33.2's count to the row (the file itself: 1,815 by rule, 1,815 distinct
keys), and **521 came from earlier loads**, every one in a release that
has left the six-release window (0 in a release today's files still
name). Of the 1,131 releases left with nothing, **895 are named by
today's files**, §33.2's all-clear, and the file's list and the table's
agree on every one (895 in both, 0 file only, 0 table only); 236 are
earlier loads' only.

**The delete**, `--expect 2336`: 1,523 prediction rows and 2,336
breakage rows in one transaction; n_changes recounted on 1,812 releases,
1,120 of them analysed_clean; rows the rules mark afterwards, 0.
Statuses before: analysed 2,915 (n_changes summing to 23,274),
analysed_clean 636, analysis_failed 61, no_baseline 178, no_source 24,
yanked 37; 3,851 releases.

**The load**, `ml/db.py` without `--scores`, its dry run first and
identical: 23,268 changes, 39,154 used symbols, 314 packages (164 with
no packages.csv row, F32); 351 packages and 3,204 releases written;
releases.csv 2,053 rows, agreeing on 183 packages, disagreeing on 4
(boto3, botocore, filelock, idna), 164 packages uncovered; statuses
written analysed_clean 1,531, analysed 1,141, no_baseline 178,
analysis_failed 61, yanked 37, no_source 24, **232 as unknown**, 140
pre_release and 34 dev_release skipped; **not written 1,815** (1,757
version strings, 58 metadata), 895 releases left with nothing and
written analysed_clean; **21,452 rows sent, 25,564 in the table**
(27,900 less 2,336), one duplicate key dropped before insert, 807 private
rows kept; usage_index 39,154. And the line §33.5 asked for: **316
releases still read `analysed` with 0 changes, none of them in today's
files** (absl-py 2.3.0, aiofile 3.11.1 and 3.12.0, aiosqlite 0.18.0,
argcomplete 3.6.1 to 3.7.0, and 308 more).

**After.** db_prune 14 / 58 / 4,040 / 0 in the new category, would delete
72, not run. db_model_check: path-length 21,452 (trained_at 2026-10-12
07:18:28, pr_auc 0.2651), lambdarank-label_alias-tuned 21,452,
lambdarank-label_alias 21,440 (58 fewer), lambdarank-label_scoped 17,669
(1,465 fewer), v0-fake 6; 0 and 0 in the whole table. db_extras: 21,452
keys built, 1,815 not sent, 0 sent and missing, 4,112 in the table not
ours (14 + 58 + 4,040, the fixture's among the aged), 1,353 release rows
not from changes.csv, 82,019 prediction rows. Statuses after: analysed
1,566 (n_changes summing to 23,797), analysed_clean 1,756,
analysis_failed 61, no_baseline 178, no_source 24, **unknown 229**,
yanked 37; still 3,851 releases, and the moves reconcile: analysed fell
by 1,349, which is the 1,120 that became clean and the 229 that became
unknown; clean rose by 1,120; nothing else moved.

**229, not 232.** Three of the 232 kept a real status, as the rule says
they must: boto3 1.43.87, botocore 1.43.87 and openai 3.6.0 read
analysed_clean, established by an earlier load from a releases.csv that
agreed on them then; today's disagrees on boto3 and botocore, and does
not cover openai, or 3.6.0 would not be among the 232. Found by running
release_plan on the files and reading the three back.

**cryptography 48.0.1**, the API side's question of 12 Oct, reads
analysed_clean with 0 changes and 0 rows. releases.csv records it as
`analysed, 1`, cryptography is not among the four packages the files
disagree on, so changes.csv has that one row for it, and the load wrote
the release analysed_clean, which it does only when every row is a
version string or a metadata line: 48.0.0 -> 48.0.1 changed its version
string and nothing else. (A first look with `awk` read 20 rows for it
and was wrong: changes.csv's third column is version_from, and the 20 are
the 48.0.1 -> 49.0.0 pair, 49.0.0's 19 rows plus its version string.)
The rest of the package: 46.0.4 no_baseline; 46.0.5, 46.0.6, 46.0.7 and
50.0.1 analysed_clean; 47.0.0 35 rows, 48.0.0 6, 49.0.0 19, 50.0.0 13.
The API side adds 50.0.1 as the site's third preset, the one-click "nothing
broke".

**What the table still gets wrong, all of it outside today's files**
(a read-only report, 15 Oct): 159 releases have an n_changes that is not
their row count (156 `analysed`, 2 `analysed_clean` that have rows, 1
`no_baseline` that has rows); the 316 `analysed` with 0 changes are 151
that have rows, whose count is merely stale, and 165 that have none,
which nobody compared; no `unknown` release has rows. The loader cannot
speak for any of these, since today's files do not name them, and the
deletion step recounted only the releases it touched. **What follows:**
one repair step, with its rule written here first (§33.7): n_changes set
from the table for every release; `unknown` for an `analysed` release
with no rows that today's files do not name; the two clean releases with
rows and the no_baseline one decided by hand and named; and db_prune
taught to recount the releases it deletes from, before its 72 rows go,
which the API side agreed can wait for that. The Neon branch stays until its
site checks are done.

### 33.7 The repair of what earlier loads left behind. The rule, fixed before the code (15 Oct)

What §33.6 found is one thing in three forms: a release's `n_changes`
and `analysis_status` were written by the load that saw it, and nothing
since has read them against the rows the table actually holds. The
loader upserts and never removes (§8), db_prune deleted 3,745 rows on
16 Sep (§13.3) and recounted nothing, and before 25 Sep a release the
loader could not classify took the column's default, `analysed` with 0
changes (§33.5). Today's files cannot fix it, since the loader writes
only the releases they name. So a repair step of its own,
`scripts/db_repair_counts.py`, with these rules, and nothing else:

1. **n_changes is the rows in the table**, for every `analysed` release,
   whatever load wrote it, with one exception: a release the loader
   COUNTS, a version_to of today's changes.csv (the loader writes a count
   for no other release, §33.5's `written_counts`), keeps the loader's
   count when the table holds MORE rows for it than that. Those extra
   rows are earlier loads' and this run did not produce them, which is
   db_prune's "superseded" and db_prune's to remove, with its own
   recount, so the step lists such releases and leaves them. Fewer rows
   than the loader's count can only mean rows deleted since the load, and
   is recounted. (Corrected on 15 Oct before any run, on the independent
   review's two findings. The first wording said "for every release" and
   claimed the step would change nothing for a release today's files
   name, which is false whenever such a release carries a superseded row:
   the repair would have raised its count above the loader's and the next
   load lowered it again, until db_prune removed the row; on Neon the 58
   superseded rows of §33.6 sit in exactly such releases. The second
   wording excluded every release today's files name, which left a
   release named only as a version_from, or only by a releases.csv row,
   with a stale count forever: the loader writes no count for those, and
   db_prune classes their rows as aged out.) A release of any other
   status with no rows and a count that is not 0 is set to 0 as well: a
   count of rows that are not there.
2. **An `analysed` release with no rows that today's files do not name
   becomes `unknown`.** Before 25 Sep that is how a release nobody
   compared was written (the older side of a pair, with the default of
   the day), and nothing has established it since; `analysed` says
   "diffed, changes found", which is false for a release with none. A
   release today's files do name is the loader's to write, and the step
   leaves it alone and lists it (none qualifies after a load: §33.6; one
   named only by a releases.csv row of a disagreeing package would stay
   as it is, since the loader does not write those either).
3. **A release of any other status that has rows is not repaired by
   rule** (analysed_clean, no_baseline, no_source, yanked,
   analysis_failed, unknown). The two kinds of fact contradict each other
   (a verdict of nothing found, or nothing to compare against, beside
   rows that say something was found), and which is stale cannot be read
   from the table. The dry run lists each with its rows, and the decision
   is written here, release by release, before anything is done about it.
   Today there are three (§33.6). One case resolves itself: a hold whose
   release today's files name has, by definition, rows this run did not
   produce, which db_prune removes as superseded and recounts; a hold on
   a release outside today's files stays a decision.
4. **Nothing else moves**: no row is deleted, no status other than
   `analysed` is changed, and a release today's files name keeps what the
   loader wrote.

The script is a dry run by default (SELECTs only) that prints the
releases it would change, by what changes, with the ones under rule 3
listed in full; `--expect N` applies rules 1 and 2 in one transaction
only when N is the number of releases it would change at that moment,
and refuses otherwise, as `db_drop_versions.py` does. Expected on Neon
today, from §33.6's report: the 165 `analysed` releases with no rows set
to `unknown`, and of the 156 `analysed` releases whose count is not
their rows, all but the ones holding db_prune's 58 superseded rows
recounted (151 of the 156 read 0; the version_to releases with more
rows than their count are listed and left to db_prune); the dry run's
own number is the record. Afterwards every release's n_changes equals
its rows, except the rule 3 holds and the releases db_prune has yet to
visit, so the sum over releases is the table's 25,564 less those rows.

**db_prune.py** learns the same rule 1 for the releases it deletes rows
from: after its delete, in the same transaction, each such release's
n_changes is set from the table (where the database has the column), and
a release left with no row at all is printed by name and not relabelled
by db_prune: an `analysed` one outside today's files becomes `unknown`
on the repair step's next run (rule 2), and a named one is the loader's.
Its 72 rows (14 un-importable, 58 superseded, §33.6) go only after this
round, with the API side's OK and a dry run, as before.

The order on Neon: the repair's dry run; its output to the API side with the
rule 3 decisions proposed; the apply with `--expect`; the read-only
checks (db_model_check, db_extras, the status count by SQL; the loader
is not run, and its dry run reads only the files, so it has nothing to
say about the table); then db_prune's dry run and, with the OK, its
delete; then the repair's dry run once more, for the releases db_prune
emptied, and its apply if there are any. Tested by a new
`scripts/test_db_repair.py` and additions to `scripts/test_db_drop.py`,
on both pandas versions and against a real Postgres built from 001-007
that reproduces §33.6's three forms, with guards broken on purpose, as
every round since §33.

**The code and what it was tested by (15 Oct, after the rule above was
pushed as 0809eb9; the correction to rule 1 and the wording of the
emptied releases came from the review of this code, before any run).**
`scripts/db_repair_counts.py`: a dry run of SELECTs only that prints
each rule's releases by name (the first twelve), the counted releases
with more rows than the loader's count, and the rule 3 holds in full
with their rows; `--expect N` applies rules 1 and 2 in one transaction (the
counts, then the status, the status update guarded by "still
`analysed`, still no rows") and reads the table again; a database whose
CHECK does not name `unknown` is refused before anything. "Today's files
name" is read in the broad sense: changes.csv's version_to and
version_from, and any releases.csv row whatever its status; the loader's
`load_frames` now reads the version columns as text, as `load_releases`
and `score_everything` already did, so a file whose versions all look
like numbers cannot turn "1.10" into "1.1" on the way (the review's
finding; no such file exists today). db_prune.py recounts, in its
delete's transaction, every release it took a row from, skips the
recount and says so on a database without migration 005 (the review
found the first version crashed there), and prints by name, status
unchanged, any release left with no row. `scripts/test_db_repair.py`,
five cases and 28 checks, on a seventeen-release fixture with one of
every kind the rule distinguishes (a stale count up and down, never
compared, named by changes.csv only, named by releases.csv only, clean
with rows, no_baseline with rows, a stale count on an empty clean
release, a release in both rules, an unnamed `analysed` release with
rows that rule 2 must never touch, a counted release with more rows than
its count that rule 1 must never touch, a counted one with fewer, a
version_from-only one and a releases.csv-only one with stale counts
that rule 1 must recount); `scripts/test_db_drop.py` gains a ninth case
(51 checks now): the recount's SQL and read-back, and db_prune's whole
delete path through a stand-in engine, the two deletes, the recount and
the names of the emptied, and the same on a database without the column.
Both pass on pandas 2.2.3 and 3.0.2. Twenty-seven guards were broken on
purpose, twenty-one in the repair step and six in db_prune, and each
turned a check to FAIL; three survived first (rule 2 without its "no
rows" condition, a prune that skipped the recount, and rule 1's
exclusion read off the broad set instead of the counted one) and the
fixtures were strengthened until they were caught; the 41 of §33.5 still
are. An independent review of the first version found rule 1's
deviation from rule 4 and then, in the fix, the exclusion drawn too
wide; the pre-005 crash; the "decided by hand" wording on emptied
releases (which rule 2 decides); the version dtype; and four wordings in
the printed output. Each is fixed and the ones that are code have a
check.

Against a real Postgres: §33.5's scratch table (001-006, the old loader,
the fixture, the earlier-load releases, 007) plus the forms of §33.6
seeded by hand, pkg00 0.0.3 `analysed` 0 with 2 rows, 0.0.4 `analysed` 0
with none, 0.0.5 analysed_clean with a row, 0.0.6 no_baseline with a row,
0.0.7 `analysed` 5 with 2 rows, 0.0.8 `analysed` 2 with two
un-importable rows, a stale row in pkg01 99.0.1 (a release of today's
files whose own rows were all its version string, analysed_clean after
the deletion step) and a stale row in pkg02 2.0.2 (a live `analysed`
release, count 15). The deletion step and the load ran as in §33.5. Then
the repair's dry run: rule 1 0.0.3 (0 -> 2) and 0.0.7 (5 -> 2), rule 2
0.0.4, pkg02 2.0.2 listed as named with 16 rows against the loader's 15
and left, rule 3 holds 0.0.5, 0.0.6 and pkg01 99.0.1 with their rows, 3
releases to change; `--expect 2` refused with nothing changed; `--expect
3` recounted 2 and relabelled 1 and read 0 still to change, 3 holds;
afterwards 0.0.3 `analysed` 2/2, 0.0.4 `unknown`, 0.0.7 `analysed` 2/2,
the holds and pkg02 untouched, and the sum of n_changes 7,820 against
7,824 rows, the 3 hold rows and pkg02's stale row the difference. A
second load and a second dry run changed nothing. Then db_prune: dry run
2 un-importable, 2 superseded (99.0.1's and 2.0.2's stale rows), 8 aged,
0 in §33.5's category; `--yes` deleted 4 rows, recounted 3 releases and
printed two left with no row, pkg00 0.0.8 `analysed` and pkg01 99.0.1
analysed_clean, neither relabelled. The repair's dry run then listed
0.0.8 under rule 2 and `--expect 1` set it `unknown`; at the end the only
two releases whose count is not their rows are the two true holds,
0.0.5 and 0.0.6, which is what the rule says. The Neon runs go in §33.8.

### 33.8 The repair and the prune on Neon (15 Oct)

Code: 76cd729 (§33.7's rule as corrected on review, the repair step,
db_prune's recount, the loader reading versions as text), pushed after
test_db_repair.py (28 checks), test_db_drop.py (51) and
test_db_loader.py (55) passed on the Mac. Before the apply the API side made a
second restore point, the Neon branch `pre-repair-2026-10-15`, from
production after §33.6's round, so that a bad repair would roll back
only the repair. Everything below ran from the Mac against production,
in §33.7's order, and every number the API side and these notes predicted came
out as predicted.

**The repair's dry run** (read only): 3,851 releases. Rule 1, 151
counts to set from the table, all of them from 0 (aiofile 3.12.0 0 -> 1,
argon2-cffi 21.2.0 0 -> 15, ast-serialize 0.10.0, 0.11.0 and 0.11.1
0 -> 2, and so on). Rule 2, 165 `analysed` releases with no rows to
`unknown` (absl-py 2.3.0, aiofile 3.11.1, aiosqlite 0.18.0, argcomplete
3.6.1, and so on). No release left to the loader. Five counted releases
with more rows than the loader's count, left for db_prune: anthropic
1.0.0 (count 367, 387 rows), debugpy 1.8.22 (5, 6), jedi 0.20.0 (15, 19),
scikit-learn 1.7.0 (67, 69), wrapt 2.2.0 (39, 70); their extra rows,
20 + 1 + 4 + 2 + 31 = 58, are db_prune's 58 superseded rows to the row.
Rule 3, three holds, listed with their rows: importlib-metadata 9.0.0
(analysed_clean, one row, `exercises.normalize_perf`), typedload 2.36
(analysed_clean, one row, `gensetup.CLASSIFIERS`), and pydantic-ai-slim
2.37.0 (no_baseline, three rows, the `engine_spec` value of three
durability classes). 316 releases to change, §33.7's 165 and the 156
less the five. The API side read it, agreed, and agreed to leave the five and
the three for later.

**The apply**, `--expect 316`: 151 recounted and 165 set to `unknown` in
one transaction; afterwards 0 still to change and the 3 holds. The
read-only checks: 25,564 rows; path-length's 21,452 scores; 0
version-string and 0 metadata rows; db_extras 0 sent and missing, 4,112
not ours (14 / 58 / 4,040). Statuses: analysed 1,401 (n_changes summing
to 25,501), analysed_clean 1,756, analysis_failed 61, no_baseline 178,
no_source 24, unknown 394, yanked 37; 3,851. Two reconciliations, the
second the API side's: 25,501 + 58 (the five) + 5 (the holds' rows) = 25,564;
and against 9 Oct, analysed 2,915 - 1,120 - 229 - 165 = 1,401,
analysed_clean 636 + 1,120 = 1,756, unknown 229 + 165 = 394, the other
300 unchanged.

**db_prune**, its dry run 14 un-importable (all ast-serialize), 58
superseded (in the five releases above), 4,040 aged out, 0 in §33.5's
category; would delete 72 (0.3%). With the API side's OK, `--yes`: 63
prediction rows (all lambdarank-label_scoped's, 17,669 -> 17,606) and 72
breakage rows deleted; n_changes set from the table on the 10 releases
that lost rows (the five, and five of ast-serialize); five left with no
row at all, ast-serialize 0.9.0, 0.10.0, 0.11.0, 0.11.1 and 0.11.2,
`analysed`, named and not relabelled. Its output went to the API side from the
terminal as `prune_done_first_run.txt`: the command was run a second
time by mistake, found nothing to delete, changed nothing, and wrote
over /tmp/prune_done.txt.

**The repair once more**, as §33.7's order says: the dry run had rule 1
at 0, rule 2 the five ast-serialize releases, the db_prune line at 0,
the 3 holds; `--expect 5` set the five to `unknown`, 0 recounted, 0
still to change. The five fit rule 2 more than formally: their only rows
had an un-importable root, and §9.5 found ast-serialize's to be
`crates.`, a build directory, so whatever an earlier ingest compared, it
was not the library.

**Final**, every number the API side listed in advance: 25,492 rows (25,564 -
72); path-length 21,452 scores; 0 and 0; db_extras 4,040 not ours, all
aged out, 0 sent and missing, nothing left to delete; 81,956 prediction
rows. Statuses: analysed 1,396 (n_changes summing to 25,487),
analysed_clean 1,756, analysis_failed 61, no_baseline 178, no_source 24,
unknown 399, yanked 37; 3,851. Every release's n_changes is now its rows
in the table, except the three holds, whose 5 rows are the difference
between 25,487 and 25,492. That is the end of step 3 of §33.1.

**Two answers for the record.** The three of the 232 that kept a status
(the API side's question): boto3 1.43.87, botocore 1.43.87 and openai 3.6.0,
analysed_clean (§33.6). And the wording of `unknown`: the API side changes the
site's text from "we have not compared it with the one before it" to
"we can't confirm it was compared with the one before it", and these
notes follow. Rule 2 of §33.7 says "nobody compared", which is stronger
than the evidence: a load from before releases.csv existed could have
diffed one of the 165, found nothing and left no trace. What it means,
and all it means, is that nothing establishes the release was compared.
The releases given to check the text with: idna 3.11, one of the 229
the files cannot establish, and absl-py 2.3.0, one of the 165. The API side's PR
carries the text and cryptography 50.0.1 as the third preset, and the API side
deletes both Neon branches after the site checks.

**What is left of the database work, one small round with its rule
first (§33.9): the three holds.** importlib-metadata 9.0.0 and typedload
2.36 each carry one row from a file outside the library, an exercises
module and a setup-generation script, of the kind §10.1's layout fix
stopped the ingest from reading; today's run re-analysed both releases
and found nothing. db_prune counts a release as re-analysed only when
today's changes.csv has it as a version_to, so it keeps those rows as
aged out. pydantic-ai-slim 2.37.0's three rows are true findings from a
window that started before it; today's window starts at it, releases.csv
calls it no_baseline, and the loader wrote that over a release an
earlier load had compared. Both are rules about which verdict wins, and
they are written before any code touches them.

### 33.9 The three holds. The rule, fixed before the code (18 Oct)

§33.8 left three releases whose status and rows contradict each other,
and both contradictions come from one gap. The loader and db_prune read
"today's run compared this release" from changes.csv alone, and
changes.csv records only the pairs that produced rows. The rest of a
run's verdicts are in releases.csv (§14): the releases compared and
found clean, and the ones the run did not compare, each with its reason.
§33.5 made the loader trust releases.csv where it agrees with
changes.csv; db_prune has not caught up with that, and the loader trusts
it one step too far in the other direction. So two rules, one for each
script, and nothing else; no schema changes, no migration.

**Rule A, db_prune: a release is re-analysed today when today's files say
the pair that produced its rows was run.** That is when changes.csv has
it as a version_to, as before, OR when releases.csv, for a package the
two files agree on (§33.5's agreement check, the loader's own
`release_plan`), gives it `analysed_clean`. The ingest writes
analysed_clean in exactly one place (run_ingest.py's stage 4), after
`diff_series` ran the pair (previous -> V) and returned nothing, which is
§13.2's definition of superseded word for word: the pair was re-run and
did not produce the row. Nothing else counts: a release that is only a
version_from, or that releases.csv calls no_baseline, analysis_failed,
no_source or yanked, or whose package the two files disagree on, was not
re-analysed, and its rows stay aged out, as §13.2 found and §8 decided
(no_baseline is §13.2's version_from-only case by name, so this rule
cannot bring that bug back). The set is computed once, in ml/db.py
(`live_releases`), from the plan the loader writes from, so db_prune and
the loader read the same files the same way. The API side's fixture is in no
file and is untouched, as before.

What follows on Neon: importlib-metadata 9.0.0's `exercises.normalize_perf`
and typedload 2.36's `gensetup.CLASSIFIERS` are superseded, deleted and
their releases recounted (0 -> 0) and named as left with no row, status
unchanged, which for these two is now true. The dry run should read 0
un-importable, 2 superseded, 4,038 aged out, 0 in §33.5's category,
would delete 2 (0.0%); `--yes` deletes 2 breakage rows and whatever
prediction rows sit on them (the dry run does not count those; the
delete reports them), recounts 2 releases and names both; 25,490 rows
after. Expected only if today's releases.csv names both releases
analysed_clean in packages the files agree on, which is how they came to
read analysed_clean on 15 Oct; the two read-only lines below confirm it
before anything runs.

**Rule B, the loader: a status that says today's run did not compare a
release does not replace a verdict from a run that did.** The three such
statuses are no_baseline (the window started at it), analysis_failed
(its download or diff failed) and no_source (no sdist today); each
describes today's run, not the release. For a release the table holds as
analysed_clean, the status and count stay as they are, rows or no rows
(with rows it is §33.7's rule 3 hold, which of the two is stale cannot be
read from the table, and it stays listed; the review asked for this
order to be stated, since the next sentence would otherwise claim it).
For any other release the table holds rows for, whatever its status
reads, the loader writes `analysed` with n_changes equal to those rows:
rows under a release are the findings of a comparison and `analysed` is
what they mean, and the status that reads there is whatever a load since
has stamped over it, which is how pydantic-ai-slim 2.37.0 came to read
no_baseline with three rows. Otherwise the status is written as before.
This is §33.5's rule for `unknown` applied to the three: today's files
merely do not establish the comparison, and an earlier load's did. The
rows counted are every row of the release, so the rule assumes the
deletion step of §33.5 has run, as it has (§33.6): on a table still
holding version-string rows a release with nothing else would read
`analysed` until that step emptied it. Two statuses are deliberately
not under it. `yanked` is PyPI's statement about the release itself, not
about our run, and the site should say it, so it is written as before; a
yanked release with rows would be §33.7's rule 3 hold, and none has any.
That is the one judgement in this rule and it is the API side's to overturn.
And today's `analysed_clean` over a release with rows is written as
before: today's run compared the pair and found nothing, the rows are an
earlier run's, and rule A removes them. Today's verdict wins.

What this has been doing since 25 Sep: when a package's window rolls
forward, the release that becomes its oldest was the version_to of a
pair in the load before, and each load since has written no_baseline
over that verdict. The verdicts so overwritten are gone (nothing records
them, and the Neon branches that held them are deleted), so the rule
cannot restore them; from here on they are kept. On Neon today, with the
same files as 15 Oct, exactly one release changes, pydantic-ai-slim
2.37.0, no_baseline -> `analysed`, n_changes 3: every other release
today's files call not compared already reads so, with no rows. The load
prints the releases it kept this way, by name, and separately the
analysed_clean releases of today's files that still hold rows (rule A's,
db_prune's to remove; 0 if db_prune ran first, as the order below has
it). The loader's dry run reads only the files, so it states rule B and
leaves the names to the load; before the apply, the evidence is the
repair step's dry run, which reads the table and now says, for each rule
3 hold, which of these two rules resolves it, or that neither does and
why (today's files do not name it, or name it only as the older side of
a pair, or its package disagrees or is not loaded, or they call it
yanked, or rule B keeps the table's analysed_clean over its rows), and it
is decided by hand. Rule B
is read off today's releases.csv through the loader's own code, not off
the table's status, so the note says what the next load will do and
nothing else (the review's finding: the first version read the table's
status, which is right only while the table and the file agree, as they
do on Neon today, and promised a load for releases the loader will never
write). Rule A is asked first; read this way the two cannot both apply,
since a re-analysed release is analysed or analysed_clean in the file.

Expected after both, every number from §33.8's finals: 25,490 breakage
rows (25,492 - 2); path-length's 21,452 scores; 0 version-string and 0
metadata rows; db_extras 4,038 not ours, all aged out, 0 sent and
missing, nothing left to delete. Statuses: analysed 1,397 (n_changes
summing to 25,490, the table's count, with no exception left),
analysed_clean 1,756, analysis_failed 61, no_baseline 177, no_source 24,
unknown 399, yanked 37; 3,851. The repair step's dry run: nothing for
rules 1 and 2 to change, 0 holds. Prediction rows 81,956 less the ones
on the two deleted rows.

The order on Neon: the two read-only lines (what releases.csv says about
the three, and which pairs of their packages changes.csv holds); the
three dry runs, db_prune's, the loader's and the repair step's (all read
only), to the API side, who makes a fresh restore branch; `db_prune.py --yes`
(rule A); `ml/db.py` without `--scores` (rule B; the scores stand); the
read-only checks: the repair step's dry run, db_model_check, db_extras,
the status count by SQL. Tested, before any of it, by additions to
`scripts/test_db_loader.py`, `scripts/test_db_drop.py` and
`scripts/test_db_repair.py` on both pandas versions, against a real
Postgres built from 001-007 with the three forms seeded, with guards
broken on purpose, and an independent review, as every round since §33;
recorded below when done.

**The code and what it was tested by (18 Oct, after the rule above; the
review's two findings are folded into the rule's wording above and
recorded here).** `ml/db.py`: `COMPARED` and `NOT_COMPARED` (yanked in
neither); `planned_statuses()`, the status today's files establish per
release as the loader plans it (release_plan's known, the fixture package
left out whatever a file says), and `live_releases()`, rule A's set, the
COMPARED ones of those; `table_state()`, one query before any write
(status, count and rows per release); `shield_verdicts()`, rule B, pure,
returning the rows to write, the ones kept and today's analysed_clean
releases that still hold rows; `describe_shield()`. `write_all` reads the
table and shields before the release upsert, where the database has the
status column, and prints both lists by name; the dry run states the rule
over the plan's not-compared releases and leaves the names to the load.
`scripts/db_prune.py` takes its live set from `live_releases(changes,
load_releases())`. `scripts/db_repair_counts.py` reads the same two
functions and says, for each rule 3 hold, what settles it, rule B through
`shield_verdicts` itself on that one release, and changes nothing else
(§33.7's rule 4 holds: the live set and the statuses feed only the
note, and the note reads the packages the loader loads, packages.csv's
and changes.csv's, so a package only releases.csv names is nobody's
until packages.csv lists it, as for the loader). Tests:
`test_db_loader.py` case 12 (14 checks: twelve chosen pairings of table
state and incoming status, among them the table's analysed_clean over
rows kept under a not-compared status and today's analysed_clean over
the table's analysed_clean with rows, Neon's two rule A holds' shape;
the load's SQL order, the pre-005 path, the dry run's line),
`test_db_drop.py` case 10 (8: the live set with, without and with a
disagreeing releases.csv, the fixture package in a file, classify, and
db_prune's dry run through a stand-in engine), `test_db_repair.py` (10
more, on a fixture rebuilt so no release appears twice: holds of every
kind the note distinguishes, among them a release the table calls
no_baseline that today's file calls analysed_clean, rule A's; one the
table calls unknown that the file calls no_baseline, rule B's; one in no
file, one yanked today, one whose analysed_clean the rule keeps over its
rows, one in a package only releases.csv names, with and without a
packages.csv row). 69 / 59 / 38 checks, both pandas versions, the other
eighteen test files unchanged and passing. Thirty-nine guards broken on purpose
(A1-A4, B1-B20, P1-P2, R1-R13, the last six of the R's and the last two
B's written from the review's findings): thirty-eight caught, each at
the first run after the fixtures above; R1, rule B asked before rule A,
survives and must, since read off the file the two rules cannot both
apply. The 41
of §33.5 and 27 of §33.7 re-run and still caught (two re-pointed at lines
this round moved).

The independent review found: (1) the repair step's note read rule B off
the table's status where the rule speaks of today's file, right on Neon
only because the 15 Oct load used the same files, and wrong in general
(a release in no file of today's, with no_baseline in the table, was
promised a load that will never come); fixed as above, with the fixture
cases that showed it. (2) Rule B's two sentences both covered the
table's analysed_clean with rows and the code chose the first without
the rule saying so; the rule now says it, and a check pins it. On the
second pass: the note's reading of "named" omitted the loader's package
filter (fixed, with a check); the claim that one run had shown both
orders end the same, when it had shown one order and an idempotent
second load (both orders now run, below); an overclaim about case 12's
coverage (reworded above). Also noted and taken: the fixture package
could have become live through a releases.csv row (now excluded by
name); rule B counts every row and so assumes the deletion step has run
(stated above); one wording in the load's output. The numbers and the
no-crash paths (pre-005, pre-007, no releases.csv) were checked and
found right.

Against a real Postgres: §33.7's whole sequence first (001-006, the old
loader, the fixture and the earlier loads, the three forms, 007, the
deletion step, the load, repair --expect 3, prune --yes, repair --expect
1), then §33.9's forms seeded (pkg00 0.0.9 yanked with a row, pkg00
0.0.10 analysed_clean with none, pkg03 0.0.1 analysed_clean with a row)
and a releases.csv built to agree with the scratch changes.csv (every
version_to analysed with the ingest's raw count, each package's oldest
version_from no_baseline), naming pkg00 0.0.5 analysed_clean, 0.0.6 and
0.0.10 no_baseline, 0.0.9 yanked and pkg03 0.0.1 analysed_clean with
pkg03's first count off by one so the files disagree on it. The repair's
dry run: nothing for rules 1 and 2, four holds, 0.0.5 rule A, 0.0.6 rule
B, 0.0.9 "today's files call it yanked", pkg03 0.0.1 "today's files do
not name it, or its package disagrees". db_prune's dry run 0 / 1 / 9 /
0, would delete 1. The loader's dry run: 61 not-compared releases, the
rule stated. The load was run FIRST here, on purpose, to see the other
line: rule B kept 2 (0.0.6 no_baseline -> `analysed` 1; 0.0.10 kept
analysed_clean), 1 analysed_clean of today's with a row still in the
table (0.0.5); then db_prune --yes deleted that row, 0 predictions,
recounted 0.0.5 and named it, analysed_clean, left with no row; a second
load kept the same 2 and found 0 still with rows; the repair's dry run
then showed the two true holds and nothing to change; at the end 7,821
rows and n_changes equal to rows everywhere but those two. Then the same
sequence once more from scratch in Neon's order, the prune first: it
deleted the same row and named 0.0.5, the load then kept the same 2 and
found 0 analysed_clean of today's with rows (the line §33.9 predicts for
this order), db_prune's dry run had nothing to do, and the end state was
the first run's line for line. Saved as run46/sequence_pg62.txt and
sequence_pg63_prune_first.txt in the session's scratch space. The Neon
run goes in §33.10.

### 33.10 The holds round on Neon (18 Oct)

Code: d7e7084 (§33.9's rule alone, pushed first) and c851bbf (the code,
the tests and the rest of §33.9), after all 21 test files passed on the
Mac. The API side read the rule before the code ran anywhere, agreed with both
rules and with leaving `yanked` out of rule B ("PyPI's statement about
the release, not about our run, so a yanked release with rows should be
a hold rather than an overwrite"), and checked the expected numbers its
own way: 25,492 - 2 = 25,490 rows; analysed 1,396 + 1 = 1,397 with
n_changes 25,487 + 3 = 25,490, "so the old 5-row gap was exactly the
three holds"; 3,851 releases with only no_baseline down one; 4,038 + 2
the 4,040 not-ours rows of §33.8.

**The files, read only.** releases.csv: importlib-metadata 9.0.0
analysed_clean, typedload 2.36 analysed_clean, pydantic-ai-slim 2.37.0
no_baseline. changes.csv: importlib-metadata 9.0.0 only as the older
side of 9.0.0 -> 9.0.1, pydantic-ai-slim 2.37.0 only as the older side
of 2.37.0 -> 2.38.0 (17 rows), typedload 2.36 not at all. The shape both
rules were written for.

**The three dry runs**, sent to the API side before anything was applied. The
repair step: 3,851 releases, nothing for rules 1 and 2, the three holds
each with its rule: importlib-metadata 9.0.0 and typedload 2.36 "rule A:
today's files re-analysed it, so db_prune removes these rows as
superseded", pydantic-ai-slim 2.37.0 "rule B: the next load writes
`analysed` with these rows as its count". db_prune: 0 un-importable, 2
superseded, 4,038 aged out, 0 in §33.5's category, would delete 2
(0.0%). The loader: the 15 Oct dry run plus the rule B line, 263
not-compared releases in the plan (178 + 61 + 24). The API side: "All three
match §33.9 on my side"; then made the Neon branch pre-holds-2026-10-18
from production and gave the go-ahead in the agreed order.

**db_prune --yes** (rule A): 2 prediction rows (lambdarank-label_scoped's,
17,606 -> 17,604) and 2 breakage rows deleted; n_changes set from the
table on the 2 releases that lost rows; both named as left with no row,
importlib-metadata 9.0.0 and typedload 2.36, analysed_clean, status
unchanged and now true.

**The load** (rule B), `ml/db.py` without `--scores`: statuses written
analysed 1,142 and no_baseline 177 against the dry run's 1,141 and 178,
the one release the rule moves; the rule B line named it,
"pydantic-ai-slim 2.37.0: no_baseline in the file; written analysed,
n_changes 3 (3 row(s) in the table)", with "analysed_clean today with
rows still in the table: 0" (db_prune had gone first) and 0 releases
still reading `analysed` with 0 changes; 232 written as unknown as
before; 21,452 sent, 25,490 in table.

**The read-only checks.** The repair step's dry run: rule 1 0, rule 2 0,
rule 3 holds 0, nothing to change, the first time since the table
existed. db_model_check: 25,490 rows, path-length's 21,452 scores (12
Oct), 0 version-string and 0 metadata rows in the whole table. db_extras:
0 sent and missing, 4,038 not ours, all aged out, nothing to delete.
Statuses: analysed 1,397 (n_changes summing to 25,490, the table's
count), analysed_clean 1,756, analysis_failed 61, no_baseline 177,
no_source 24, unknown 399, yanked 37; 3,851; 81,954 prediction rows
(81,956 - 2); releases whose n_changes is not their rows: 0. Every number
§33.9 and the API side wrote down in advance.

**What this leaves.** Every release's n_changes is its rows in the table,
every status beside rows is `analysed`, and no release holds a verdict a
later load stamped over. The API side checked the three on the site the same
afternoon: importlib-metadata 9.0.0 and typedload 2.36 read
analysed_clean with "We analysed this release and found no breaking
changes", pydantic-ai-slim 2.37.0 reads `analysed` with its three
`_durability` rows hidden as private (the look said in advance to
expect, not a failed load), /health still names path-length, and the
own counts matched: 25,490 rows, analysed 1,397 summing to 25,490, every
other status unchanged, 0 holds. The API side then deleted pre-holds-2026-10-18.
That closes the round, and with it the database work of §33.1 step 3,
begun in §33.5. From here the loader keeps an earlier run's verdict on
every load, so the no_baseline count stops growing by one per package
each time a window rolls forward.

## 34. Path length alone: the baseline the ablation points to (10 Oct). The rule, fixed before the run

**F41. No baseline ranks by path length alone, and the model leans on
it most.** The API side, 9 Oct: "since the model leans mostly on import-path
length (§30.3), have you measured a baseline that ranks by path length
alone? A reviewer who reads §30.3 will ask whether we beat that, not
just popularity." It has not been measured. The closest result is the
ablation's: a LightGBM given only the two reachability features scored
102% of the full model on 5 Oct and 115% on 9 Oct (§32.3). That is a
model fitted on two features, not a rule anyone could write down.
*Fix:* the baseline and the rule below. §34.1 was written and pushed
before the baseline was scored on the real data. The verdict is §34.2:
no difference the rule can see, on either measure.

### 34.1 What is compared, how it is judged, and what each outcome means

**The baseline, `path`.** Each change scores minus its `public_depth`:
the number of dots in the shortest public name a user can write for the
symbol, from the package's own alias graph (labels.py; `pandas.read_csv`
is 1, though griffe reports it at depth 4). Shortest import path first.
Nothing is fitted, so it needs no training rows. A row with no depth
scores as the deepest in its test half. Most rows tie, since the depth
takes a handful of values, and within one depth the order means nothing,
which is what "path length alone" means. So ties are averaged out:
precision@10 and nDCG@20 break them by metrics.py's fixed random order,
as for every baseline, and PR-AUC is the average precision expected over
every order of the ties, computed exactly (F42, §35), for path and for
the model it is set against. It is a strong baseline and partly
circular, like the feature: code imports a symbol by its shortest public
name, so a short path also gives the usage label more ways to match
(§32.3). That is why it is the one to beat.

**Where it is measured.**

- At the seven reference dates of §23.5, in the retrain's
  `stability.py --at` run (§33.1, step 1): at each date the model that
  ships (lambdarank, `label_alias`, binary relevance, tuned by CV) and
  `path` are scored on the same test half, and each row carries the
  model's lift over path with its 95% interval (`lift_vs_path`,
  `lift_vs_path_lo`, `lift_vs_path_hi`). `scripts/path_verdict.py` reads
  that file and applies the rule. Nothing is refitted for it.
- On the single split: train.py prints `path` in its block of
  tie-averaged numbers, with the paired 95% interval of the model's lift
  over it and path's precision@10 and nDCG@20, and writes `path`,
  `lift_vs_path` and `lift_vs_path_95` into model_run's notes. Read, not
  ruled on.
- On the holdout, once, when it is opened: final_eval.py puts path's
  PR-AUC, the model's lift over it with its interval, and path's nDCG@20
  in the NOTES block, beside the tie-averaged lift over popularity (§35).
  The ledger's columns stay as they were.

**Two questions, two verdicts.** The write-up makes two kinds of claim, and
path length could match the model on one and not the other.

1. **Across releases**, PR-AUC over the pooled test half: does the model
   put the used changes of every upgrade above the unused ones better
   than path length does? At each date, r = model PR-AUC / path PR-AUC,
   both with ties averaged (`pr_auc_ties` and `path` in the sweep).
   - The model wins: r > 1 at 6 or more of the 7 dates, and the median r
     is 1.25 or more.
   - Path length wins: r < 1 at 6 or more, and the median r is 0.80 or
     less.
   - No difference the rule can see: anything else.
2. **Within an upgrade**, nDCG@20 over the upgrades rankable at 20, which
   is the product's own question: does the model order one upgrade's
   changes better?
   - The model wins: its nDCG@20 is higher at 6 or more of the 7 dates.
   - Path length wins: path's is higher at 6 or more.
   - No difference the rule can see: anything else.

Values are compared as the sweep stores them, PR-AUC and nDCG@20 to four
places, and each ratio is read to four places, as the sweep stores
`lift_vs_path` and its report prints the median: a tie at four places is
higher for neither, and a median that reads exactly 1.25x or 0.80x
counts. precision@10 is printed beside the second verdict and not ruled
on, as in §25.3.

Why these numbers: §29.1's, for its reasons. PR-AUC's floor moves from
date to date, and the ratio puts one date's two numbers on one scale;
1.25 is §24.1's quarter, as a ratio. nDCG@20 already runs from 0 to 1 at
every date with no floor of its own, so it is judged by the count alone,
as §25.3 judged graded relevance. 6 of 7 because a coin does that about
one time in sixteen, and the dates share most of their data, so that is
a floor on chance, not a p-value.

**It checks itself.** path_verdict.py gives no verdict unless every row
is stamped as the shipped model is run (`label_alias`, lambdarank, tuning
cv, binary relevance, holdout from 2026-07-28; sweep rows carry the label
and objective from today), the file holds exactly the seven dates of
§23.5, none skipped, and the path and tie-averaged columns are there: a
sweep written before this change has none.

**What each outcome leads to.** The write-up's wording follows the two
verdicts, whatever they are.

- Across releases, the model wins: the write-up adds the ratio, its median
  and range over the seven dates, beside the lift over popularity.
- Across releases, path length wins, or no difference: the write-up says
  that ranking by the shortest import path does as well across releases,
  so the lift over popularity is path length's, not the model's; item 15
  (F25), whether a simpler model should ship, moves up and gets its own
  rule.
- Within an upgrade, the model wins: the write-up says the model orders an
  upgrade's changes better than path length at that many of 7 dates.
- Within an upgrade, path length wins, or no difference: the write-up says
  that inside one upgrade the shortest path first does as well, and does
  not claim the model's ordering adds to it. What the project adds is then
  the pipeline around the ordering: griffe's diff, the usage-checked
  label, the all-clear, and the fixer.

Tested by `scripts/test_path_baseline.py`, six cases: average precision
with ties averaged (§35), against every order of the ties on small
cases, against sklearn where nothing ties, with weights as copies, and
through one resample of the intervals worked by hand; the baseline
(minus public_depth, nothing fitted, so flipping every training label
moves no score; a row with no depth scored as the deepest);
`metrics.tie_averaged`, the one place every tie-averaged number comes
from, against the same numbers worked out in the test on a test half
whose model scores tie, then the sweep's row, its stamps and its report;
train.py and final_eval.py on a fixture where a symbol's parameter rows
tie; the rule at every edge on both measures, ratios read to four
places; and the verdict on files, with its refusals, its table printing
each ratio as the rule reads it. Thirty-nine guards were broken on
purpose, across metrics.py, baselines.py, stability.py, train.py,
final_eval.py and the verdict, and each turned the test to FAIL. An
independent review of the code before the run found F42 (§35) and two
smaller gaps, both closed: the verdict did not check a sweep's label and
objective, and the write-up and the verdict read the ratio at different
precision. Then a sweep that `stability.py --at` wrote on the test
fixture was read by the verdict, end to end: its stamps and columns
passed, and its table printed each date's ratio to two places, so a date
the rule counts as lost (0.9985) read 1.00x. It prints four places now.
Nothing was scored on the real data before this was pushed.

### 34.2 The verdict: no difference the rule can see, on either measure (10 Oct)

`scripts/path_verdict.py`, run 10 Oct after §34.1 was pushed (dab0f26),
on the sweep the retrain wrote at the seven dates (§33.3). Its checks
passed: every row stamped as the shipped model is run, the seven dates,
none skipped, every column there. PR-AUC with ties averaged on both
sides (§35).

| cut | floor | PR-AUC, model | PR-AUC, path | model / path | nDCG@20, model | nDCG@20, path | precision@10, model | precision@10, path |
|---|---|---|---|---|---|---|---|---|
| 2025-08-07 | 0.0278 | 0.2298 | 0.1880 | 1.2223x | 0.5611 | 0.6037 | 0.2829 | 0.2914 |
| 2025-10-06 | 0.0288 | 0.2571 | 0.1956 | 1.3144x | 0.5796 | 0.6037 | 0.2676 | 0.2941 |
| 2025-12-03 | 0.0289 | 0.3054 | 0.2232 | 1.3683x | 0.5817 | 0.5855 | 0.2767 | 0.3067 |
| 2026-01-18 | 0.0325 | 0.2033 | 0.2289 | 0.8882x | 0.6094 | 0.6028 | 0.2962 | 0.3192 |
| 2026-03-02 | 0.0362 | 0.1698 | 0.2088 | 0.8132x | 0.5352 | 0.5758 | 0.2238 | 0.2952 |
| 2026-04-02 | 0.0364 | 0.2721 | 0.2537 | 1.0725x | 0.6748 | 0.5490 | 0.2706 | 0.2941 |
| 2026-05-04 | 0.0863 | 0.2446 | 0.2928 | 0.8354x | 0.6691 | 0.5720 | 0.3000 | 0.3133 |
| **median** | | 0.2446 | 0.2232 | **1.0725x** | 0.5817 | 0.5855 | 0.2767 | 0.2952 |

1. **Across releases: no difference the rule can see.** The model is
   ahead at 4 dates and behind at 3, by a median of 1.07x (0.81x to
   1.37x). Winning needed 6 dates and 1.25x; losing, 6 and 0.80x.
2. **Within an upgrade: no difference the rule can see.** The model's
   nDCG@20 is higher at 3 dates and path length's at 4, by a median
   difference of -0.0038.

**precision@10, which §34.1 set aside: path length is higher at all 7
dates** (median 0.2952 against 0.2767). It stays out of the verdict, as
§25.3's did, and is recorded because it points the same way. The write-up
says it. *[F44 (§36): this and the second verdict were measured on one
fixed order of path length's ties; item 15's sweep measures both again
over every order.]*

**Read beside it, not ruled on.**

- At the sweep's own dates (§33.3) the model is ahead on PR-AUC at 5 of
  7 (median 1.10x, 0.85x to 1.33x) and higher on nDCG@20 at 4 of 7.
- On the single split, path length scores 0.265 against the model's
  0.289, a lift of 1.09x (0.78–1.74), with precision@10 0.294 against
  0.282 and nDCG@20 0.549 against 0.595.
- Path length alone beats popularity by 2.5x to 4.8x at the seven dates
  (median 4.1x), where the model does by 2.1x to 6.6x (median 4.7x).
- Against the line, the logistic regression on all 17 features, path
  length's PR-AUC is higher at 5 of 7 dates and 0.0006 lower at a sixth
  (2025-10-06), with medians of 0.223 and 0.187. The line's number is
  still on the old convention (§35 point 2), which read the model up to
  2.6% high at these dates, so the sixth date cannot be called either
  way. The strongest baseline is path length, not the line.

**What follows, by §34.1, both verdicts being "no difference".**

1. The write-up says that ranking by the shortest import path does as
   well across releases, so the lift over popularity is path length's,
   not the model's.
2. It says that inside one upgrade the shortest path first does as
   well, and does not claim the model's ordering adds to it. What the
   project adds is the pipeline around the ordering: griffe's diff, the
   usage-checked label, the all-clear, and the fixer. §35.2 has the
   wording.
3. Item 15 (F25), whether a simpler model should ship, moves up and gets
   its own rule, fixed before anything is fitted for it. F43 is part of
   that question.

This is the ablation's finding (§30.3, §32.3) again, now with nothing
fitted and judged at seven dates fixed in advance: the rule cannot tell
the model apart from how short a symbol's public name is. It answers
The API side's question of 9 Oct.

## 35. F42: a run of tied scores counted as one threshold (10 Oct). What follows was fixed before any number

**F42. PR-AUC counts a run of tied scores as one threshold, which
misstates every ranking with ties.** Every PR-AUC so far comes from
sklearn's `average_precision_score`, which treats a run of tied scores as
one threshold: each positive in the run is credited with the precision at
the run's end. A score that says nothing about the order inside its ties
should be scored as if every order of them were equally likely, which is
how precision@10 and nDCG@20 already treat ties (metrics.py breaks them
by one fixed random order). The two disagree. With labels 1, 0, 1, 0
scored as two tied pairs, sklearn reads 0.5 where the average over the
four orders is 0.667; on synthetic test halves, path length alone read
8-16% below its expectation. Popularity ties every change of a package,
semver every change of a bump, kind_prior every change of a kind, and
griffe_all every row; the model's and the line's scores tie too, wherever
rows share every feature, as a symbol's parameter rows do. So every lift
over popularity quoted so far rests on a convention that misstates both
of its sides, by an amount nobody has measured. Found 10 Oct by an
independent review of F41's code, before F41 ran. *[Measured the same
day, §35.1: across the thirteen dates the old convention read popularity
up to 10.2% high and the model up to 3.4%. With ties averaged the lift
over popularity rises a little: median 4.44x to 4.73x at the seven
reference dates.]*

*Fix:* `metrics.average_precision_ties` computes the expectation exactly
(McSherry and Najork, ECIR 2008). In a run of n rows holding r positives,
with s rows and c positives above it, the row at position p of the run is
a positive with probability r/n, and then has on average
c + 1 + (p - 1)(r - 1)/(n - 1) positives at or above it; summed over the
run and divided by all positives, that is the expected average precision.
With no ties it is sklearn's number, and a row of weight k counts as k
copies of itself, the way the intervals resample. It matched the average
over every order on 200 small cases (`scripts/test_path_baseline.py`).

**What follows, fixed now, before any real number exists:**

1. F41's path baseline uses it from its first run, for path and for the
   model it is set against (§34.1).
2. The retrain measures the rest at no extra cost. Every sweep row
   carries the model's and popularity's PR-AUC with ties averaged
   (`pr_auc_ties`, `popularity_ties`), the lift between them with its 95%
   interval (`lift_vs_pop_ties`, `lift_lo_ties`, `lift_hi_ties`) and
   `beats_pop_ties`. train.py prints and notes the same for the single
   split, and final_eval.py puts them in its NOTES block. Everything
   else keeps the old convention for this retrain, compare_sweeps.py's
   before and after included, so F1's narrowing is measured on its own.
3. Then the write-up moves to ties averaged, for every number, whatever
   the measurement shows: it corrects a measurement and is not a model
   choice, as F1 was not. The old convention's numbers are given once
   beside the new, as the before; §32.3's claims ("beats popularity at
   every date", "2.25x to 5.96x") are restated from the new columns; and
   the site copy follows (the API side). evaluate()'s default changes with it.
4. If, with ties averaged, the model no longer beats popularity at some
   date, or a date's interval reaches 1.0x, the write-up says so at that
   date. Nothing about the model is changed because of it.

### 35.1 Measured (10 Oct)

The retrain (§33.3) carried both conventions, as point 2 set out. At
every date the old convention read both sides high, against their
averages over every order of the ties: the model by 0.4% to 2.6% at the
seven dates, popularity by 1.1% to 10.1% (by 3.4% and 10.2% at most
across all thirteen). So with ties averaged the lift over popularity is
level or higher at six of the seven dates, and 0.01x lower at the
seventh:

| cut | lift, scikit-learn's convention | lift, ties averaged |
|---|---|---|
| 2025-08-07 | 4.80x | 4.84x |
| 2025-10-06 | 5.38x | 5.37x |
| 2025-12-03 | 6.50x | 6.59x |
| 2026-01-18 | 4.19x | 4.19x |
| 2026-03-02 | 3.05x | 3.30x |
| 2026-04-02 | 4.44x | 4.73x |
| 2026-05-04 | 2.03x | 2.11x |
| **median** | 4.44x | **4.73x** |

At the sweep's own dates the median goes from 3.53x to 3.80x (2.34x to
6.37x), and on the single split from 2.61x (1.65–5.22) to 2.79x
(1.73–5.41). Either way the model beats popularity at 7/7, and by more
than its interval at 7/7, at both sets of dates, so point 4 does not
arise.

**Which way the old convention errs depends on the data.** It credits
every positive in a run of ties with the precision at the run's end.
That is below the average over the run's orders when precision falls
through the run, as on the synthetic halves where path read low, and
above it when precision rises through the run, which it does when the
run holds used changes more densely than everything ranked above it.
Popularity's runs are whole packages, and on the real data the old
convention read popularity high at every date, by up to a tenth. The
model's ties are rows that share every feature, as a symbol's parameter
rows do, far fewer, and it read the model high by under 4% at all
thirteen dates.

**What follows.** As §35 fixed before the run: the write-up moves to ties
averaged for every number, in the wording of §35.2 (two numbers that
exist only on the old convention are named as such there); the old
convention's numbers appear once, as the before, in the table above;
§32.3's claims are restated in §35.2; the site copy follows (the API side); and
evaluate()'s default changes. Decided today, on timing only: the
default changes, with intervals()', in item 15's code, the next to touch
metrics.py, so that every number after it comes from one convention,
PR-AUC's own interval and the line's PR-AUC included, and ablate.py
measures on it when it next runs. Until then the write-up quotes PR-AUC
without an interval. *[Made precise the same night (§36.1): in the code
that ships item 15's winner. Item 15's own code adds to metrics.py
precision@10 and nDCG@20 averaged over tie orders (F44) and changes no
default, so its sweep still writes every number §34.2 was ruled on, the
same way.]*

### 35.2 What the write-up says now (10 Oct)

*[Superseded 12 Oct: path length ships, and the wording is §36.5's.]*

Replacing §32.3's paragraph, slide, site copy and demo, until item 15
(F25) decides what ships. PR-AUC with ties averaged throughout (§35.1),
with two exceptions, each named as such where it appears: §32.3's
ablation paragraph, which stands as measured until ablate.py runs again,
since it already says what §34.2 confirms; and the refit example, which
compares with a run that has only the old convention. precision@10 and
nDCG@20 break ties by one fixed random order, as before. *[F44 (§36):
they are restated from their average over tie orders once item 15's
sweep has run.]* The paragraph on the line (§29.3, §30.3) is rewritten
with item 15's result.

**For the write-up:**

> On the held-back test window (1,954 rows: 1,510 distinct changes in
> 190 upgrades), the ranker reaches PR-AUC 0.289 against a floor of
> 0.079, 2.8 times the popularity baseline (95% interval 1.73–5.41).
> Across thirteen cut dates, seven fixed in advance and six more placed
> by the same procedure on the current data, it beats popularity at
> every one, and at every one the lower end of its own 95% interval
> stays above 1.0x. How large the lift is depends on the date, from 2.1x
> to 6.6x, and one release can move it: when sglang 0.5.10, whose 2,296
> changes no scanned package uses, leaves the test half, the popularity
> baseline recovers and the lift falls from 4.7x to 2.8x.
>
> A rule with nothing learned does as well. Listing a release's changes
> by how short their public import path is, shortest first, beats
> popularity by 2.5x to 4.8x at the seven dates fixed in advance. Before
> measuring it we fixed what would count as the model beating it: across
> releases, a higher PR-AUC at six of the seven dates, by a median factor
> of at least 1.25; inside an upgrade, a higher nDCG@20 at six of seven.
> The model's PR-AUC is higher at four dates and lower at three, a
> median factor of 1.07 over the seven; its nDCG@20 is higher at three;
> and the rule's precision@10 is higher at all seven. So the lift over
> popularity is path length's, not the model's, and we do not claim the
> model orders an upgrade's changes better than the shortest path
> first. What the project adds is the
> pipeline around that ordering: the API diff, a label checked against
> real downstream imports, the all-clear for releases with nothing to
> fix, and the fixer.
>
> Inside an upgrade, the model's precision@10 is 0.282 (0.190–0.380)
> over 17 upgrades and its nDCG@20 0.595 (0.439–0.746) over 11. PR-AUC
> is the average precision expected over every order of tied scores
> (McSherry and Najork, 2008); scikit-learn's convention, which counts a
> run of ties as one threshold, read popularity 1% to 10% higher and the
> model under 4% higher. The model's size and settings are chosen by
> time-ordered cross-validation inside each training window. Intervals
> come from 2,000 resamples of whole upgrades with the model held fixed,
> so they leave out how far a refit moves the result: retrained after
> ten rows came back into the data, the model's lift at one date went
> from 5.2x to 6.5x (both by scikit-learn's convention, the only one the
> earlier run has).

For a slide:

- Beats popularity at all 13 cut dates, 2.1x–6.6x with the date; every
  date's interval above 1.0x.
- A rule with nothing learned, shortest import path first, beats
  popularity too, by 2.5x–4.8x. The model does not beat the rule:
  PR-AUC higher at 4 of 7 dates fixed in advance (median ratio 1.07x
  over all 7), nDCG@20 higher at 3 of 7.
- PR-AUC 0.289, floor 0.079; precision@10 0.282 (17 upgrades), nDCG@20
  0.595 (11).
- What the project adds: the API diff, the usage-checked label, the
  all-clear, the fixer.

**For the site**, replacing §32.3's:

> Beats a popularity baseline at every evaluation cut date, by 2.1x to
> 6.6x depending on the date, and at every date the lower end of its 95%
> interval stays above 1x. A simpler rule does as well: listing changes
> by how short their import path is, shortest first. Measured on
> releases published before 28 July 2026; later releases are held back,
> unseen, for the final evaluation.

**For the demo**, replacing §32.3's, since §31.1's rule now picks redis
(§33.3):

> redis 7.3.0 -> 7.3.1 changed 42 public names. Downstream code uses 3
> of them, and BreakRank lists those 3 first; a random order would put
> 0.7 of them in the first 10, on average. Across the 9
> comparable releases the model never trained on, its top 10 beats that
> random order at every one, finding 28 used changes where a random
> order would find 13.1.

Told with it, before anyone asks: the 3 are new default values for
three parameters of one constructor, `redis.Redis(...)`, and they count
as used because 2 scanned packages import `Redis`; whether either passes
those arguments, the label cannot see. The demo shows the ordering, not
that the model beats a simple rule (§34.2). And the failure, from
cryptography 46.0.7 -> 47.0.0: `PBKDF2HMAC`, used by 10 packages, the
most in its release, is ranked 27th of 30. Its path is deep, it is not
exported and it has no shorter name, and the model trusts how short a
name is above everything else. §31.2's coda stands: the label measures
use, not breakage.

## 36. Item 15 (F25): which ranker ships, now that path length alone matches the model (10 Oct). The rule, fixed before the run

**F25, as it stands now.** F25 was "the classifier → ranker comparison
was never made" (§21.6b), and item 15 was to ship whichever won. §34.2
changed the question: the shipped model does not beat a rule with nothing
learned, shortest import path first, on either of §34.1's measures. By
§34.1, item 15 moves up and decides which ranker the site serves and the
report presents, and it was decided on 10 Oct that a rule settles it.
The verdict is §36.2: path length alone ships.

What was known when §36.1 was written: P's and M's numbers at the seven
dates (§34.2). What was not: R, as cross-validation chooses it at the
seven dates, and both tie-broken orders. The ablation's two-feature
model, on R's two features but with the full model's setting and size,
was fitted on the real single split twice (§30.3, §32.3). §36.1 was
written and pushed before any of the new rankers was scored on the real
data. An independent review of its first draft, before the run, found
F44 below, two flaws in the draft's rule and two in its checks, and gaps
in its tests; a second review of the rework found one more gap in the
rule and smaller ones in the checks. Each is fixed in what follows, and
the draft's flaws are named where they were.

**F44. precision@10 and nDCG@20 score a ranking with ties by one fixed
order of them.** metrics.py breaks ties by a random order keyed to a
row's position in its upgrade, the same keys in every upgrade (`_ranked`).
For the model, which rarely ties, that is close to nothing. For path
length, which ties on most rows, it is one draw of many: on the test
fixture at one cut (2026-04-01, 89 upgrades rankable at 20), path
length's nDCG@20 ran from 0.466 to 0.517 over 30 such orders; averaged
exactly over every order it is 0.488, and the order the code uses gave
0.496 (`scripts/test_ship.py` reproduces all four).
The test halves at the seven dates are nested, so an
upgrade is ranked by the same draw at every date, and "6 of 7" counts one
draw several times. §34.1's second verdict and precision@10's 7 of 7
(§34.2) were measured this way. *Fix:* `metrics._expected`, the average
over every order of the ties, exact: a run of tied rows fills its places
in every order equally often, so each of its places holds the run's mean
gain. It is F42 for the within-upgrade measures. Found 10 Oct by the
review of item 15's code, before the run.

### 36.1 The rankers, the test, and what each outcome leads to

**Three rankers, simplest first.**

- **P, path length alone** (§34.1): minus public_depth, nothing fitted.
- **R, the two reachability features**, public_depth and has_export_path,
  ranked by LambdaRank chosen and fitted exactly as the shipped model is:
  its setting and tree count chosen on the same CV folds and grid (§30.1),
  then a refit on all of train. The ablation's two-feature model, now
  choosing its own setting and size: the one learned ranker between the
  other two.
- **M, the shipped model**, 17 features (§30).

**And the order inside ties.** P gives every change at one depth the same
score, R ties about as much (with few trees it can merge depths, and the
export flag can split one), and the site has to list tied changes in
some order. **P→M** is path length's
order with the model's order inside each tie, and **R→M** the same with R
(`stability.then_by`). They answer one question, step 3 below: whether
the model knows anything about changes that P or R cannot tell apart.

**Where it is measured.** One `stability.py --at` sweep at the seven
reference dates of §23.5. At each date it fits M and then R on the same
training rows, and scores all five on the same test half: PR-AUC with
ties averaged (F42), and nDCG@20 over the upgrades rankable at 20 and
precision@10 averaged over every order of whatever still ties (F44).
`scripts/ship_verdict.py` reads that file, checks it, and applies the
rule. The sweep prints none of the new numbers (the draft's printed
them), and its file is not opened before the verdict has run: the
verdict reads them first, after its checks, so a refused sweep has put
nothing in front of anyone to react to. The sweep also writes R's number of
distinct scores, a fingerprint of each test half, and what it ran on
(library versions, CPUs, the OpenMP thread setting, and the commit,
marked if the working tree had changes).

**It checks itself.** No verdict unless the sweep passes every check
path_verdict.py makes (stamped as the shipped model is run, the seven
dates, none skipped, F41's columns), has item 15's columns with no gap,
and was measured on §34.2's data: at every date the same number of test
rows and positives, and P's three numbers as §34.2 stored them (PR-AUC,
and precision@10 and nDCG@20 in the fixed order), exactly. P is fitted
on nothing, so on the same rows of the same file they cannot move. They
cannot see has_export_path, which only R reads, so the file itself is
pinned as well: features.csv's date and checksum are recorded before the
run, and its date must be that of 10 Oct's build (§33.3). M is refitted, and a
refit can come out differently on another machine or library (LightGBM
chooses how it builds histograms by timing), so where M's numbers differ
from §34.2's the verdict prints both and rules on the sweep's own (the
draft refused a sweep whose M had moved by 0.001, which an innocent
refit could do).

**If the data check refuses**, nothing is ruled on, the check is never
loosened, and NOTES records why the data moved before anything else is
run. If it moved for a reason NOTES can name (a rebuild, a fix), §34.1
is applied again to a new `--at` sweep of the new data and recorded;
REFERENCE is then replaced by that sweep's numbers, in a commit of its
own that says so, and item 15 is ruled on a sweep that reproduces them.

**Where, and how often, it runs.** Once, on the Mac and in the venv
§34.2 ran on, with nothing reinstalled in between, after 10 Oct's sweep
file is copied aside (the run writes over it). The verdict prints what
the sweep ran on, and NOTES records it. A second run, for any reason,
gets a NOTES entry saying why before it starts.

**One test, used throughout. X beats Y** when, at the seven dates, X wins
on at least one of §34.1's two measures, by §34.1's rule
(path_verdict.py's own functions), and Y wins on neither:

- across releases, PR-AUC: X/Y above 1 at 6 or more dates and its median
  1.25 or more (Y wins: below 1 at 6 or more, median 0.80 or less);
- within an upgrade, nDCG@20 (averaged over tie orders): higher at 6 or
  more.

Values as the sweep stores them, to four places; a tie at four places is
higher for neither; precision@10 is printed and not ruled on, as in §34.1.

**The rule.**

1. R and M are each set against P. One that does not beat P is out.
2. If neither beats P, P stands. If only R does, R stands. If only M
   does, M stands, unless R beats M, and then P stands. If both do, R
   stands, unless M beats R.
3. If P or R stands, the order inside its ties: the model's (P→M or R→M)
   if its nDCG@20 is higher at 6 or more of the 7 dates; otherwise no
   order is claimed inside a tie.

What stands ships, with that order inside its ties.

**Why these.** A ranker the evaluation cannot tell from a simpler one
has nothing to defend it but its complexity. The simpler one is the
honest answer in a review; it has nothing to refit, so F43 cannot move it;
and a user can be told why a change is near the top. So the burden is on
the learned rankers, at §34.1's margins, for §29.1's reasons, and each
is set against P directly: the draft set M against whichever ranker
stood, which could have shipped M without its beating P; and M does not
stand where the simpler R beats it, though R did not beat P either (the
first rework let it). Step 3 is judged on nDCG@20 alone (the draft used
both measures) because that is where a release's order shows: pooled
PR-AUC would also count how P→M orders ties across upgrades, which no
one sees, and which the model's package-level features (§30.3) would
decide.

**What each outcome leads to.** Fixed now, whatever the verdict.

- **P ships, no order inside its ties.** The site serves P's scores under
  a model name of their own (one API restart, §28.5, and the API side told), M's
  scores staying in the database as the fallback; a change with no depth
  scores as the deepest in its release. The site says changes at one
  depth are in no particular order (the API side). The write-up presents P as
  BreakRank's ranker: changes ordered by how short their public import
  path is. M and R are reported as what was tried, with the rules that set
  them aside (§34.2 and this one). The numbers the write-up quotes become
  P's, its lift over popularity with the paired interval the model's has:
  the single split, the thirteen dates (§34.2: 2.5x to 4.8x at the seven),
  and the holdout when it is opened, where final_eval.py scores P with M
  and popularity beside it. stories.py runs again on P's order under
  §31.1's rules, counting a tied list by its average over tie orders, and
  the demo follows it.
- **P→M ships.** As for P, but the scores are P's with M's order inside
  each depth, and the write-up says so: shortest path first, then the model
  among changes equally short. Its PR-AUC across releases is P's, since
  step 3 judged only the order inside an upgrade; its precision@10 and
  nDCG@20 are P→M's. The model stays in the product, below path length,
  and F43 reaches only the order inside a tie.
- **R or R→M ships.** The site serves R (ranker.txt becomes the
  two-feature model, by a train.py option for its features, and the loader
  builds R→M's scores if that is the order), and the write-up says two
  features do the work of 17, with the circularity has_export_path carries:
  label_alias counts a use through the same export paths that set it
  (labels.py), so it is tied to the label more directly than depth is.
- **M ships.** Nothing on the site changes, and the write-up says the 17
  features are kept because they beat path length, and the two features
  too where those beat it, by this rule.

Whatever ships, the code that ships it moves evaluate()'s and
intervals()' defaults to ties averaged, PR-AUC (F42) and the
within-upgrade measures (F44) alike, so every number the write-up quotes
from then on comes from one convention.

**What F44 does to §34.2.** §34.2 stands as ruled, on the fixed order.
Step 1 measures M against P again with the averaged one. If M's numbers
in this sweep are §34.2's exactly, the difference between the two
rulings is F44's alone, and §34.1's list follows the new one, as the
write-up moved to F42's convention whatever it showed. If they moved, the
difference mixes F44 with the refit, and §34.1's list keeps §34.2's
verdict, the new comparison recorded beside it. Either way the write-up's
precision@10 sentence (§35.2) is restated from this sweep's averaged
numbers, and says which sweep.

**Not in the contest, by choice.** The classifier, F25 as first written:
as complex as M, and measured against it for the record on 2 Oct (§29.2).
The line: a learned ranker on all 17 features, which is not what item 15
asks about (whether a simpler ranker should ship), and which path length
alone was above at 5 of 7 dates (§34.2), a count read across two
conventions. §35.2's paragraph on the line is rewritten after the verdict
from §29.2's measurement, beside whatever ships.

**Known, and left as it is.** R is chosen exactly as M is, so its folds
stop and score on sklearn's PR-AUC (train.cv_tune), which F42 corrects for
reporting. R ties far more than M, so the convention can sway its choice
of setting more than M's; changing it for R alone would break "exactly as
M", and for both would change the model §34.2 measured. The sweep records
how many distinct scores R gives at each date.

Tested by `scripts/test_ship.py`, seven cases: then_by(), the first
score deciding however close its values and the second reordering only
inside its ties; precision@10 and nDCG@20 averaged over tie orders,
against every order of the ties on 40 small upgrades, binary and graded,
against the fixed order where nothing ties, the same whatever order the
rows arrive in, and through evaluate() on a tie across the 10th and 20th
places worked by hand (precision@10 0.175); the test half's fingerprint
and the run's stamps, and F44's four figures above; the sweep's row,
where R is fitted after the model on the two features alone, tuned and
on the same rows, every number of the five rankers is the one worked out
in the test, and the model's numbers are the same with item 15 on or
off, under `--stopping holdout` too; stability.py end to end, which
writes item 15's columns in a sweep of the shipped model only and prints
none of their numbers; the rule at its edges and on every branch, the
two routes by which a draft would have shipped M among them; the verdict
on files, with what it prints and each of its refusals; and REFERENCE
against §34.2's table in this file. The fixture's export flag carries
signal of its own: in test_holdout.py's fixture it is depth 1 exactly,
so R would rank as P does there and a broken R would pass. Forty-four
guards were broken on purpose, five in metrics.py, twenty in
stability.py and nineteen in the verdict, and the test failed on each.
One, evaluate() dropping the averaged precision@10, survived the first
pass, because the test's top tie held exactly ten rows, which fill the
top ten the same in any order; the test now has a tie across the 10th
place.

### 36.2 The verdict: path length alone ships (11 Oct)

Run 11 Oct, about 23:00 India time, on the Mac and venv of §34.2, after
§36.1 was pushed (3a75f52). Before it: features.csv dated 10 Oct 20:20,
§33.3's build (11,811,291 bytes, md5
58c8070d739ee56beef9e5913a402557), and 10 Oct's sweep copied aside as
`data/stability_label_alias_cv_tuned_at-20261010.csv`. Then
`stability.py --at` at the seven dates, `ship_verdict.py` and
`path_verdict.py`. `git status` was clean afterwards. This sweep is the
record of the verdict. The next sweep writes over it, so it is copied
aside first, as `data/stability_label_alias_cv_tuned_at-20261011.csv`.

**It checked out.** The sweep's own table repeats §33.3's at every
date: the same setting and tree count, PR-AUC, lift and nDCG@20. And
path_verdict.py printed §34.2 again. The verdict's checks passed:
path_verdict's stamps, item 15's columns with no gap, and §34.2's data,
the same test rows and positives at every date and P's three numbers
exactly. The model, refitted, came out with §34.2's numbers exactly, so
step 1's M against P differs from §34.2's by F44's averaging alone. It
ran on LightGBM 4.7.0, scikit-learn 1.9.0, pandas 3.0.5, numpy 2.5.2
and Python 3.12.14, 10 CPUs, OMP_NUM_THREADS unset, commit 3a75f52 with
no changes. Test halves d162e0be0045, 1039daf190a3, 805733c54146,
c0afbe42b092, 1cb6763a713c, 0ad860d984c7, 38b1134b3eb6.

**The five rankers.** PR-AUC with ties averaged:

| cut | P | R | M | P→M | R→M |
|---|---|---|---|---|---|
| 2025-08-07 | 0.1880 | 0.2105 | 0.2298 | 0.2624 | 0.2527 |
| 2025-10-06 | 0.1956 | 0.2125 | 0.2571 | 0.2918 | 0.2672 |
| 2025-12-03 | 0.2232 | 0.2598 | 0.3054 | 0.3153 | 0.3331 |
| 2026-01-18 | 0.2289 | 0.2662 | 0.2033 | 0.2809 | 0.2976 |
| 2026-03-02 | 0.2088 | 0.1627 | 0.1698 | 0.1986 | 0.1637 |
| 2026-04-02 | 0.2537 | 0.3171 | 0.2721 | 0.2984 | 0.3437 |
| 2026-05-04 | 0.2928 | 0.3667 | 0.2446 | 0.2994 | 0.3629 |
| **median** | 0.2232 | 0.2598 | 0.2446 | 0.2918 | 0.2976 |

nDCG@20, averaged over every order of the ties:

| cut | P | R | M | P→M | R→M |
|---|---|---|---|---|---|
| 2025-08-07 | 0.5970 | 0.5721 | 0.5543 | 0.5635 | 0.5478 |
| 2025-10-06 | 0.5970 | 0.5450 | 0.5710 | 0.6016 | 0.5459 |
| 2025-12-03 | 0.5859 | 0.6243 | 0.5766 | 0.5834 | 0.6050 |
| 2026-01-18 | 0.5962 | 0.6425 | 0.5994 | 0.5975 | 0.6236 |
| 2026-03-02 | 0.5779 | 0.5297 | 0.5277 | 0.5366 | 0.5298 |
| 2026-04-02 | 0.5582 | 0.5639 | 0.6466 | 0.6082 | 0.6032 |
| 2026-05-04 | 0.5789 | 0.5854 | 0.6377 | 0.6090 | 0.6096 |
| **median** | 0.5859 | 0.5721 | 0.5766 | 0.5975 | 0.6032 |

precision@10, the same way, not ruled on:

| cut | P | R | M | P→M | R→M |
|---|---|---|---|---|---|
| 2025-08-07 | 0.2854 | 0.2771 | 0.2829 | 0.2794 | 0.2671 |
| 2025-10-06 | 0.2880 | 0.2675 | 0.2618 | 0.2868 | 0.2580 |
| 2025-12-03 | 0.2993 | 0.3029 | 0.2707 | 0.2833 | 0.2800 |
| 2026-01-18 | 0.3083 | 0.3115 | 0.2881 | 0.2953 | 0.3072 |
| 2026-03-02 | 0.2840 | 0.2628 | 0.2238 | 0.2348 | 0.2238 |
| 2026-04-02 | 0.2873 | 0.2745 | 0.2760 | 0.2719 | 0.2719 |
| 2026-05-04 | 0.3103 | 0.2957 | 0.3033 | 0.3033 | 0.2967 |
| **median** | 0.2880 | 0.2771 | 0.2760 | 0.2833 | 0.2719 |

R had 4 to 21 trees and gave 8 to 12 distinct scores; CV chose five
settings across the seven dates (15/0.05/100, 15/0.05/30, 7/0.05/10,
7/0.05/100, 7/0.05/30).

**The rule, step by step.**

1. R against P: PR-AUC ahead at 6 dates and behind at 1, a median of
   1.1630x, short of 1.25x; nDCG@20 higher at 4 and P's at 3. R wins
   neither measure, so it does not beat P. M against P: PR-AUC ahead at
   4 and behind at 3, a median of 1.0725x; nDCG@20 higher at 3 and P's
   at 4. M does not beat P.
2. Neither beats P, so P stands.
3. The order inside P's ties: P→M's nDCG@20 is higher than P's at 4
   dates and lower at 3. No order is claimed inside a tie.

**Path length alone ships**, with no order inside its ties.

**What F44 did to §34.2** (§36.1). M's numbers are §34.2's, so the two
rulings differ by F44 alone, and they agree. Averaged over tie orders,
M's nDCG@20 is higher than P's at 3 dates and P's at 4, as in the fixed
order; PR-AUC was F42's already. §34.1's list stands as it is.
Averaged over tie orders, P's precision@10 is higher than M's at all
seven dates again (median 0.2880 against 0.2760 in this sweep), so
§35.2's sentence keeps its count and takes these numbers. The averaging
moved M's nDCG@20 down at every date, by 0.005 to 0.031, and P's by
-0.007 to +0.009; it moved P's precision@10 down at every date, by
0.003 to 0.011. One fixed order of the ties is one draw, repeated at
every date by the nested test halves (F44): it happened to favour M
inside an upgrade and P in the top ten. The counts the rule reads did
not move. F44 expected the model's numbers to move little, since the
model "rarely ties" (§36); they moved more than P's. Its scores tie
more often than that assumed.

**Read beside it, not ruled on.**

- Of the two the rule set against P, R came closer. Its PR-AUC was
  ahead of P's at 6 dates, by a median of 1.16x (0.78x to 1.25x), and
  its nDCG@20 higher at 4. What R adds to P is has_export_path, which
  is tied to the label more directly than depth is (§36.1), so R's lead
  is also the one most open to that circularity.
- Ordering P's ties by the model raised pooled PR-AUC at 6 dates; the
  median ratio over the seven is 1.23x (0.95x to 1.49x). Step 3 does
  not read PR-AUC (§36.1), and judged on both measures, the draft's way,
  P→M would still not have shipped: 1.23x is under 1.25x, and its
  nDCG@20 is higher at 4 dates only. Its precision@10 is lower than P's
  at all seven: inside a depth, the model's order put fewer used changes
  in the top ten than the average order of the tie does.
- R→M, which the rule reaches only where R stands, would beat P by the
  one test if it were asked: PR-AUC ahead at 6 dates, by a median of
  1.34x (0.78x to 1.49x), and nDCG@20 higher at 4. Its lead is on
  pooled PR-AUC, which also counts how ties are ordered across
  upgrades, where no one looks (§36.1's reason for judging step 3 on
  nDCG@20 alone), and it rests on R's export flag. The rule did not ask,
  and nothing ships on it.
- R and M were not set against each other, since neither beat P. Read
  here: R's PR-AUC is above M's at 3 dates, its nDCG@20 at 4.
- P's precision@10 is the highest of the five at 5 dates, and R's at
  the other 2.

**F45. Under P's scores the site would order each depth by usage.**
The API sorts a release's changes by score, then by `user_count`, then
by symbol path and sub-target (api/routes/packages.py on main,
9b52815). That user_count is usage_index's exact-path count: the count
the strict `label` is made from, and one of the counts label_alias
takes its maximum over (labels.py). Every change at one depth ties
under P, so inside each depth the changes that scanned packages import
by their own path would come first, by how many do, and the rest would
follow by name. That is an order taken from the usage data, measured
nowhere here, and not the "no particular order" §36.1 fixed for the
site. The second key decides inside M's ties as well, which item 15's
sweep showed are more common than F44 assumed. *Fix*, by §36.1:
user_count stops ordering scored changes, so inside a depth the site
lists them by name and says they are in no particular order. Unscored
rows, and the fallback the site already labels "ranked by usage", keep
their order by usage. It is the API side's code, and that side is told with the
load. Any other choice is a decision of its own, recorded with its
reason, and the write-up describes what the site does. The write-up's
numbers are P's, and they measure P's order with its ties averaged, not
any order inside a tie. Found 11 Oct, reading the API before the load.

**What follows: §36.1's list for P, in this order.**

1. **The convention, everywhere** (F42, F44). evaluate()'s and
   intervals()' defaults move to ties averaged, PR-AUC and the
   within-upgrade measures alike, and every sweep row and model_run note
   says which convention it was measured on, so no number is compared
   across the two. A sweep on the new convention does not write §34.2's
   fixed-order numbers, so ship_verdict.py and path_verdict.py run only
   on the two sweeps kept aside.
2. **P's numbers for the write-up**, with the intervals the model's have.
   On the single split: P's PR-AUC, precision@10 and nDCG@20, and its
   lift over popularity with the paired interval. At the thirteen dates:
   both sweeps run again, writing P's lift over popularity and its
   interval at each date. On the holdout, when it is opened:
   final_eval.py reports P, with M and popularity beside it.
3. **The site serves P.** Its scores are loaded under a name of their
   own, with a model_run row of its single-split numbers; M's scores
   stay as the fallback, and a change with no depth scores as the
   deepest in its release. Then one API restart (§28.5), and the API side is
   told the name, the restart, and F45's fix.
4. **The stories.** stories.py runs again on P's order under §31.1's
   rules, a tied list counted by its average over tie orders, and the
   demo follows it.
5. **The write-up and slides.** P is BreakRank's ranker: changes ordered by
   how short their public import path is. M and R are what was tried,
   with the rules that set them aside (§34.2 and this one). P's numbers
   replace the model's, §35.2's paragraph on the line is rewritten from
   §29.2, and the precision@10 sentence takes this sweep's numbers.

### 36.3 Shipping path length: what the code does now, fixed before the runs (12 Oct)

§36.2's list, items 1 to 4, as code, written and tested before anything
below ran on the real data. What each run should print is set down
here first; §36.4 records what it printed.

**One convention** (item 1). `metrics.CONVENTION` is "ties-averaged":
evaluate(), precision_at_k(), ndcg_at_k() and intervals() average every
number over every order of tied scores unless told otherwise (`ties=False`
for scikit-learn's PR-AUC, `expected=False` for one fixed order of the
ties), so the old way can still be asked for, and fold_effect.py and
label_blindspot.py ask for it, since they re-measure results recorded
on it (§11.5, §11.6), as they keep binary relevance. Every sweep row
carries `convention`, and model_run's notes say `convention=`. A sweep
without the stamp was measured the old way, and train.py does not quote
it; compare_sweeps.py does not set it beside a stamped one; and
path_verdict.py and ship_verdict.py refuse a stamped one, since their
rules were applied to the old convention and are not applied again.
Each now reads by default the sweep its verdict was made on, kept aside
(10 Oct's for §34.2, 11 Oct's for §36.2), and every refusal names the
two. The F42 columns (`pr_auc_ties` and the rest) stay in a sweep row
and now repeat the plain ones; the write-up does not show them twice.
ablate.py and baselines.py move to the convention, say so, and stamp
the files they write; §30.3's and §32.3's tables stand as measured.
Item 15's fits run only with `stability.py --contest`, and only in a
sweep run as the shipped model is, as §36.1 had it; the file they write
is stamped, so ship_verdict.py does not rule on it: the verdict is in,
and `--contest` is for reading and for the tests.

**Path length's numbers** (item 2). `ml/model/ship.py` is the one place
that says what ships: `path_scores` (minus public_depth; a change with
no depth scores as the deepest of the frame it is measured on, or, for
the site, of its own release), the name of its model_run row
(`path-length` for label_alias, the label's name added for any other),
the file that row goes to (`artifacts/path_metrics.json`), and the seven
reference dates, which a test keeps equal to path_verdict.py's.
baselines.py's `path` column is path_scores. Each sweep row carries
`path_lift_vs_pop`, its paired interval `path_lift_lo` to
`path_lift_hi` (both PR-AUCs on the same resamples, so the ratio's
interval is one number's), and `path_beats_pop`, and the report prints
the count, the count clear of its interval, the median and the range,
as it prints the model's. train.py prints path length's four numbers on
the test half with their intervals and the model's lift over it, writes
path_metrics.json with them and, in its notes, path length's range
across both sweeps' dates, a date the two share counted once (thirteen,
not fourteen); the `--at` file, which every `--at` run writes over, is
quoted only when it holds exactly the seven reference dates. Path
length's row is the same whatever that run fitted (`model=` in its
notes names the run it was written beside). The model's row keeps its
numbers, now on the new convention, says `convention=`, and drops the
three F42 fields that repeated its own. final_eval.py leads with path
length and puts its four numbers and the convention in the ledger, in
columns added before the holdout was ever opened; a ledger with other
columns stops it before any number is shown.

**The site** (item 3). `ml/db.py --scores` loads path length's scores
for every row of features.csv and holdout.csv under path_metrics.json's
row, and says how many rows had no depth (0 is expected: public_depth
is missing only where module_depth is); `--ranker model` loads the
model's under metrics.json's, as before. db_model_check.py asks after
the row that ships, and `--ranker model` after the fallback, which it
says is not meant to be served. The order inside a tie on the site is
F45's fix, the API side's.

**The stories** (item 4). stories.py ranks by path length unless told
`--ranker model`, lists a release as the site will once F45's fix is in
(by score, then by name), and counts a list by its average over every
order of its ties: hits@10 and the users they carry by
`metrics._expected`, and a tied change's place as the middle of the
places its tie spans, printed as a span. One rule is added, since path
length ties a release's changes far more than the model did: a used
change tied with the whole of its list sits at exactly the half, and
counts as not ranked rather than as buried, so it is never the failure
story; a release the ranker made no order in is a random order, and
the success rule already scores it so. §31.1's rules otherwise stand.

**What the runs should show.** `python ml/model/train.py` prints the
model's table with every number tie-averaged (its PR-AUC the write-up's
0.289, §35.2, not the 0.2938 model_run holds from §33.4, which was
scikit-learn's convention; a refit can move it a little), then path
length's block, then two model_run rows; path_metrics.json's `pr_auc`
should be the 0.265 of §34.2's single split, which nothing fitted can
move, and its notes end with the clause beginning "across 13 cut
dates" once both sweeps are rerun. `stability.py` and `stability.py
--at` at the seven dates each print the model's table as before, with a
`convention` column in the file and a line for path length's lift. At
the seven reference dates path length's lift over popularity should be
2.5x to 4.8x (§34.2), with its intervals beside it for the first time.
`ml/db.py --scores` should write 21,452 scores under `path-length`,
replacing nothing, and leave `lambdarank-label_alias-tuned`'s 21,452 in
place; db_model_check.py then says a restarted API would serve
`path-length`, and /health names the old model until the restart.
stories.py prints its two stories from the test half; which releases
they are is recorded in §36.4, not guessed here.

Tested by `scripts/test_path_ships.py`, eight cases: the convention in
every function, and the old way still there to ask for; ship.py's score
on a frame and inside a release, its names and its dates; the sweep's
columns, stamp and report, and a sweep from before the stamp still read
as before; train.py's two rows on the fixture, path length's numbers and
intervals recomputed from features.csv alone, its range over thirteen
dates with the shared one counted once, an `--at` sweep at other dates
left out, and the rows that are not quoted; the loader's scores for
every row, a missing depth scored inside its release, the row they go
under, which ranker each option loads, and db_model_check.py's answer
for both; stories.py's tie spans, averaged counts and the whole-list
tie; what refuses; and final_eval.py's order, ledger row, second opening
and refusals. Fifty guards were broken on purpose, ten in metrics.py,
six in ship.py and baselines.py, nine in stability.py, eight in
train.py, six in the loader and db_model_check.py, five in stories.py,
two in the verdict scripts and compare_sweeps.py, and four in
final_eval.py, and the test failed on each; five survived the first pass
and the test was strengthened for each (a fixture with no missing depth,
a tie that nothing could break, a release that was the frame's deepest,
a story the two rules agreed on, and a flag read only on the command
line). An independent review of the code and of this section before
the runs found the `--at` quoting gap, the whole-list tie, and ten
smaller things, all closed, among them the ablation and baseline files
now carrying the stamp, and the verdict scripts' advice to run a sweep
again, which a stamped sweep would make a dead end. test_ship.py and
test_path_baseline.py were brought to the new defaults, and the sweeps
that test_holdout.py, test_intervals.py, test_relevance.py and
test_tuning.py hand train.py now carry the stamp.

### 36.4 The runs (12 Oct)

Run 12 Oct, 12:30 to 12:50 India time, on the Mac and venv of §36.2,
after §36.3 was pushed (54c7cf1). The code of 54c7cf1 passed all 19 test
files first (test_path_ships.py the new one). Everything §36.3 said a run
should show, it showed, with one exception, the overwritten record,
below.

**The model, refitted, is the same model.** `train.py` wrote
artifacts/ranker.txt with the md5 it had before (dff4eb9c…), so the
fallback the site holds and the file in the repo are still one model.
Its numbers on the new convention: PR-AUC 0.2893 (0.225 to 0.426),
2.79x popularity (1.73x to 5.41x), the write-up's 0.289 and 2.8x of §35.2;
precision@10 0.281 (0.188 to 0.379) over 17 upgrades and nDCG@20 0.569
(0.428 to 0.696) over 11, from 0.282 and 0.595 in the fixed order; 1.60x
the line (1.26x to 2.08x). Its model_run notes say `convention=
ties-averaged`; the row in the database keeps §33.4's 0.2938, the old
convention, since the fallback was not reloaded.

**Path length's numbers**, the write-up's from here on.

- The single split (1,954 test rows, 190 upgrades, floor 0.0793):
  PR-AUC 0.265 (0.186 to 0.375), **2.56x popularity (1.69x to 3.88x)**,
  precision@10 0.287 (0.187 to 0.407) over 17 upgrades, nDCG@20 0.558
  (0.404 to 0.707) over 11. The model's PR-AUC is 1.09x path length's
  (0.78x to 1.74x), as §34.2 had it.
- The seven reference dates (`--at`): path length's lift over
  popularity 3.96x, 4.09x, 4.82x, 4.71x, 4.05x, 4.41x, 2.53x, median
  **4.09x**, and the lower end of its interval above 1.0x at every date
  (1.62x at the lowest, 2026-03-02). The model's columns repeated §34.2
  and §35.1 to the digit, averaged where F44 averages them; the line's
  PR-AUC moved a little, now on the same convention as everything else.
- The sweep's own dates (2025-08-07, 10-10, 12-05, 2026-01-21, 03-05,
  04-05, 05-06): path length 3.96x, 4.81x, 4.81x, 3.09x, 3.73x, 2.56x,
  2.64x, median 3.73x, above 1.0x at every date; the model 2.34x to
  6.37x, median 3.80x, §35.1's tie-averaged figures. There the model's
  PR-AUC is above path length's at 5 of 7 (median 1.10x, 0.85x to
  1.33x) and its nDCG@20 at 3 of 7: read, not ruled on, as in §34.2.
- **Across the thirteen dates**, path_metrics.json's notes: beats
  popularity 13/13, lift median 4.05x, 2.53x to 4.82x, its interval
  above 1.0x at 13/13. The write-up's sentence is this one.

**The site.** `ml/db.py --scores` scored 21,453 rows (features.csv and
holdout.csv; 0 with no depth) and wrote 21,452 predictions under
`path-length`, one row fewer for the same duplicate key the model's load
had (§33.4: 21,452); nothing replaced, and `lambdarank-label_alias-
tuned`'s 21,452 stay as the fallback. model_run `path-length`:
trained_at 2026-10-12 07:18:28 UTC, pr_auc 0.2651, positive_rate
0.079324. db_model_check.py: a restarted API serves `path-length`; its
scores come from one day; version-string and metadata rows with a score,
0 and 0. The API picks the newest row when it starts (§28.5), and on
Render's free tier every wake from sleep is a start, so the switch
happens on its own, before F45's fix is in; the API side is told the same day,
with F45's fix and the choice of pinning the model meanwhile
(MODEL_VERSION=lambdarank-label_alias-tuned).

**The stories**, under §31.1's rules and §36.3's addition, on path
length's order. Of the 9 candidate releases, path length's top 10 holds
more used changes than a random order would at 7, fewer at 2; 30.0 of
85 used changes found where a random order expects 13.1 (the model: 9 of
9 and 28, §35.2). The success story moves to **redis 7.4.1 → 8.0.0**
(28 May 2026): 134 changes, 50 used; the 57 shortest-path changes tie
at the top, 50 of them used, so the top 10 holds 8.8 used changes on
average against a random order's 3.7. Told with it: 49 of the 57 are
parameters of one constructor, `redis.Redis(...)`, moved or given new
defaults, used because 2 scanned packages import `Redis`; whether either
passes those arguments, the label cannot see. The failure story stays
**cryptography 46.0.7 → 47.0.0**: `PBKDF2HMAC`, used by 10 packages, the
most in its release, sits at places 13 to 30 of 30, tied with every
other change at depth 5. Its path is deep and it has no shorter name,
which is now the rule itself, not a feature the model leaned on.

**The verdicts.** `path_verdict.py`, with no argument, printed §34.2
from the 10 Oct sweep. `ship_verdict.py` found no 11 Oct sweep: **the
record of §36.2 had been written over.** §36.2 said the next sweep
writes over it and it is copied aside first; the copy was a condition in
the run's instructions, the first `ls` showed it had not been made, and
the runs went ahead. The verdict itself was never in doubt: every number
is in §36.2's tables and in the saved terminal output. The file was
remade the same afternoon from the code that wrote it: a clone of the
repository at 3a75f52, the same venv, the same features.csv (md5
58c8070d…), `stability.py --at` at the seven dates. Its printed table
and every line `ship_verdict.py` prints from it, the 105 numbers of the
five rankers, their medians, the seven test-half fingerprints, the
environment, R's trees, settings and distinct scores, and the rule's
steps, are the 11 Oct output line for line, which is also the second
time a refit on this Mac has reproduced the first to the digit (§36.2
was the first). The remade file is kept under the 11 Oct name,
`data/stability_label_alias_cv_tuned_at-20261011.csv`, and this
paragraph is its provenance. git status was clean after the runs.

**The API side's reply, the same evening.** F45 is in, on main and live, and
/health names `path-length`. BREAKAGES_SQL and /analyze's per-release
order are now `p.score DESC NULLS LAST`, then `CASE WHEN p.score IS NULL
THEN COALESCE(u.user_count, 0) END DESC`, then symbol_path and
sub_target: a scored tie is listed by name, and unscored rows and the
usage fallback keep their order by usage; the two endpoints return the
same order, and the test that compares them passes. /analyze's packages,
once sorted by their highest user_count, another order nobody measured,
are in name order. pytest.ini with `testpaths = tests` is in, so a plain
pytest runs the API tests and not scripts/test_*.py. On the site the badge
reads "shortest import path first", with "Changes at one depth are in no
particular order." under it, in place of "ranked by model" (a rule is
not a model); unscored releases read "ranked by usage (no score)"; the
footer carries the paragraph in §36.5, in place of the 2.2x to 6.0x
text. The API's `ranking` field still says "model" wherever a score
exists; renaming it is offered, and answered in §36.5. And the preset,
cryptography 47.0.0, now starts with `cryptography.utils.DeprecatedIn46`,
the shortest path, not `RevokedCertificate`, so its line on the site is
rewritten (§36.5).

**What follows.** Item 5 of §36.2's list: the write-up and slides present
path length as the ranker, with the numbers above; §35.2's paragraphs
are rewritten (§36.5). The 'unknown' status, the deletion step and
db_prune follow, now that migration 007 is on Neon.

### 36.5 What the write-up says now (12 Oct)

Replacing §35.2's paragraph, slide, site copy and demo, and §29.3's and
§30.3's paragraphs on the line. Every number averages over the order of
tied scores (§36.3); the numbers are §36.4's. §32.3's ablation paragraph
stands as measured, on the old convention and named as such, until
ablate.py runs again; §30.3's reachability result pointed at what
ships, one of its two features, alone.

**For the write-up:**

> BreakRank lists a release's changes by how short their public import
> path is, shortest first: the number of dots in the shortest name a
> user can write for the symbol, taken from the package's own alias
> graph. Nothing is fitted. The rule was not the first idea: it came out
> of the learned model, whose gain table put a third of its weight on
> that one feature and whose ablation found the two reachability
> features alone matching all seventeen, and it was then measured
> against the model by a test fixed in advance. On the test half of the
> development data, releases before 28 July 2026 (1,954 rows: 1,510
> distinct changes in 190 upgrades), the rule reaches PR-AUC 0.265
> against a floor of 0.079, 2.6 times the popularity baseline (95%
> interval 1.7–3.9). Across thirteen cut dates, seven fixed in advance
> and six more placed by the same procedure on the current data, it
> beats popularity at every one, by 2.5x to 4.8x with the date (median
> 4.05x), and at every date the lower end of its own 95% interval stays
> above 1.0x; the lowest is 1.3x. One release can move the lift: when
> sglang 0.5.10, whose 2,296 changes no scanned package uses, leaves the
> test half, the popularity baseline recovers and the rule's lift falls
> from 4.4x to 2.6x. Inside an upgrade, the rule's precision@10 is 0.287
> (0.187–0.407) over 17 upgrades and its nDCG@20 0.558 (0.404–0.707)
> over 11.
>
> Two learned rankers were set against it: a LambdaRank model on 17
> features, and a model fitted the same way on the two reachability
> features alone. The measures and their margins were fixed before the
> 17-feature model was scored against the rule, and the rule for what
> ships before the two-feature model was fitted. To ship, a model had to
> win on at least one of two measures at the seven dates fixed in
> advance and lose on neither: across releases, a higher PR-AUC at six
> of seven by a median factor of at least 1.25; inside an upgrade, a
> higher nDCG@20 at six of seven. The 17-feature model's PR-AUC is
> higher at four dates and lower at three, a median factor of 1.07 (0.81
> to 1.37); its nDCG@20 is higher at three. The two-feature model is
> ahead on PR-AUC at six dates by a median factor of 1.16, short of the
> bar, and higher on nDCG@20 at four. Letting the model order the
> changes the rule cannot tell apart raised nDCG@20 at four dates of
> seven. The rule's precision@10 is higher than the 17-feature model's
> at all seven dates (medians 0.288 and 0.276). So the rule ships, and we
> do not claim that a learned ranker orders a release's changes better
> than the shortest public path first. What the project adds is the
> pipeline around that ordering: the API diff, a label checked against
> real downstream imports, the all-clear for releases with nothing to
> fix, and the fixer.
>
> The 17-feature model, kept as the fallback, scores 0.289 on the same
> test half (0.225–0.426), 2.8 times popularity (1.7–5.4) and 1.09 times
> the rule (0.78–1.74); across the thirteen dates its lift over
> popularity runs from 2.1x to 6.6x (median 4.2x), and sglang 0.5.10
> moves it the same way, from 4.7x to 2.8x. A logistic regression on the
> same 17 features beats popularity at every date too; the rule's PR-AUC
> is above the regression's at six of the seven reference dates (medians
> 0.223 and 0.182), and the shipped model's is above it at all seven, by
> a median factor of 1.32. Whether boosted trees capture structure a
> linear model cannot was tested once, in advance, on a tree classifier
> against the regression: ahead at six of seven dates by a median factor
> of 1.2499, under the 1.25 we had fixed, by scikit-learn's convention,
> the only one that run has. No such claim was made, and a later model's
> 1.32 on another convention does not reopen a verdict given once; since
> neither learned ranker beats the rule, nothing in the result rests on
> it.
>
> PR-AUC is the average precision expected over every order of tied
> scores (McSherry and Najork, 2008), and precision@10 and nDCG@20 are
> averaged over every order of the ties the same way; a rule that scores
> every change at one depth alike has no order inside a depth, and these
> conventions score it as such. scikit-learn's convention, which counts
> a run of ties as one threshold, read popularity 1% to 10% higher and
> the model under 4% higher. Intervals come from 2,000 resamples of
> whole upgrades with nothing refitted, so they leave out how far a
> refit moves a learned model's result; the rule has nothing to refit.

For a slide:

- Ships: shortest public import path first. Nothing fitted.
- Beats popularity at all 13 cut dates, 2.5x–4.8x (median 4.05x);
  every date's interval above 1.0x.
- Two learned rankers set against it, the test fixed before the
  scoring. 17 features: PR-AUC higher at 4 of 7 dates (median 1.07x),
  nDCG@20 higher at 3 of 7. Two reachability features: ahead at 6 of 7
  by 1.16x, under the 1.25x bar. Neither ships.
- PR-AUC 0.265, floor 0.079; precision@10 0.287 (17 upgrades), nDCG@20
  0.558 (11).
- What the project adds: the API diff, the usage-checked label, the
  all-clear, the fixer.

**For the site** (in place since 12 Oct, the API side, §36.4: the badge
reads "shortest import path first", with "Changes at one depth are in
no particular order." under it, and the footer carries this):

> BreakRank lists a release's changes by how short their public import
> path is, shortest first. On releases published before 28 July 2026
> that rule beats a popularity baseline at every evaluation date, by
> 2.5x to 4.8x, and at every date the lower end of its 95% interval
> stays above 1x. A learned ranker did not beat the rule, so the rule
> ships. Later releases are held back, unseen, for the final evaluation.

The API's `ranking` field still reads "model" wherever a score exists.
Answered: rename its value to "scored" when convenient, beside the
existing "usage_fallback", since the scores are whatever model_version
names; a contract change, not urgent, and the site's own wording is
what people read.

The preset on the site is cryptography 46.0.7 → 47.0.0, the failure
story, which under the rule lists `cryptography.utils.DeprecatedIn46`
first (ties are listed by name, F45). Its line, replacing the model's:

> Shortest import path first. The two changes at depth 2 lead, one of
> them used downstream; `PBKDF2HMAC`, the change 10 packages use, is at
> depth 5 and sits in the last tie, places 13 to 30 of 30. The rule's
> failure case: a deep path with no shorter public name.

If a second preset is wanted, redis 7.4.1 → 8.0.0 is the success story,
with: "134 changes, 50 of them used downstream. The 57 shortest-path
changes lead, tied, and 50 of them are the used ones: a random order
would put 3.7 used changes in the first 10, this order puts 8.8 on
average."

**For the demo**, replacing §35.2's:

> redis 7.4.1 → 8.0.0 made 134 changes to its public names, and
> downstream code uses 50 of them. Shortest import path first puts 57
> changes at the top, tied, 49 of them parameters of `redis.Redis(...)`
> moved or given new defaults, and the used changes are 50 of those 57.
> A random order would put 3.7 of the used changes in the first 10; this
> order puts 8.8 there on average. Across the 9 test-half releases with
> a used change and 20 or more changes, the rule's top 10 beats a random
> order at 7, finding 30 used changes where a random order would find
> 13.1.

Told with it, before anyone asks: 49 of the 50 count as used because 2
scanned packages import `Redis`; whether either passes those arguments,
the label cannot see; the 50th, `URL_QUERY_ARGUMENT_PARSERS`, is used by
one. The order inside the 57 is no order: the site lists them by name
and says so. And the failure, from cryptography 46.0.7 → 47.0.0:
`PBKDF2HMAC`, used by 10 packages, the most in its release, sits at
depth 5 in the last tie, places 13 to 30 of 30, below two depth-2
changes and a tie of ten on a shorter path, eight of them removed
elliptic curves. The rule cannot rank it higher, because the rule is its
path. §31.2's coda
stands: the label measures use, not breakage.

**What changed against §35.2.** The ranker is the rule; the model's
paragraph is what was tried. The lift the write-up leads with is the
rule's (2.6x on the single split, 2.5x to 4.8x at the dates) where it
was the model's (2.8x, 2.1x to 6.6x). The model's precision@10 and
nDCG@20 are restated from their average over tie orders (0.281 and
0.569 on the single split; §35.2 had 0.282 and 0.595 in the fixed
order), and the "rule's precision@10 is higher at all seven" sentence
is restated from 11 Oct's sweep, where it holds with the averaged
numbers (§36.2). The line's paragraph is rewritten on one convention.
The demo moves from redis 7.3.0 → 7.3.1 to redis 7.4.1 → 8.0.0; the
failure story is unchanged in kind and now explained by the rule
itself.

## 37. The reviewer's three asks at the 22 Sep review, and where each stands (12 Oct)

Recorded on 12 Oct, from the pipeline side's account. The review slides and write-up
of 22 Sep are §20.4's. The reviewer asked for three
changes. None was written down here at the time, and the plan to 20 Nov
grew around them without naming them, so this section does.

**Ask 1. The tool should change the code, not only rank the changes.**
The words, as remembered: rank first, then change the codebase, in real
time, or change the whole codebase and hand it over. *Where it stands:*
this is the fixer, the second half of the plan to 20 Nov (the plan doc's
table of change kinds and what the fixer does with each). The design
answer is a reviewable diff, never a silent edit: the tool locates every
line of the user's project that uses a changed name, rewrites the
mechanical kinds (a parameter moved or made keyword-only, a changed
default, a moved import) and flags the rest with the exact lines, and
the output is a diff or a pull request the user applies, with the
project's own tests run on it. That is the form every serious tool of
this kind takes (ruff's NumPy 2 rule, bump-pydantic, MLCatchUp), and it
is what reviewers should be shown: a tool that edits a codebase without
a review step is one nobody would run on their own code. The fixer's
design goes into NOTES this week (§38), before any code; the count of
how many of today's changes each kind of fix covers sizes it. Nothing of
it exists yet beyond the design in the plan doc, and it is the item on
the plan that cannot slip. (18 Oct: §38 is that design. Two things said
here are corrected there: "a moved import" is not a kind griffe
reports, so it is not rewritten, §38.1; and the tests run only when the
user asks, §38.4.)

**Ask 2. Why LambdaRank? What else was tried, and where are the other
models' metrics?** *Where it stands:* answered more fully than was
asked, and not in LambdaRank's favour. Every comparison was made under a
rule fixed before the run, at seven cut dates, with PR-AUC, precision@10
and nDCG@20 and their intervals; each has its section and its script:

| compared | result | where |
|---|---|---|
| three labels for "used downstream" | `label_alias` ships: worst-case lift 2.30x against 1.91x | §24 |
| LambdaRank taught binary vs graded relevance | binary stays; graded won nothing clearly | §25 |
| six baselines: every change alike, semver, popularity, kind prior, a logistic regression on the same 17 features, path length | popularity and the regression are the ones that matter; the regression carries 90% of the ranker's lift | §5.2, §29.2, §30.3 |
| LambdaRank vs a LightGBM classifier (the plan's own sequence) | classifier median lift 4.14x, worst 2.03x; ranker 4.08x, worst 2.30x; neither clearly ahead | §29.2 |
| boosted trees vs the logistic regression | the classifier ahead at 6 of 7 dates by 1.2499x, a hair under the 1.25x fixed; no claim that trees capture structure a line cannot | §29.2 |
| trees sized by the data (CV tuning) vs fixed | tuned ships: median lift 5.20x against 4.08x | §30 |
| the 17-feature model vs path length alone, a rule with nothing fitted | no difference the rule can see on either measure | §34 |
| what ships: path length, a two-feature LambdaRank, the 17-feature model, and the model's order inside the rule's ties | **path length alone ships**; the model is the fallback | §36 |

So the honest answer to "why LambdaRank" is now: it was the right tool
for the question as the plan posed it (order one upgrade's changes, not
classify them one at a time), it was measured against a classifier, a
regression and a rule under tests fixed in advance, and the rule won.
What the learned model contributed was the finding: its gain table and
ablation pointed at path length, and the comparison then confirmed that
one feature was the model. The write-up presents it that way (§36.5), and
the table above is the "proof" that was asked for, in one place. A reviewer will
ask the follow-up, "then why machine learning at all?", and the answer
is in three parts: the label (whether real downstream code imports a
change, measured over 39,154 used symbols, is what makes any ranking
checkable), the pipeline that produces the changes, and the fixer, which
is where the work goes from here. A rule that beats the model is a
result; it is told as one.

**Ask 3. Does it run locally, with or without internet, or in a browser
with internet?** *Where it stands:* today, in a browser with internet.
The site (Vercel) calls the API (Render), which reads the database
(Neon); nothing runs on the user's machine. The fixer changes that,
because it has to run where the code is: a command-line tool on the
user's project, and a GitHub Action on a pull request. Decided today,
for the design (§38): the tool runs offline for every release already
analysed. The data it needs is small, every analysed change with its
score and usage count, about 28,000 rows, and ships inside the tool, so
rank, locate and fix work with no network at all for the 351 packages
and 3,204 releases the database holds today (§36.4's load). (18 Oct:
the figures §38.7 fixes are 21,452 changes, 3,204 releases, 351
packages, today's dataset after §33.5's deletions; the table's union is
larger and is not the bundle's source, for the reason given there.) Internet is needed only for a package or
version the bundle does not have (the source distributions have to be
downloaded to diff them), and the tool says so and stops rather than
guessing. The web site stays as the online face. This also protects the
demo: the plan's own warning is that the backend sleeps and the venue's
Wi-Fi fails, and a command-line run on a laptop does neither.

**What this changes in the plan.** The fixer design (§38) is written
this week with the offline bundle as a requirement, not a nicety; the
"models compared" table above goes into the write-up and slides as its own
page, since it is a direct answer to the reviewer; and the reviewer is told
the result before the next review, as a finding, with the table. The
question for the reviewer that is still open is the plan doc's: whether 20 Nov
is the final evaluation, which decides whether the holdout is opened on
16 Nov.

## 38. The fixer. The design, fixed before the code (18 Oct)

The reviewer's first ask (§37) is that the tool changes the code, not only
ranks the changes; the third is that it runs where the code is, offline.
This section is the whole design, written before any of it exists, sized
by today's data, read once by an independent reviewer whose findings are
folded in (the first draft overclaimed in six places and had two
unsound cases in each rewrite rule; §38.12 lists them), and it is what
the code of weeks 2 to 5 of the plan is checked against. The one
sentence: **for one upgrade of one package, the fixer lists the lines of
a project that each changed name touches, in the site's order, rewrites
the lines whose fix is mechanical, and prints a diff to review; it never
edits without showing the diff, never runs the project's code or the
package's unless told to run the tests, and never guesses a
replacement.** That is the shape every serious tool of this kind has
(ruff's NumPy 2 rule, bump-pydantic, MLCatchUp), and the reason is the
one §37 gives: a tool that edits a codebase without a review step is one
nobody would run on their own code.

### 38.1 What it does with each kind of change, sized by today's data

Counted on 18 Oct over the 21,453 rows the loader writes (changes.csv
less §33.5's version-string and metadata rows; the table holds 21,452,
one duplicate key dropped before insert, §8), and over the dev set's
16,580 rows for "used downstream" (`label_alias`, §24: a real downstream
package imports the changed name). The unit of every count here is a
ROW, which is a parameter for the parameter kinds: F12's convention,
under which `redis.Redis.__init__` with 49 moved parameters is 49 rows
and one function, and one call site.

| kind, as griffe reports it | rows | share | used downstream (dev set) | the fixer's action |
|---|---|---|---|---|
| PARAMETER_MOVED, same name, new position | 6,906 | 32.2% | 86 of 5,619 (1.5%) | **rewrite R1**: pass the argument by name |
| OBJECT_REMOVED | 5,556 | 25.9% | 74 of 4,036 (1.8%) | flag the lines; no replacement is guessed |
| ATTRIBUTE_CHANGED_VALUE, a constant's value | 4,355 | 20.3% | 117 of 3,029 (3.9%) | list the lines that read it, with old and new value; nothing to rewrite |
| PARAMETER_REMOVED | 1,613 | 7.5% | 81 of 1,125 (7.2%) | flag the lines that pass it |
| PARAMETER_CHANGED_DEFAULT | 912 | 4.3% | 84 of 859 (9.8%) | **rewrite R2** where the old default is a plain literal (at most 621 of the 912, §38.4): pin it in calls that leave the parameter out; the 291 sentinels, module constants and lambdas are flagged |
| PARAMETER_CHANGED_KIND | 596 | 2.8% | 17 of 575 (3.0%) | **rewrite R1** for the 457 that became keyword-only, where the old kind allows a keyword; flag the 139 that became positional-only |
| PARAMETER_ADDED_REQUIRED | 562 | 2.6% | 15 of 462 (3.2%) | flag: the user must supply a value |
| OBJECT_CHANGED_KIND | 375 | 1.7% | 39 of 332 (11.7%) | flag |
| CLASS_REMOVED_BASE | 367 | 1.7% | 70 of 360 (19.4%) | flag the subclasses and isinstance checks |
| RETURN_CHANGED_TYPE | 138 | 0.6% | 16 of 120 (13.3%) | flag the lines that use the result |
| PARAMETER_CHANGED_REQUIRED | 73 | 0.3% | 6 of 63 (9.5%) | **rewrite R2** where the old default is a plain literal: the value must now be supplied, and the old default is the one the call relied on; else flag |

Four things the counts say that the table does not. First, the ceiling
for automatic rewrites is 6,906 + 457 + 621 = 7,984 rows, 37% of all
rows, plus whatever part of the 73 has a literal old default; it is a
ceiling because R1 fires only where a resolved call passes the
parameter positionally and R2 only where a resolved call leaves it out,
and because some of the 621 are cosmetic (§38.4). Second, of the 605
rows the dev set says real code imports, 187 are of the three
rewritable kinds (86 + 84 + 17), and they are 92 functions; counted
directly on those rows (18 Oct, the same evening), 146 are rewritable
as the rules stand: the 86 moved, 3 of the 17 kind changes that became
keyword-only (the overall share, 457 of 596, does not hold among the
used ones), and 57 of the 84 changed defaults with a literal old
default; plus whatever of the 6 now-required parameters has one, which
griffe's message for that kind does not carry (§38.4). So roughly a
quarter of the ROWS that downstream code imports is of a rewritable
kind, 146 to 152 of 605. That is a share of
rows, not of call sites, and "imports" is what the label measures, not
"breaks" (§36.5: whether the importer passes those arguments, the label
cannot see). Third, the used-downstream rate runs the other way from the
rewritable kinds: the two R1 kinds are among the least used (1.5% and
3.0%) and the flag-only kinds the most (a removed base class 19.4%, a changed return
type 13.3%, a changed object kind 11.7%). The fixer automates the kinds
downstream code touches least, because those are the kinds whose fix
is mechanical; mechanical is not the same as important, and the write-up
says so before a reviewer does. Fourth, the moved parameters are
concentrated: 594 functions in 167 releases, and sglang's six releases
hold 4,467 of the 6,906 (0.5.10 alone 2,011), databricks-sdk 0.134.0
794 and pandas 3.0.0 146; a generated signature that reorders fifty
parameters is fifty rows and one call site, so counting rows overstates
the work and understates the value, and the measure that matters is
call sites in real code (§38.6). One row of the plan doc's table is
dropped: "a name moved to another module and still exported, rewrite
the import" has no kind behind it, since griffe's diff reports the old
path as OBJECT_REMOVED and has no move detection (checked in griffe
2.2.0's diff.py), so it is a flag like any removal until the ingest
records the link (§38.11).

### 38.2 Inputs

A project directory (default: the current one), a package name, the
version upgraded FROM and the version upgraded TO, and the bundle
(§38.7). The tool is run with the project's own interpreter (`python -m
fixer`, inside its environment), so the environment is that
interpreter's site-packages, from `sysconfig`; `--env <path>` names
another, and two environments are two runs. `--from` defaults to the
version installed there, read from the package's `*.dist-info/METADATA`
on disk (the directory name is the normalised distribution name,
`databricks_sdk-0.134.0.dist-info`), never by importing; the
distribution's import roots come from its `top_level.txt` or `RECORD`,
since the two names differ (the `griffe` distribution is a shell whose
code ships in `griffelib`; the ingest's `resolve_layout` does the same
job for sdists). `--to` defaults to the newest release of the package
the bundle holds. The changes in scope are every analysed change whose
version_to lies in (from, to], as the site's /analyze walks a range (§8,
`release_rows`), and the tool says for each release in the range what
the bundle says of it: compared and changed, compared and clean, or not
compared and why (§33.9's statuses), so an upgrade across a release
nobody compared is reported as such, never shown as safe. A package or
version the bundle does not have stops the tool with that sentence and
the one way forward (run the ingest, which needs the network to fetch
the source distributions); an empty range (the new version already
installed, so `--from` reads it) says so and stops; a `--to` newer than
the bundle's newest says the bundle was built on its manifest's date and
stops. It does not guess.

### 38.3 Locate: which lines use each changed name

Static only. The fixer parses every `.py` under the project with libcst,
one parser for locating and rewriting so positions agree, and imports
nothing from the project or the package; §17's rule for the ingest
(`scripts/test_no_execution.py`) is the fixer's too. libcst's qualified-
name metadata resolves the project's imports (`import pkg`, `import
pkg.mod as m`, `from pkg.mod import name as alias`) into the dotted path
each name stands for; the project's own relative imports between its
files are followed only if week 2 has time, and otherwise a name
imported from the project's own module is reported as unverified. Every
attribute chain, call, `isinstance` and base-class use is matched
against the changed symbols' paths: the definition path
(`redis.client.Redis`) and every export path the ingest recorded for it
(`export_paths`, `redis.Redis`), since downstream code imports the
short one. A call to a class is a call to its `__init__`, which is where
redis 8.0.0's 49 moved or re-defaulted parameters live (§36.5). A method
defined on a base or mixin and called on the subclass (redis's `set`
lives on a commands mixin and is called on `Redis` instances; §10.2's
fold records changes on the defining class) is matched through the
class's bases, read with griffe from the installed old version, so a
change on `CoreCommands.set` matches `Redis(...).set(...)`. A method
called on an instance is resolved only when the instance was made in
the same scope or module from a known class (`r = Redis(...)`, then
`r.set(...)`); any other `.set(` is reported as "unverified: a method of
this name on an object of unknown type", never dropped and never
rewritten. A reference that is not a direct call (`functools.partial(f,
1, 2)`, `map(f, ...)`, `super().__init__(host, port)` in a project
subclass, a project class that subclasses the package's) is reported as
"referenced, not called here"; project-side subclasses are not followed.
`from pkg import *` is reported as a file the tool cannot see through;
`getattr`, strings and `importlib` are invisible and the report says so
once. Each hit carries the file, line and column, the source line, the
change it matches, and its confidence: resolved, unverified or
referenced.

### 38.4 Rewrite: two rules, nothing else

Rewrites are computed per CALL SITE from every row of that function in
the range, never per row: a call to `Redis(...)` with 49 moved
parameters is one transform, a parameter with a moved row and a changed-
default row is handled once, and a call whose function also carries a
flag (a removed parameter, a new required one, a parameter made
positional-only) gets no rewrite, since R1 after a removal earlier in
the signature mis-names every argument after it (old `f(a, b, c)`, new
`f(a, c)`: `f(1, 2, c=3)` raises "multiple values for c"); the rewrite
is printed under the flag as what it would be once the flag is dealt
with. libcst makes the edits and keeps the file's formatting, comments
and quotes, so a diff shows the change and only the change.

**R1, pass by name.** For a resolved direct call passing positionally an
argument whose parameter PARAMETER_MOVED or became keyword-only
(PARAMETER_CHANGED_KIND), the positional arguments from that one to the
last are rewritten as keywords, `make_zipfile(dst, root, True)` becoming
`make_zipfile(dst, root, compress=True)`. The rule's premise, that
passing by name is valid before the upgrade and after it, holds only
under conditions the first draft left out, each read off the OLD
signature, which the fixer reads statically with griffe
(`allow_inspection=False`, as the ingest, §17; the same griffe version
as the ingest, so kinds and messages agree) from the installed old
version when it is installed, and otherwise flags: every parameter in
the rewritten run was positional-or-keyword in the old version (griffe
counts a positional-only parameter as positional too, so a MOVED row or
a "became keyword-only" row can sit on one that never took a keyword);
no parameter in the run became positional-only in the new version; the
call passes no more positional arguments than the old signature has
named ones (an overflow into `*args` has no name); the call has no `*`
or `**` unpacking (positions unknown); and griffe's position counts
`self`, so a method called on an instance or a class called as a
constructor is offset by one and `Redis.set(r, k, v)` is not, which the
fixture project tests both ways. A moved parameter that was also renamed
is REMOVED plus ADDED_REQUIRED to griffe and is outside the rule; one
already passed by name needs nothing and is listed as such. A function
whose old signature griffe cannot read (a `functools.wraps` shell of
`*args, **kwargs`, an `@overload` set, an attrs or pydantic class whose
`__init__` is generated; griffe synthesises `dataclasses` only; an
editable install griffe's finder does not see) is flagged with that as
the reason, so the user sees why. [Added 22 Oct, from the review of R1:
one premise the data cannot check. R1 assumes that no parameter BEFORE
the first moved one vanished without a row. griffe 2.2.0 reports no row
for a parameter removed when the new signature gains `*args` and
`**kwargs` together (diff.py counts it as swallowed) and reports the
parameters after it as moved, so `swallow(a, b, c)` -> `swallow(a, c,
*args, **kwargs)` is one MOVED row on `c`, and R1's `swallow(1, 2, 3)`
-> `swallow(1, 2, c=3)` raises "multiple values for c" on the new
version. The bundle's one-line message carries no positions, so the
fixer cannot see it; §38.6's hand check classes such a rewrite as unsafe,
and §38.11's ingest change would carry griffe's `details` ("position:
from 2 to 1"), which lets R1 withhold where the first moved parameter
moved DOWN, the mark of an unreported removal before it.]

**R2, pin the old default.** For a resolved direct call that does not
pass a parameter whose default changed (PARAMETER_CHANGED_DEFAULT) or
that is now required (PARAMETER_CHANGED_REQUIRED), and whose old
default is a plain literal, the fixer adds `name=<old default>` to the
call. griffe's message carries both values for a changed default and
neither for a now-required parameter ("Parameter is now required"), so
for the latter the old default is read from the old signature as R1
reads it, and without the old version installed those are flagged. "Plain literal" means: griffe's printed default parses with
`ast.literal_eval`, is not a mutable empty container (`[]`, `{}`,
`set()`, since a shared default and a fresh one are different programs
and a changed mutable default is usually the bug being fixed), and
differs in value from the new default (griffe compares source text, so
`'a'` to `"a"` and `1e3` to `1000.0` are rows; those are skipped, and
the 621 is therefore "at most"). [26 Oct, from the review of R2: the
parenthesis is wrong. griffe renders a constant default with `repr`, so
`'a'` and `"a"`, `1e3` and `1000.0`, `0x10` and `16` print the same and
produce no row (checked with griffe 2.4.1 on a two-version module, and
on the bundle: 0 of the 601 CHANGED_DEFAULT rows with a plain old value
are such a pair). The check stays in the code as a guard against a
reader that compares text, and the 621 is "at most" for the other
reasons only.] The conditions R1 has on kind and
unpacking apply: a positional-only parameter takes no `name=`, and a
call with `**` unpacking may already carry the name. What R2 claims is
exactly this: the call now states the value it relied on, so the
upgrade cannot change that value under it. Whether the new release
still treats that value as the old one did is the library's business
and sometimes it does not (a `None` that meant "the legacy path" and
now raises; a default that moved because its meaning moved), which the
signature cannot show and §38.6's hand check judges; so the report
prints each R2 line with its second option, "delete this argument to
accept the new default", and the old and new values side by side.
Nothing else is rewritten.

The output is a unified diff on stdout, or to a file with `--diff
<path>`; `--apply` writes the files and still prints the diff; a second
run after `--apply` finds nothing to rewrite, which is the test of
idempotence; the project's tests run only with `--test "<command>"`,
since that executes the user's code and the choice is theirs. Exit
codes: 0 nothing in the project touched, 1 lines flagged or rewritten
(this is information, not failure), 2 the tool could not run.

### 38.5 The report, and the site's order

Rank first, then fix, as the reviewer put it. The report has two parts. The
first is every change the locate step found in the project, ordered as
the site orders them, by path length, the ranker that ships (§36), with
the usage count beside each, then by name inside a tie, as the site
does; under each change its lines, and for each line the action:
rewritten (in the diff), flagged (with griffe's words, the reason where
a rewrite was withheld, and the old and new value where there is one),
unverified, or referenced. One call with several rows prints once, with
every row under it. The second part is the rest of the upgrade's
changes, ranked, one line each, so the user sees what the upgrade
changed that their code does not touch; it is cut at two hundred lines
with the count of the rest, since sglang 0.5.10 alone has 2,011.
Private names (`is_private`, hidden on the site) are reported when the
project uses them, marked private, since a project that imports a
private name breaks all the same. griffe is credited in the footer, as
everywhere.

The GitHub Action is not built before 20 Nov (§38.10). Its design, so
a reviewer can ask: a composite action on `pull_request` (never
`pull_request_target`: it must not check out a fork's code with write
rights), reading `==` pins of the project's direct dependencies from the
PR's diff of requirements and lock files, running the CLI once per
changed pin, and posting the report's first part and the diff as one
comment, cut to GitHub's limit; it never fails the check on flags, and a
fork's PR gets no comment since its token cannot write. Applying the
diff to the branch is a separate opt-in. The CLI alone meets the
reviewer's third ask; the action wraps it.

### 38.6 Measured by

Two numbers, as the plan doc fixed them. The first is above: the share
of rows each kind covers on today's data, 37% of rows rewritable as a
ceiling, about a quarter of the rows downstream code imports. The second
is the one that counts, in week 5, on real downstream code, with the
sample fixed here before any run. The downstream packages are the
usage scan's (`data/usage_pairs.csv`, one row per scanning package and
symbol it uses, `ml/ingest/run_usage.py`), restricted to those that use
a symbol with an R1 or R2 row in an upgrade of the dataset; the TEN with
the most such symbols are the sample, listed in NOTES before the run,
and the list is a convenience sample biased to large consumers, said as
such. The scan kept no version and deleted the trees, so each package's
latest release at a date stated in NOTES is resolved from PyPI's release
history and downloaded once (the network use, named), and the old
version of the changed package is installed from a wheel into a venv per
package, so R1 has a signature to read (installing a wheel runs no
package code; an sdist build would, and is not done). For each, the
fixer runs for the upgrade that produced the change, and the report
counts: hits, by confidence; rewrites proposed; then every proposed
rewrite is read by hand and classed correct, wrong, unsafe (parses but
changes meaning) or no-op (the code already passes by name or pins the
value), and thirty flagged lines in total across the ten are read the
same way. The number reported is the precision of the rewrites as a
count over a count, never a percentage alone, with the hits and the
unverified share beside it; if fewer than twenty rewrites are proposed
in all, the counts are reported and no rate is claimed. Recall is not
claimed, since nothing independent counts the call sites the tool
missed, and the report says so. No model is fitted anywhere in this, so
there is no split to protect, but the ten are named before the run for
the same reason every rule here is fixed before its number.

### 38.7 The offline bundle

The reviewer's third ask, and the demo's insurance against a sleeping
backend and the venue's Wi-Fi. The bundle is one SQLite file inside the
tool (the standard library reads it; no dependency), built by
`scripts/build_bundle.py` from today's CSV files through the loader's
own functions (`not_a_change`, `release_plan`), so it holds exactly the
rows the loader writes and the statuses the loader establishes, by the
same rules as the site: 21,452 changes, 3,204 releases, 351 packages
(§36.4's load, §33.6), a few megabytes. Not from the database, for one
reason the review found: the breakage table has no `export_paths`
column (migrations 001-004; `breakage_rows` writes symbol_path, kind,
sub_target and the feature columns), and §38.3's matching of the short
import path depends on it; so the table's 4,038 aged-out rows, which
have no changes.csv behind them, are outside the bundle, and the bundle
is today's dataset where the site is the union (§8). Putting
`export_paths` into `detail` through the loader would let a later bundle
be built from the table; it is a dataset change and waits (§38.11).
Three tables: `release` (package, version, released_at, analysis_status,
n_changes), `change` (package, version_to, symbol, export_paths, kind,
griffe's message, old and new value where the message has them, which
is the changed defaults and the changed values, not the now-required,
is_private, user_count, and the path-length score the site serves), and
`manifest` (built when, from which files, how many rows, the griffe
version). The tool never touches the network: rank, locate and rewrite
work for every release the bundle holds, and for anything else it stops
and says so (§38.2), including a bundle older than the release asked
about.

### 38.8 Hard parts, stated up front

Methods on objects need the object's type, which static analysis only
sometimes has; §38.3's "unverified" is the honest answer and its share
is reported. A behaviour change that leaves the signature alone is
invisible to griffe and so to any fixer built on it, and R2's pinned
value can be one (§38.4). R1 and the base-class matching depend on the
old version being readable from the environment; a CI runner, a PR that
has already bumped the version, or a project without the old version
installed gets flags, not rewrites, until §38.11. Generated or very
wide signatures (sglang's) produce many rows and few call sites.
Dynamic imports, `getattr`, star imports and string references are not
seen, and the report names the files where that could matter. The
automated kinds are the ones downstream code uses least (§38.1).
Anything the fixer cannot do, it says in the report rather than doing
less quietly.

### 38.9 What it never does

Edit a file without printing the diff. Rewrite a line it could not
resolve. Guess a replacement for a removed name or a value for a new
required parameter. Run the project's code or the package's, except the
project's tests when asked with `--test`. Change anything outside the
lines the located changes touch. Claim recall.

### 38.10 Where the code goes, and the order of work

A new top-level package `fixer/` (`bundle.py` reads the SQLite file;
`locate.py`; `rewrite.py`, the two rules; `report.py`; `cli.py`, run as
`python -m fixer <package> --from <version> --to <version> [project]`,
with a console script `breakrank-fix` once the repository has a
`pyproject.toml`, which both sides agree on),
`scripts/build_bundle.py`, and `scripts/test_fixer_*.py` against a small
fixture project checked into `tests/fixtures/`, with the same discipline
as every round since §33: expected results written first, guards broken
on purpose, both pandas versions where pandas is involved. New
dependency: libcst, for parsing and the rewrites. griffe is already the
extractor and reads the old signatures too. The review's finding on
feasibility is taken: the first draft's weeks held more than one person
part-time can build beside the 30 Oct target, so the order is by
value and the cuts are named. Week 2 (19 to 25 Oct): the bundle and
direct-import locate, with method calls on unknown receivers reported
as unverified and relative imports only if time remains. Week 3 (26 Oct
to 1 Nov): R1 against the fixture project and against redis 7.4.1 ->
8.0.0, the demo's upgrade, with its 49 parameters and its mixin
methods. Week 4 (2 to 8 Nov): R2, the report, the evaluation's venvs.
Week 5, 9 to 12 Nov: the evaluation of §38.6; 13 Nov the freeze, so a
bug the evaluation finds on 12 Nov is fixed and one found later is
recorded in the write-up, not fixed; 19 Nov the rehearsal. Cut in this
order if the weeks run short: the GitHub Action (already out), relative
imports and instance tracking in locate, R2, the evaluation's sample
from ten packages to five. R1 is 7,363 of the 7,984-row ceiling and
stays. The ranking work and this overlap until the 30 Oct target,
as the plan has it.

### 38.11 The ingest change this points at, not before 20 Nov

Three things the fixer would do better with data the ingest does not
yet keep: the old and new parameter lists of a changed function, with
their kinds, which would free R1 from needing the old version installed
and let the bundle carry the mapping; the link from a removed name to
the name it moved to, when a release re-exports it elsewhere, which
would make the plan doc's "rewrite the import" row real; and
`export_paths` in the table's `detail`, so a bundle could be built from
the union the site serves. All three are a `detail` field and a
re-ingest on a Linux machine, and all wait until after the review, as
every dataset change does. [22 Oct: a fourth, from the review of R1:
griffe's `details` for a moved parameter ("position: from 2 to 1 (-1)"),
which the one-line message the ingest keeps leaves out; with it R1 can
withhold where the first moved parameter moved down, §38.4's unreported
removal.]

### 38.12 What the review of the first draft found

Recorded as the rounds since §33 record theirs. Arithmetic: every count
and share held; one trio did not (the first draft gave the bundle
25,490 changes and 3,851 releases "of 351 packages", mixing the table's
union with today's load), and two units were wrong (the quarter is of
rows, by F12, and the label measures imports, not breaks). R1 had cases
its premise does not cover: a positional-only parameter that moved, a
parameter that moved and became positional-only, an overflow into
`*args`, a call with unpacking, a removal earlier in the signature, the
`self` offset, indirect calls, unreadable generated signatures; each is
now a condition or a flag in §38.4. R2 claimed behaviour unchanged where
it pins a value whose meaning may have moved; now it claims the pin,
excludes mutable empty defaults and cosmetic changes, and the hand check
judges the rest; PARAMETER_CHANGED_REQUIRED is R2's case too. The bundle
could not be built from the database for want of `export_paths`. The
evaluation could not recover the scanned sdists or give R1 a signature;
both are fixed in §38.6. The weeks held too much; the action is out and
the cuts are ordered. "All of it is located" and "by definition
installed" overclaimed and are gone. Left open for the API side: the new
directory and the `pyproject.toml` at the repository's root; whether
the site should mark R1 and R2 kinds as "fixable by the tool", one rule
on the kind and the message; and the Action, when it comes, with its
permissions (`pull-requests: write` for the comment, `contents: write`
only for the opt-in apply).

**The API side's answers (19 Oct), which fix the open points.** The API side read §38.1 and
§38.4 first, checked the sizing table (every share and the 7,984
ceiling) and found §38.7 answered the question it had, since the bundle
goes through the loader's own functions and so counts what the site
counts. (1) `fixer/` and a root `pyproject.toml`: yes, with four
conditions, each now part of §38.10. It packages only `fixer`, with the
SQLite bundle listed as package data: without an explicit package list
setuptools also finds `api/`, `db/` and `ml/` and refuses the build, and
without the package data the installed tool has no bundle. No pytest
settings in it, since `pytest.ini` takes precedence and anything under
`[tool.pytest]` would be silently ignored. The fixture project goes
under `scripts/fixtures/`, beside `scripts/test_fixer_*.py`, not
`tests/fixtures/`: CI's pytest collects everything under `tests/`, so a
`test_*.py` or `conftest.py` inside the fixture project would run in CI
against packages CI does not have. And since `--env` exists, the install
instructions say pipx plus `--env` pointing at the project's venv, so the
pinned griffe and libcst never land in the user's environment. The API side checks
Render and CI once it lands. (2) "Fixable by the tool" on the site: not
before 20 Nov. The bundle holds 3,204 of the site's 3,851 releases, so a
mark on the other 647 would send people to a tool that stops on them;
and R1 and R2 depend on the call, which the site cannot see, so the most
it could say is "may be rewritable". Revisited once `export_paths` is in
`detail` and the bundle comes from the table (§38.11). (3) The Action
waits, and the permissions split stands; two notes for when it is
built: a commit pushed with the default `GITHUB_TOKEN` starts none of
the repository's other workflows, so an opt-in apply would land without
CI running on it unless that is handled; and on a pull request the old
version is usually not installed, so until §38.11 it would mostly flag
(§38.8). The plan doc was brought in line with §38 the same evening:
the fixer table's rows, the weeks' items, "measured by", the decisions.
Week 2 begins with the bundle and locate.

### 38.13 Week 2, first half: the bundle and the rank step (19 Oct)

Built the same evening the API side's answers came, with the test's expected
numbers written before the code ran. `fixer/bundle.py` reads the bundle
(§38.7's three tables and manifest; `Bundle.upgrade` is (from, to] in
packaging's version order, with a release the bundle lacks, a package it
lacks, a downgrade and the same version twice each refused with the
newest it holds and when it was built; `Bundle.changes` is the site's
order, score then name; `Release.describe` is the site's wording per
status, §33.8's for unknown; `split_change` is the loader's rule for a
value out of griffe's words, for defaults and attribute values both).
`scripts/build_bundle.py` builds it from the CSV files through the
loader's functions, `package_rows`, `release_plan` (`unknown` for what
the files cannot establish), `not_a_change`, and `breakage_rows` as the
oracle: the records it writes must equal the loader's rows and keys or
it stops with REFUSING and writes nothing; public_depth as
ml/features/labels.py computes it, user_count by the exact symbol as the
site joins it, the score path length's within each release (ship.py).
`fixer/cli.py`, `python -m fixer <package> --from X --to Y`, does the
first of the three steps: the releases crossed with what the bundle says
of each, a warning when any was not compared, the changes ranked, and a
line saying locate and the rewrites are not in this version; exit 2 on
any refusal; `--from` defaults to the one-step upgrade until the
environment is read (§38.2). `pyproject.toml` under the API side's four
conditions (`fixer` alone, the bundle as package data, no pytest
settings, dependencies packaging, griffe <3 and libcst); a console
script `breakrank-fix`; checked by an editable install into a fresh venv
here, where `breakrank-fix --version` and `--list` ran. `.gitignore`
gains `*.egg-info/`, `build/`, `dist/` and `fixer/data/*.sqlite`: the
bundle is built where data/ is, and whether a copy is committed for
`pipx install` from a clone is the API side's call (a few megabytes, rebuilt
rarely).

Tested by `scripts/test_fixer_bundle.py`, 48 checks on both pandas
versions, over four small CSVs written to a temporary directory: a
package whose releases.csv agrees, with a moved parameter, a changed
default, a version string, a removed name twice under one key and a
constant whose name sorts last and depth first; a package with 2.9 and
2.10, so text order would be wrong; a package in changes.csv only, so one
release is unknown; one in releases.csv and packages.csv only. The
fixture is written by the test, since `*.csv` is ignored by git.
Twenty-six guards broken on purpose (eleven in the builder, eleven in
the reader, four in the command line): twenty-four turned a check to
FAIL, and two were caught before any check ran, by the guards themselves
(the builder that kept the duplicate key was refused by the oracle; the
manifest with another schema version was refused by the reader); three
survived at first (the site's order by name alone, since the fixture's
name order matched; a split kept where two were valid; `compared`
including no_baseline) and the fixture was strengthened until each was
caught. Against the scratch dataset of §33.9 (60 packages, releases.csv
with one disagreeing package): 7,812 changes, the number the loader sent
in every scratch run, 490 releases, 62 rows not changes, 0 duplicates,
and `python -m fixer pkg00 --from 1.3.1 --to 1.4.0` ranks its 40
changes. Expected on the Mac, from the 18 Oct files: 21,452 changes,
3,204 releases, 351 packages, 1,815 rows not changes, 1 duplicate key
dropped, as §33.6 and §33.10 have them. Locate is the second half of the
week.

**20 Oct: the build on the Mac, the API side's checks, and the second schema.**
The builder on the Mac wrote 351 packages, 3,204 releases (analysed_clean
1,531, analysed 1,141, unknown 232, no_baseline 178, analysis_failed 61,
yanked 37, no_source 24) and 21,452 changes, with 1,815 rows not changes
and 1 duplicate key dropped: the loader's numbers to the row. `python -m
fixer redis --from 7.4.1 --to 8.0.0` ranked the 134 changes §36.5's demo
quotes, `Redis.__init__`'s six changed defaults first and its moved
parameters after, and showed two things. The `retry` default is a
`Retry(...)` expression, which is why R2 stops at plain literals. And
every row read "used by 0", because the first bundle carried only the
exact-symbol count the site's usage_index joins, under which nobody
writes `redis.client.Redis.__init__`; the project's own notion of used
is the label's (§24), the most over the symbol and its export paths, by
which `redis.Redis.__init__` is reached. So the bundle moved to schema
2 with `alias_user_count` computed as ml/features/labels.py computes
it, beside the exact `user_count`; the report's "used by" is the label's
count and says so; a schema-1 bundle is refused by the reader. The API side
checked the branch against main the same afternoon: Render builds from
the requirements file alone and copies pyproject.toml and `fixer/` as
files, so no effect; CI runs nothing the branch touches and a trial merge
is clean. The API side asked for one copy of the bundle to be committed, rebuilt
only when the dataset changes, with the manifest's numbers in the commit
message, and found that `data/` at the top of .gitignore already hid
`fixer/data/`, so the line is now `!fixer/data/` (checked in a scratch
repository: the bundle and `fixer/data/__init__.py` become committable,
the top-level data/ and a stray .csv inside fixer/data stay ignored).
The API side's two setuptools notes are taken: `fixer.data` is a package of its own
(an `__init__.py`, listed in `packages`, the bundle its package data), and
the licence is `license = "MIT"` with `license-files`, on setuptools 77.
Checked here by a non-editable install into a fresh venv from a tree
holding a bundle: `breakrank-fix` ran from another directory with the
bundle found inside the installed package. Three more guards broken on
purpose for the second schema (the label's count without the export
paths, as a sum, and the report showing the exact count); the last
survived until the command-line check pinned the one symbol where the two
counts differ. 50 checks now; 29 guards, 27 caught by a check and 2 by
the builder's and the reader's own refusals. The fresh-clone test the API side
named (`pipx install .`, one run with the network off) is the 30 Oct
target's.

**20 Oct, late, into 21 Oct: the locate step, week 2's second half.**
Built with the expected hits written before the first run: the test's
docstring lists the 32 hits on 27 lines of the fixture project and, for
each, the confidence, the use, the change ids and the path the code
names. The first run found two defects against that table (an import
line of a name whose PARAMETERS changed was listed as "referenced", where
only a removed or re-kinded name's import is a hit; and the corner
project's file count was miscounted by me, not the tool). Five modules.
`fixer/env.py` reads the installed distribution from its `*.dist-info` on
disk (§38.2): METADATA's Name and Version, the import roots from
`top_level.txt` or else RECORD's first path components (not the
dist-info itself, caches, scripts outside site-packages or compiled
extension modules, which griffe cannot read), PEP 503 normalisation both
ways (`Databricks-SDK` and `databricks_sdk-0.134.0.dist-info` are one
name); `--env` is a venv root or any directory holding dist-info entries
(a Debian `dist-packages` is not named site-packages); two dist-infos of
one name, or none, stop the default with the sentence. `fixer/oldapi.py`
reads the OLD version with griffe, `allow_inspection=False` as the ingest
(§17; `scripts/test_no_execution.py` now greps `fixer/` for bare griffe
calls too and spies the fixer's reading of a package carrying a compiled
module: no import attempted, 7 checks): an export path to its defining
path (`alphalib.Client` -> `alphalib.core.Client`), the MRO, which class
defines a member (griffe resolves `Client.send` to `Base.send` itself), a
function's parameters with kinds and defaults, a class's `__init__`'s
with `self` kept, its own or the inherited one, and griffe's labels, so a
classmethod is known as one; a path griffe cannot resolve (one passing
through a module's import of another package, which `resolve_external=
False` leaves unresolved) answers None, never an exception.
`fixer/locate.py` is the step itself, `fixer/report.py` the two parts of
§38.5, `fixer/cli.py` gains `--env`, `--from` read from the environment
and `--rank-only` (the first week's output, the project unread; the
bundle test's command-line case now asks for it), and an unexpected error
is one line on stderr and exit 2, not a traceback and exit 1. The fixture
project sits under `scripts/fixtures/alpha_app/` with the pretend
installed package `alphalib` 1.0.0 and its dist-info under
`scripts/fixtures/site/`, as the API side placed them in §38.12, not
`tests/fixtures/` as §38.10 first wrote. The development venv needs
`pip install -e .` once, which brings libcst in from `pyproject.toml`
(`requirements.txt` is the pipeline's and stays so, §38.12); the 20 Oct
tests passed without it only because `cli.py` did not import locate yet,
and the first run on the Mac stopped on `ModuleNotFoundError` until it
was done.

Nine decisions §38.3 left open, each in the module's docstring and, where
the user sees it, in the report:

1. What a reference that is not a call settles. A removed or re-kinded
   object, a removed base and a changed constant are settled by naming
   the object (`partial(f)`, `isinstance(x, Client)`, `class Mine(Client)`,
   a read of the constant): resolved. A change to parameters or to a
   return type needs a call: the same reference is "referenced". One
   line can be both, as `class MyClient(Client)` is for the base removed
   (resolved) and for `__init__`'s moved parameters (referenced). An
   import line is a hit only for a removed or re-kinded name or module,
   since the import itself is what breaks; `from redis import Redis` is
   not a hit for `Redis.__init__`'s 49 rows, the calls are. A removed
   MODULE (griffe reports one row for it and does not descend) is a hit
   in every path through it: `import pkg.gone`, `from pkg.gone import x`,
   `pkg.gone.f()`, `x()`.
2. Unverified hits are listed only in files that import the package.
   §38.3's sentence was "any other `.set(` is reported as unverified,
   never dropped"; taken literally over a Django project it lists every
   `d.get(k)` in every file for redis's `get`. In a file that never names
   the package, `d.get(k)` is a dict's, and the report's closing sentence
   says "in the files that import the package". Inside such a file a
   dict's `.get` on a parameter is still listed; the file is the
   package's business.
3. An object made by another package's call (`requests.Session()`,
   `s = requests.get(...)`) or bound to a literal, a comprehension, a
   string, a number, a lambda or a comparison is not the package's and is
   not listed; a name bound to another name takes its binding. The
   project's own modules, imported relatively (`from .other import x`)
   or absolutely (`from myapp.factory import make_client`, `myapp` being
   any directory under the project that holds a `.py` file, with or
   without an `__init__.py`, under `src/` or `lib/` or anywhere, or a
   module directly under the project), are not another package's: what
   comes out of them is unknown, so `c = make_client(); c.send()` is
   unverified, as §38.3 has it; a project directory named like a real
   package errs towards unknown, never towards resolved. A project
   module that RE-EXPORTS the package's names is not followed, the
   week's named cut: a file that imports only project modules is not
   read for the package's names, and the report counts those files (the
   unparsed ones and the parsed ones that import none of the package)
   and says so.
4. Instances are tracked by binding, and a rebinding shadows what it
   hid: `r = Redis(...)`, `with Redis(...) as r`, `pool: Pool = Pool()`,
   in the function, an enclosing one or the module, and `self.x =
   Redis(...)` anywhere in the class, `x = Redis()` in the class body
   included; a pre-scan collects the module-level and `self.x` bindings
   first, so a function may use an instance assigned below it and a
   method one that `__init__` sets after it in the file. A parameter, a
   loop or comprehension variable, `except ... as`, `with ... as`, a
   lambda parameter, a local `def` or a name rebound to anything the
   tool does not understand is unknown inside its scope, not the
   module-level instance of the same name; a local `def Client` or
   `class Pool` hides the imported name for the lines after it; a class
   body's names are visible in the body alone, as in Python; a nested
   class's `self` is its own; a walrus binds like an assignment. A
   changed constant used as a receiver (`pkg.VERSION.split(".")`,
   `LIMIT.bit_length()`) is a read of it, as §38.1 asks, through the
   same prefix matching as a removed module's. `Client("h").send()` is
   an instance call; `Base.send(c, ...)`
   and `Client.__init__(self, ...)` are explicit-self calls, marked so for
   R1, and `Client.from_url(...)` is not, since griffe labels it a
   classmethod. The receiver recorded is the defining class
   (`redis.commands.core.BasicKeyCommands` for `r.set`, `alphalib.core.
   Client` for `Client(...)`) when the old version was read, the class as
   written otherwise. `self.send()` in a project subclass is unverified,
   and `super().send()` referenced, as §38.3 says: project classes are
   not followed. The result of a factory, the package's own included
   (`redis.from_url(...)`, `Redis.from_url(...)`), is unknown: return
   types are not inferred.
5. A file whose text never mentions one of the package's import roots
   (the first component of the symbol AND of every export path, since
   `_pytest.fixtures.fixture` is written `pytest.fixture`) is read but not
   parsed: no hit is possible in it, since every hit needs an import of
   the package in the file (decisions 2 and 3). libcst's scope and
   position metadata cost about a second per 1,000 lines, and the
   repository itself (101 files, 28,910 lines) took 29 s to scan for a
   package it never names; it takes 0.3 s now, and a project that uses
   redis in five of three hundred files parses five. Positions are
   resolved only for files with a hit, the wrapper does not copy the
   tree, and the report says "N file(s) read, M mention the import
   root(s) ...".
6. Columns are 1-based, as editors and flake8 print them.
7. `--from` defaults to the installed version; when the package is not
   installed in the environment the tool stops with the sentence (where
   it looked, give `--from` or `--env`), except under `--rank-only`,
   which keeps the first week's one-step default and says so in the
   header. A version spelled otherwise than the bundle spells it (`2.0`
   for `2.0.0`) is the bundle's by PEP 440. The old version is read only
   when the installed version IS the one upgraded from; otherwise the
   report says which version the environment has and that bases and
   signatures were not read, and a method on an instance whose path the
   bundle does not name is unverified instead of resolved (17 resolved
   and 11 unverified on the fixture, against 25 and 3 with the old
   version read); without the old version nothing is taken for a class
   that the bundle does not show to be one, so `Base.send(c, ...)` is a
   plain call then, with no self to offset. `--env` that is not a
   directory, or holds no dist-info and is no venv, is exit 2.
8. The report's first part is one entry per changed SYMBOL in the site's
   order, every row of it under it, then the lines; so `Client(...)` with
   three rows prints once with three rows and ten lines, as §38.5 asks
   for the 49-row case. Counts are lines and hits both ("27 line(s) use
   11 of the 12 change(s), 32 hit(s)"), since one line can carry two.
   The second part is cut at 200, and a changed value longer than 72
   characters is cut with an ellipsis in the one-line forms (redis's
   `REDIS_ALLOWED_KEYS` is a 44-name tuple that ran to a thousand
   characters on the first real run); the bundle holds the whole text,
   and R2 reads it there.
9. Environments and build output are not read: `.git`, `__pycache__`,
   `.venv`, `venv`, `node_modules`, `.tox`, `site-packages` and the like
   at any depth, `env`, `build` and `dist` only directly under the
   project (a package may be called `build`), and any directory holding
   a `pyvenv.cfg` whatever its name; the report names what it did not
   enter, caches and `.git` apart. A file that does not parse, is not
   UTF-8, or that libcst
   cannot analyse (a 800-term expression overflows its recursion) is a
   note, never the end of the run.

The review of 20 Oct, by a reader who had not seen the code written,
found nine things against the first version, and decisions 1, 3, 4, 5, 7
and 9 carry the fixes: (1) a module-level instance leaked into every
function that reused its name, so `def f(client): client.send()` was
RESOLVED to the module's `client`, a parameter, a loop variable, a `with`
or `except` name or a lambda parameter likewise, and a nested class saw
the outer class's `self.c`; the home-made scope table forgot a name
instead of shadowing it, and R1 would have rewritten those calls (fixed,
and nine shadowing cases are in the test); (2) an export path under
another root (`pytest.fixture` for `_pytest.fixtures.fixture`) was
invisible, and the text pre-filter skipped the file before parsing it
(fixed: every export path's root is the package's); (3) two uncaught
exceptions killed the run with a traceback and exit 1, libcst's
RecursionError on a long expression and griffe's AliasResolutionError on
a path through another package's import (fixed: a note per file, None
per lookup, exit 2 for anything unexpected); (4) the project's own
modules imported absolutely were "another package's", so `c =
make_client(); c.send()` was dropped where the relative spelling was
unverified (fixed; the re-export cut is now stated where it bites); (5)
a removed module was matched only by `from pkg import mod` (fixed, by
prefix); (6) without the old version the capital-letter guess made
`PIL.Image.open(...)` an explicit-self method call, which would have
inverted R1's offset on a CI runner (fixed: the guess no longer shapes
hits); (7) `Redis.from_url(...)` was an explicit-self call, griffe's
classmethod label unread, and a class inheriting `__init__` had "no
signature" (both fixed); `StrictRedis`, which redis defines as
`StrictRedis = Redis` and griffe records as an attribute, is not
recognised as the class, a limitation for the demo's project to remember;
(8) the report counted hits as lines and named the distribution where
it meant the import root (fixed), and a closing sentence promised "never
dropped" where another package's objects are not listed (reworded to say
exactly what is and is not); (9) `--from 2.0` was refused for a bundle
spelling `2.0.0`, and a project package called `build` or `env` was
skipped at any depth without a word (both fixed). The re-verification of
the fixes found the project-module rule too narrow (a namespace package without
`__init__.py`, or a package under `lib/`, was still "another package's"),
a local `def Client` not hiding the import, and, pre-existing, a changed
constant used as a receiver (`LIMIT.bit_length()`) giving no hit; all
three fixed and pinned, with the walrus, the unexpected-error exit and
the no-old-version shape of `Base().send()`. Checked on redis 7.4.1
installed in a scratch venv here (a wheel, no code run): griffe reads it
in 0.9 s; `Redis.__init__` has 50 parameters, `self` and the 49 of
§36.5; `set` and `get` are defined on `redis.commands.core.
BasicKeyCommands`, 22 classes in `Redis`'s MRO; on a small project,
`Redis("localhost", 6379, 0, None, 5)` and `redis.ConnectionPool(host=
..., port=..., db=0)` resolved through the old version's aliases without
export paths, `self.plain.set(k, v, ex=60)` resolved to the mixin, `d =
{}; d.get("a")` not listed, `redis.Redis.from_url(url)`'s result unknown
so its `.set` unverified. Those rows were mine; the first run against the
REAL bundle, on the Mac the same evening (21 Oct, redis 7.4.1 installed
from a wheel into `/tmp/redis741`, the ten-line project of
`redis_demo_cache.py` under `/tmp/redisdemo`): "2 line(s) use 49 of the
134 change(s), 2 hit(s): 2 resolved", the two `Redis(...)` calls under
`redis.client.Redis.__init__`, used by 2, with its six changed defaults
and forty-three moved parameters printed once under the one function,
§36.5's case to the row; the demo's `.set`, `.get`, `.delete`,
`from_url` and `ConnectionPool(...)` got no hit because 8.0.0 has no row
on them, so nothing was unverified either: the tool said neither more
nor less than the data holds. The 85 untouched changes followed in
PART 2.

Tested by `scripts/test_fixer_locate.py`, 75 checks on both pandas
venvs (it needs neither pandas), eight cases: the environment (a venv
root, a site-packages directory, RECORD without top_level.txt, a
dist-info whose directory name says one thing and METADATA another, two
installs); the old API (aliases, MRO, defining class, parameters, the
inherited `__init__`, labels, an unresolvable path); the fixture with and
without the old version; a corner project (skipped directories, a file
not in UTF-8, one that does not parse, a file mentioning the package
only in a comment, a package alias, star-arguments, a constant as
argument, a rebinding, another package's objects, `getattr`, annotations,
a closure, `self.x` set after its use, `Class.__init__(self)`, an
attribute base class, `super().send`, a literal's method, a name bound to
a name, the package's own factory's result, `with` inside a function, a
class attribute as `self.x`); the review's corners (the shadowing cases,
the project's modules under both spellings and a file reaching the
package only through them, under `myapp/`, `lib/myapp2/` without an
`__init__.py` and a file naming the package in a comment alone, the
other root, the removed module under seven spellings, the classmethod,
the 800-term expression, `build/` at the top against `myapp/build/`, a
`pyvenv.cfg` directory, a walrus, a constant as receiver, a local def
hiding an import); the report; the command line (exit codes 0, 1 and 2
as §38.4 has them, `--from 1.0 --to 2.0`, an unexpected error as one
line and exit 2). Seventy-five guards broken on purpose in a second
pass (forty-two in locate, five in env, eight in oldapi, eleven in
report, eight in cli, one in the fixture): seventy-three caught by a
check, two equivalent under the data (the usage count is per symbol, so
the least and the most over a symbol's rows agree; hits are per callee, so a
symbol's rows share them and any-of equals all-of). Three guards that
survived the first pass had no fixture to catch them (a rebinding that
pops instead of shadowing, an export path's root, a class body's names
leaking into its methods) and the review's project now catches each;
two others were found redundant by the first pass and removed rather
than kept dead. Still not followed, and said in the report: project
modules that re-export the package's names, return types, tuple
unpacking, `StrictRedis`-style assignment aliases.

### 38.14 Week 3: R1, pass by name (22 Oct)

Built the day after locate, the expected rewrite of every case written
before the first run: `scripts/fixtures/rewrite_app/cases.py` has one
call per line, twenty-seven of them after the review, and
`scripts/test_fixer_rewrite.py`'s docstring says for each whether it is
rewritten (and into what), withheld (and why) or needs nothing. The
first run got every decision of the first twenty right and two report
checks wrong (where the decision prints when one call meets two entries,
below). `fixer/rewrite.py` holds R1 as §38.4
has it, decided per CALL SITE from every row of the called function in
the range; `fixer/report.py` prints the decision under the call's line
("-> rewritten: ...", "-> withheld: <reason> | would be: ...", "-> needs
nothing from R1: <reason>") and counts them in the footer; `fixer/cli.py`
prints the unified diff after the report, writes it with `--diff <path>`,
writes the files with `--apply` and still prints the diff; `fixer/
locate.py` gains one thing R1 needed, a call to a class that inherits
its `__init__` meeting the rows on the class that defines it (`Child("h",
1, 2)` for rows on `Client.__init__`, through griffe's MRO).

What §38.4 fixed and the code does: the run is the positional arguments
from the first one whose parameter MOVED or became keyword-only to the
last, each named from the OLD signature (`Client("localhost", 6380, 2)`
-> `Client("localhost", port=6380, db=2)`), a parameter of another kind
of row included when it sits in the run (`retries`, R2's, in `Client("h",
1, 2, 3)` -> `Client("h", port=1, db=2, retries=3)`); withheld with the
reason when the old signature could not be read, when the call unpacks
`*` or `**`, when it passes more positional arguments than the signature
has named ones (the rest went to `*args`, or the call was already wrong),
when a parameter in the run was positional-only in the old version
(`helper(1, 2, 3)` with `b` moved: `b` has no name to pass), when the
function also carries a flag (a removed parameter, one added as required,
one made positional-only: `connect("h", 2, timeout=9)` is withheld with
both reasons and "would be `connect("h", port=2, timeout=9)`"), and when
the run would name a parameter the call also passes by keyword
(`Client("h", 1, port=2)`: already wrong, nothing guessed). The self
offset is griffe's: one for a constructor, an instance call and a
classmethod called on the class (`Client.from_url("u", 5)` ->
`Client.from_url("u", retries=5)`, the label read from the old version),
none for a function, an explicit-self call (`Base.send(a, b"x", 5)` ->
`Base.send(a, b"x", timeout=5)`) or a staticmethod (`Client.parse("u",
True)` -> `Client.parse("u", strict=True)`). Decisions beyond §38.4,
each in the module's docstring:

1. The kinds of a PARAMETER_CHANGED_KIND row are read from griffe's
   message ("Parameter kind was changed: positional or keyword ->
   keyword-only"), since the bundle's value columns hold only values
   that parse as expressions (§38.13) and kinds do not. "-> keyword-only"
   is R1's; "-> positional-only" is a flag; any other change of kind is
   a flag too, named as not a case R1 covers.
2. Two decisions need no signature and are made without the old version:
   every moved parameter already passed by name, and no positional
   argument at all. Everything else without the old version is withheld
   as "the old signature could not be read", with the environment's
   sentence.
3. A withheld rewrite is still computed where it can be, and printed as
   what it would be, so the user sees the fix once the flag is dealt
   with; a flag that stops the computation (unpacking, overflow, the
   signature unread, a positional-only name) prints the reason alone.
4. libcst makes the edit: the keyword goes in as `name=value` with no
   spaces, as PEP 8 writes keyword arguments, and everything else in the
   file, the comment inside a multi-line call, the line endings and a
   byte-order mark included, stays as it was. A call and the call made
   on its result at the same column (`Client("h", 1).send(b"t", 5)`) are
   told apart by the node's end, which the hit now carries; both are
   named, and the outer one's text shows the inner one already named. A
   call made on a call's result (`Client("h", 1)("x")`, `deco(3, 2)(g)`)
   is a call on an object the tool does not know: the inner call is the
   hit and is rewritten, the outer is not resolved by name, although
   libcst would name it after the inner callee; what calling an instance
   returns is unknown too, so `Client("h", 1)("x").send(...)` and `r =
   Client("h", 1)("x"); r.send(...)` are unverified, not the class's.
5. A reason that would list the 43 moved parameters of `Redis.__init__`
   lists six and says how many more; a call spanning lines prints on one
   line under its hit.
6. One call, one decision, from the parameter rows of EVERY function the
   call meets: an export path can name two defining paths inside the
   range (a class that moved modules), and a parameter removed under one
   withholds the rewrite found under the other; the signature is read
   from the first of them the old version has. The decision prints under
   each of those functions' entries in PART 1, and not under the class's
   own entry (`CLASS_REMOVED_BASE`) that the same call also meets: a
   rewrite of the arguments is not an answer to a removed base.
7. The diff is one `patch -p1` and `git apply` accept: every line
   terminated, and the "No newline at end of file" marker where a file's
   last line has none (difflib leaves that line open, and the next
   file's header glued to it). `--diff <path>` writes the file even when
   there is nothing to rewrite, empty, and says so, so a script that
   applies it finds it.
8. `--test "<command>"` of §38.4 is not built this week: it runs the
   user's code, and whether the fixer should offer that at all is for
   the evaluation's week to decide; nothing runs that the user did not
   start. Not followed, and said: a call on an instance (`w(1, 2)`) for
   a change on `__call__`; and §38.4's unreported removal, the premise
   the data cannot check.

The redis demo, corrected: the morning's claim that `Redis("localhost",
6379, 0, None, 5)` would get its arguments named was wrong, and the
expected results written before the run caught it. The 43 parameters
8.0.0 moved are `connection_pool`, `decode_responses`, `encoding` and
the rest of the keyword tail; `host`, `port`, `db`, `password` and
`socket_timeout`, the five that call passes by position, did not move,
so R1 says "needs nothing: the moved parameter(s) are not passed here".
What that call needs is R2: `socket_timeout=None` is one of the six
defaults 8.0.0 changed. With a mock row that moves `port` and `db`, the
same call is rewritten to `Redis("localhost", port=6379, db=0,
password=None, socket_timeout=5)`, the two last names griffe's reading of
the installed 7.4.1 and not the mock's, which is what the week was for.

The review of 22 Oct, by a reader who had not seen the code written,
found one soundness defect and four lesser ones against the first
version, and decisions 4 to 7 above carry the fixes: a call made on a
call's result (`f2(1, 2)(3, 4)`) was renamed at the OUTER call with the
outer call's shape, since libcst names a call after its callee through
an inner call, so `Widget("w", 2)(5, 6)` became `Widget("w", 2)(5,
size=6)`, a TypeError on the new version, and the moved argument stayed
positional (fixed: the outer call is not resolved by name, and after the
re-verification found the same root one level deeper, neither is a
method on what calling an instance returned, nor a name bound to it);
the diff was
malformed where a rewritten line was a file's last and had no newline,
and `patch` rejected it (fixed, and the test now applies the diff with
`patch`); one call meeting two defining paths got two decisions, a
rewrite in the diff and a withheld one in the report (fixed: one
decision from both); a byte-order mark was dropped by the rewrite, a
change outside the located lines (fixed); and a multi-line call broke
the report's line (fixed). It also named the premise now in §38.4, the
unreported removal, which no code can fix from this data; `__call__` as
a call site locate misses; and six guards the test could not catch (a
new-required row never meeting a plan, a kind change R1 does not cover,
a diff joined wrongly, a duplicate of a non-moved name in the run, the
long list's cut, keyword-only parameters counted as named), each now a
case. Nothing it tried in the offsets, the syntactic forms, idempotence
or the redis snippets came out wrong: `redis.Redis("h", 6380, 2, "pw")`
-> `password="pw"`, `r.set("k", "v", 10, 5, True)` -> `ex=10, px=5,
nx=True` under a mock row, with 7.4.1's names.

Tested by `scripts/test_fixer_rewrite.py`, 36 checks on both pandas
venvs: griffe's words and the offset; the twenty-seven cases with the
old version read (29 hits on 27 lines, 15 rewrites on 15 source lines, 9
withheld, 3 need nothing, two calls on what an instance returned
unverified, the diff's exact lines, the files unwritten by a plain run);
the same without the old version (the two calls on the instance `a` and
the `.send` of line 30 unverified and so not R1's, `Child(...)` no hit,
22 withheld, the all-by-name case decided without the signature, an
empty diff); apply to a copy and run again (idempotence: the same 29
hits, no rewrite, the fifteen "already passed by name", the nine
withheld as before, the original untouched); the
edges (a file without a final newline followed by another, `patch -p1`
accepting the diff, the byte-order mark through `--apply`, one call
meeting two defining paths, the long list, the one-line call); the
command line (the decisions under the lines, under the function's entry;
`--diff` and `patch` accepting what it wrote; `--apply`; the run after
it; `--diff` with nothing to rewrite; the run without the old version).
Forty guards broken on purpose (twenty-six in rewrite, six in report,
three in cli, four in locate, one in the fixture): thirty-nine caught,
one equivalent (keyword arguments counted in the run's index,
which cannot matter since Python puts every keyword after every
positional). The redundant second guard on unresolved hits in
`r1_plans`, found by the pass, was removed rather than kept dead.

### 38.15 Week 4: R2, pin the old default. The rule, fixed before the code (26 Oct)

For the record, since §38.13 and §38.14 were written before their pushes:
the bundle is 0bf904f, locate 27432ec (22 Oct) and R1 f9276bf (24 Oct),
all on ml/db-writer. R1 landed a week ahead of §38.10's plan, so R2
starts 26 Oct. What follows was written and pushed before any of it ran.

**What R2 does**, as §38.4 fixed it, decided per CALL SITE from every
row of every function the call meets, in the same pass as R1, so a call
to `Redis(...)` gets ONE decision from its 43 moved parameters and its
six changed defaults, and one edit. For each PARAMETER_CHANGED_DEFAULT
row (its old and new value are the bundle's, griffe's "Parameter default
was changed: OLD -> NEW" split as the loader splits it) and each
PARAMETER_CHANGED_REQUIRED row (griffe says only "Parameter is now
required"; the old default is read from the old signature, as R1 reads
the names), a call that does not pass the parameter gets
`name=<old default>` appended, when the old default is a plain literal:
it parses with `ast.literal_eval`; it is not a mutable container (`[]`,
`{}`, `[1]`: a shared default and a fresh one are different programs,
§38.4's reason, which holds for a full container as for an empty one;
`set()` does not parse and is caught by the first test); and
where the new default is a literal too, the two differ in value or in
type (`'fast' -> "fast"` and `1e3 -> 1000.0` are rows because griffe
compares text; they are listed as "changed only in spelling" and nothing
is pinned). What R2 claims is §38.4's: the call now states the value it
relied on. Whether the new release treats that value as the old one did
is printed beside every pin as the user's second option, "delete this
argument to accept the new default", with the old and new value.

**Decisions**, each in the module's docstring:

1. Passed or not. A parameter is passed when the call names it, or when
   it sits among the positional arguments by the OLD signature, with
   R1's offset (one for a constructor, an instance call and a classmethod
   called on the class; none for a function, an explicit-self call and a
   staticmethod). Without the old signature, a parameter the call names
   is passed and needs nothing; every other pin is withheld as "the old
   signature could not be read", since whether a positional argument
   already fills the parameter, and whether it takes a keyword at all,
   is unknown. R1 decides "no positional argument" without the signature
   because that outcome is nothing; R2's outcome is an edit, and an edit
   is never made on a guess.
2. `*` or `**` unpacking withholds every pin: the call may already pass
   the name.
3. A positional-only parameter is never pinned: it has no name to pass.
   Its row is listed with the old and new value, for the user.
4. A call that is already wrong is withheld, as R1 withholds it: more
   positional arguments than the old signature has named ones with no
   `*args` to take them, or a parameter passed by position and by
   keyword. The tool does not edit a call the old version would have
   rejected.
5. The function's flags withhold R2 as they withhold R1 (§38.4: a
   parameter removed, one added as required, one made positional-only),
   and the pins are printed as what they would be. [26 Oct, from the
   review: two more flags, found by R2 and honoured by R1 as well. A
   parameter now required whose old default cannot be pinned (positional-
   only, or not a plain literal): the call will not run on the new
   version whatever else is done, so it is a flag like a parameter added
   as required, not a row listed beside the pins. And one name resolving
   to two functions the old version has with different signatures (a
   compatibility shim, `try: from alphalib import Client / except
   ImportError: from alphalib.opts import Session as Client`): the edit
   computed on one may be wrong for the other, so both rules are
   withheld with that as the reason.]
6. The pins go after the last argument, in the order of the old
   signature, as `name=value` with no spaces. When the call ends with a
   trailing comma on its own line, each pin takes a line of its own with
   the arguments' indentation and the trailing comma stays last;
   otherwise the pins join the line. After `--apply` every pinned
   parameter is passed by name and R2 pins nothing: the idempotence test
   covers both rules. [26 Oct, from the review and the probes: a call
   spanning lines without a trailing comma keeps `)` where it was; a
   same-line trailing comma (`f(a,)`) takes one space after each comma;
   a comment on an earlier argument's line is not copied to each pin
   line, and a comment on the last argument's own comma stays on that
   argument; a bare generator argument (`f(x for x in y)`) takes its
   parentheses once it is named or another argument follows, by either
   rule, since it is legal only alone; and the diff splits the file on
   `\n` alone, since `str.splitlines` also breaks at a form feed and a
   few other characters Python keeps inside a line, which put the
   no-newline marker in the middle of a hunk.]
7. What is not pinned is said, with the old and new value, so the user
   can set it: a default whose old value is not a plain literal (redis's
   `retry=Retry(...)`, the fixture's `limit=DEFAULT_LIMIT`), a mutable
   container, a positional-only parameter. A call with pins and
   such rows is rewritten with the rows listed beside the pins; a call
   with such rows and nothing to pin is withheld, with them as the
   reason; a cosmetic row alone is "changed only in spelling", nothing.
   [26 Oct, from the review: "withheld" was carrying two meanings, the
   tool refusing an edit and the tool having nothing it can do, and
   after `--apply` every pinned call fell into the second, so the footer
   read "0 pinned, 18 withheld" for a project the tool had just
   rewritten. The second is now a third outcome, "left to you": the
   call's headline reads `-> left to you`, the R2 line `R2 left to you:
   limit (...), hooks (...)`, and the footer counts it apart: `R2, pin
   the old default: N pinned, M withheld, K left to you, J need nothing`.
   Also: a mutable container inside a tuple (`([1],)`) is a mutable
   container; a row on a name the old signature read does not have is
   never pinned on the row's word alone; and a row whose message carries
   no values is "left to you" with that said.]
8. One decision per call in the report, three lines at most:
   `-> rewritten: <the call as it will read>`, `-> withheld` or
   `-> needs nothing`; then one line per rule that has rows on the
   function: `R1, pass by name: port, db`; `R2, pin the old default:
   retries=3 (now 5 in 2.0.0); delete an argument to accept its new
   default`; `R1 withheld: <reason> | would be: <the call>`; `R2:
   already passed: retries`. A withheld rule's "would be" is the call
   with that rule's edit alone: a rule keeps an edit it withholds only
   under the function's flags (decision 5), which withhold both rules,
   so there is never another rule's edit to add. The footer counts each
   rule: `R1, pass by name:
   N call(s) rewritten, M withheld, K need nothing. R2, pin the old
   default: N call(s) pinned, M withheld, K need nothing; the diff
   follows.`
9. Not built, as §38.14's item 8: `--test`. [26 Oct: and the review's
   outside-the-rule idea, pinning a positional-only now-required
   parameter by position when every positional-only one before it is
   passed, stays outside: the rule names parameters, and a positional
   pin would have to be read against the whole run.]

**Expected, written before the first run.** Three parts.

(a) `cases.py`, R1's 27 lines against the same rows: R1's own decisions
do not move (15 rewritten, 9 withheld, 3 need nothing). R2 has rows on
two of their functions, `retries` 3 -> 5 on Client.__init__ and `d` 1 ->
2 on helper, so every Client call that does not pass `retries` and is
not withheld gains `retries=3`, and `helper(1, 2, 3)`, whose R1 is
withheld (b positional-only), gains `d=1`: of the 19 calls R2 meets [20
once the pass that broke the guards gave `spread`'s `flag` a row, the
twentieth withheld by spread's flag], 13 pinned (lines 9, 10, 11, 12,
15, 20, 22, 24, 25, the constructor of 30, 33, 34, 35), 4 withheld (14
unpacking; 16 and 29 already wrong; 32
already wrong, and like R1 the tool prints no would-be for a call that
was wrong before the upgrade), 2 need nothing (13 and 31, `retries`
passed). The file's decisions become 18 rewritten, 8
withheld (31 counts as withheld, since R1 is), 1 needs nothing, 27 as
before; line 9 reads `Client("localhost",
port=6380, db=2, retries=3)`, line 11 `Client("localhost", port=6380,
db=2, retries=3)` under a nothing from R1, line 12 `Client("localhost",
retries=3)`, line 20 `helper(1, 2, 3, d=1)` with R1's reason beside it,
line 25 keeps its comment, `Client("h", port=1,  # the port` / `db=2,
retries=3)`, and line 30 reads `Client("h", port=1,
retries=3).send(b"t", timeout=5)`.

(b) `defaults.py`, R2's own cases against `alphalib.opts` (1.0.0:
`fetch(url, timeout=None, retries=3, verify=True, mode='fast',
limit=DEFAULT_LIMIT, hooks=[], pool=None, tags=())`; `shape(a, b=1, /,
c=2, *, d=1e3)`; `ship(path, compress=False)`; `Session.__init__(self,
host, port=6379, *, protocol=2, keepalive=None)`; `Session.get(self,
key, default=None)`) and sixteen rows for 2.0.0: fetch's timeout `None
-> DEFAULT_TIMEOUT`, retries `3 -> 5`, verify `True -> False`, mode
`'fast' -> "fast"`, limit `DEFAULT_LIMIT -> 20`, hooks `[] -> None`,
pool `None -> Pool()`, tags `() -> None`; shape's b `1 -> 2`, d `1e3 ->
1000.0`, c now required; Session's protocol `2 -> None`, keepalive
`None -> True`; get's default `None -> SENTINEL`; ship's compress
`False -> True` and `dest` added as required.

|   | call | R2 |
|---|---|---|
| 7 | `fetch("u")` | pinned: `fetch("u", timeout=None, retries=3, verify=True, pool=None, tags=())`; not pinned: limit (old default not a plain value), hooks (mutable container); mode changed only in spelling |
| 8 | `fetch("u", 5, 9)` | pinned `verify=True, pool=None, tags=()`: timeout and retries are passed by position |
| 9 | `fetch("u", retries=1, verify=False, pool=None, timeout=1, tags=(1,))` | withheld: every pinnable parameter is passed; limit and hooks are the reason, listed with their values |
| 10 | `fetch("u", **kw)` | withheld: unpacking |
| 11 | `fetch(*args)` | withheld: unpacking |
| 12 | `shape(1)` | pinned `shape(1, c=2)`: c now required, its old default from the signature; b not pinned, positional-only; d changed only in spelling |
| 13 | `shape(1, 2, 3)` | needs nothing: b and c passed by position; d changed only in spelling |
| 14 | `Session("h")` | pinned `Session("h", protocol=2, keepalive=None)`, keyword-only parameters, in the signature's order |
| 15 | `Session("h", 1, protocol=3)` | pinned `keepalive=None` |
| 16 | `h.get("k")` | pinned `h.get("k", default=None)`: self offset |
| 17 | `Session.get(h, "k")` | pinned `Session.get(h, "k", default=None)`: no offset |
| 18 | `ship("p")` | withheld: dest added as required; would be `ship("p", compress=False)` |
| 19 | `alphalib.opts.fetch("u", timeout=2)` | pinned `retries=3, verify=True, pool=None, tags=()` |
| 20 | `fetch("u", 1, 2, 3, 4, 5, 6, 7, 8, 9)` | withheld: 10 positional, 9 named, already wrong |
| 21–24 | `fetch(` / `"u",` / `retries=1,` / `)` | pinned, one pin per line: `"u",` / `retries=1,` / `timeout=None,` / `verify=True,` / `pool=None,` / `tags=(),` / `)` |

Nine pinned, five withheld, one needs nothing, fifteen calls; no R1 row
on these functions, so no R1 line under them. The project's footer then
reads: R1 15 rewritten, 9 withheld, 3 need nothing, as before; R2 22
pinned, 9 withheld, 3 need nothing; and after `--apply`, R1 0, 9, 18 and
R2 0, 9, 25. [What the file holds after the two rounds below: twenty-two
calls, with 25 (a comment on the first argument), 29 (a comment on the
last argument's comma), 33 (`wrap(1)`, y positional-only and now
required), 34 (`emit(x for x in y)`, R1 alone on a generator), 35
(`fetch()`), 36 (a blank line between the arguments) and a `ghost` row
on `Session.get`; the project's footer reads R1 16 rewritten, 9
withheld, 4 need nothing; R2 26 pinned, 10 withheld, 2 left to you, 3
need nothing; after `--apply` R1 0, 9, 20 and R2 0 pinned, 10 withheld,
13 left to you, 18 need nothing; without the old version R1 0, 24, 1 and
R2 0, 37, 2, 1. The test's docstring is the table of record.] Without the old version:
the two unpacking cases and the three calls that name every pinnable
parameter are decided (10, 11 withheld; 9 withheld for its flags; 13
withheld, since whether b and c are passed by position is unknown
without the signature, and so is 8), and every other call is withheld
with "the old signature could not be read"; the instance call on line
16 is unverified without the version, as §38.14 has it. Over both files
that is R2 0 pinned, 31 withheld, 1 need nothing (line 31 of cases.py,
`retries=9` by name).

(c) The demo, against the REAL bundle with redis 7.4.1 installed from a
wheel: 8.0.0 changed six defaults of `redis.client.Redis.__init__`:
socket_timeout `None -> DEFAULT_SOCKET_TIMEOUT`, socket_connect_timeout
`None -> DEFAULT_SOCKET_CONNECT_TIMEOUT`, socket_keepalive `None ->
True`, socket_keepalive_options `None -> SENTINEL`, retry
`Retry(backoff=ExponentialWithJitterBackoff(base=1, cap=10), retries=3)
-> Retry(...DEFAULT_RETRY_BASE...)`, protocol `2 -> None`. 7.4.1's
signature has them at positions 5, 6, 7, 8, 15 and 44 of 50. So
`Redis("localhost", 6379, 0, None, 5)` passes socket_timeout by
position (the fifth), and R2 pins the other four plain ones in signature
order: `Redis("localhost", 6379, 0, None, 5, socket_connect_timeout=None,
socket_keepalive=None, socket_keepalive_options=None, protocol=2)`, with
retry listed as not pinned (old default not a plain value) and R1's
"needs nothing" beside it. `Redis(connection_pool=pool)` passes none of
the six, so it gets all five plain ones, `socket_timeout=None` first.
Said before the evaluation says it: with a connection pool the socket
settings are the pool's, so those pins are needless in the sense of
§38.6, correct and harmless; the tool cannot know, and the report's
"delete this argument" line is the answer. The `.set`, `.get`, `.delete`
and `ConnectionPool(...)` calls have no row and get nothing.

**Measured by** the same three things as the weeks before: the test's
checks, every guard broken on purpose afterwards, and an independent
review of the code with its fixes re-verified.

**The first run (26 Oct), and what it corrected.** `fixer/rewrite.py`
decides both rules in one pass (`decide`, one `Plan` per call with a
`Rule` for R1 and one for R2); `fixer/report.py` prints the three lines
and the two-rule footer; `fixer/cli.py` calls `decide`. The first run
got every decision of the forty-three calls right against the table
above, and two of the expectations written before it wrong, both kept
on record here: `h.get("k")` resolves WITHOUT the old version, since
`Session` is imported by its defining path and `get` is defined on
`Session` itself (it is `a.send(...)`, defined on a base class, that
needs the MRO the old version gives), so the count without the version
was off by one; and after `--apply` the calls whose unpinnable rows
remain were counted as "need nothing" where decision 7 said withheld,
the contradiction the review then named and decision 7's bracket
resolves. Three cases were added during the first pass that broke the
guards, each with its expected result first: a changed default on
`spread`'s `flag`, behind a call that overflows into `*rest`, which R2
must not read as "already wrong"; a row on a name (`ghost`) that
`Session.get` does not have in the old version the tool reads, never
pinned on the row's word alone; and a multi-line call with a comment on
an earlier argument, whose comment must not be copied onto each new
line.

**The review (26 Oct)**, by a reader who had not seen the code written,
with the fixes checked again afterwards. No pin was found that changes
a program's meaning: the pins are literals, so they capture no name,
and position, keyword, unpacking, `**kwargs`, positional-only, the
inherited `__init__`, the three offsets, a call on a call's result, two
calls at one column, a dataclass's synthesised `__init__`, a byte-order
mark, CRLF endings and a file without a final newline all held under
its probes. It found, most serious first: (1) a malformed diff when the
file holds a form feed or another character `str.splitlines` breaks at
and Python does not (`\x0b`, `\x0c`, `\x1c`-`\x1e`, `\x85`), present
since week 3: the marker landed inside the hunk and `patch` refused it;
fixed by splitting on `\n` alone, pinned by a test with a form feed and
a file separator. (2) R1 alone on a bare generator argument wrote
`spread(first=x for x in y)`, a SyntaxError, since the parentheses were
added only on R2's path; fixed in the one place both rules go through,
pinned by `emit(x for x in y)`. (3) A comment on the last argument's own
comma was moved onto the last pin; fixed, pinned by line 29. (4) A name
resolving to two functions the old version has, with different
signatures, took the first signature silently; now a flag for both
rules, pinned by the shim case. (5) A parameter now required whose old
default cannot be pinned left the call "rewritten" though it will not
run on the new version; now a flag, as a parameter added as required
is, and the flag reaches R1's line too. (6) A list inside a tuple
default passed the mutable-container check; closed, one level at any
depth. (7) The claim that griffe reports spelling-only rows is false
(§38.4's bracket); the cosmetic check stays as a guard and the claim is
withdrawn. (8) §38.15's counts had gone stale against the fixture as the
rounds grew it; the brackets above say what the file holds, and the
test's docstring is the table of record. (9) "Withheld" meant two
things; decision 7's bracket, "left to you". Two wording slips in the
module docstring, and a stray space in a folded one-line call, fixed.
Test gaps it named, each a case now: an empty call, a blank line
between arguments, the now-required row without the signature, a row
whose message carries no values. Nothing the review tried in the pins'
values (`"it's"`, `b'x'`, `...`, `-1`, `'a\nb'`, `'é'`, `(1, 2)`) came
out wrong, and `10 ** 6`, `frozenset()`, `1 if X else 2` and a bare
name were "not a plain value" each.

**Guards broken on purpose**, 56 over the two rounds (45 in rewrite, 7
in report, 1 in cli, 3 in the fixture rows): 51 caught by a check; 2
stopped the run before any check printed (libcst refusing pins placed
before the positional arguments, "Cannot have positional argument after
keyword argument"; an IndexError on the empty call `fetch()` once its
guard was gone, which is the fixture reaching the guard); 3 equivalent
(griffe never reports a row whose old and new text are identical, so a
text comparison for non-literal values changes nothing; it reports "now
required" only for a parameter that had a default, so the guard for one
that had none has no input; a now-required row without the signature is
withheld by the same guard that withholds every other pin). Three
guards survived the first pass for want of a case (the `*args`
overflow, the ghost row, the comment on a pin line) and one the second
(R2's flag reaching R1, until `wrap`'s `z` moved), and the fixture now
holds each. One dead branch found by the pass was removed rather than
kept: a withheld rule's would-be rendered "with the other rule's edit",
which never applies, since a rule keeps an edit it withholds only under
the function's flags, which withhold both.

**The real run**, the redis demo against the committed bundle with
7.4.1 installed from a wheel into a scratch venv here, on a project
with the two calls of §38.14's demo: "2 line(s) use 49 of the 134
change(s), 2 hit(s): 2 resolved"; `Redis("localhost", 6379, 0, None,
5)` -> rewritten `Redis("localhost", 6379, 0, None, 5,
socket_connect_timeout=None, socket_keepalive=None,
socket_keepalive_options=None, protocol=2)`, R1 "the moved parameter(s)
are not passed here" and R2's line naming the four pins with their new
values and `retry` as not pinned (old default `Retry(...)` is not a
plain value); `Redis(connection_pool=pool)` -> all five, `socket_timeout
=None` first; the footer "R1, pass by name: 0 call(s) rewritten, 0
withheld, 2 need nothing. R2, pin the old default: 2 call(s) pinned, 0
withheld, 0 left to you, 0 need nothing; the diff follows." Applied to
a copy, the file parses, and run again: 0 pinned, both calls "left to
you" for the unpinnable `retry`, and no diff. Exactly (c) above, to the
argument. Read on the way: the bundle's manifest records griffe 2.3.0,
the version installed on the Mac when the bundle was built on 20 Oct
(`build_bundle.py` writes `importlib.metadata.version("griffe")`), which
says nothing about the ingest's version behind the CSV files; the kinds
and messages R1 and R2 read are the same across 2.2 to 2.4.

Tests: 53 checks in `scripts/test_fixer_rewrite.py` (36 in week 3),
locate's 75 (its footer check reads the new footer) and the bundle's 50
unchanged, on Python 3.13 here with libcst 1.9.0 and griffe 2.4.1.

### 38.16 Week 5's sample: the ten downstream packages. The rule, fixed before the count (26 Oct)

Week 4's commit is 08bf6db (26 Oct, R2). R1 and R2 are in, so §38.6's
second number is next: the fixer's precision on real downstream code,
read by hand, on a sample named here before any run. The sample is
chosen by `scripts/eval_sample.py` from two files, with the rule below
written before the script ran on the real data [26 Oct, corrected: the
rule and the script were written and delivered together; the run came
first, its output sent at 10:48, and the push, ff3effc "wip", at 10:53,
with this section as it then stood]. The script downloads nothing;
the run itself is week 5's.

**The sources.** `data/usage_pairs.csv`, the usage scan's record of
(scanning package, symbol it uses) for the 1,500 most-downloaded
packages, latest releases as of the September scan, self-use excluded
(`ml/ingest/run_usage.py`; the file is on the Mac, as every CSV under
data/ is); and `fixer/data/breakrank.sqlite`, the committed bundle,
for the rows and their paths.

**A rewritable function** is one the bundle holds a row on of a kind
the two rules act on: R1's, a parameter moved (PARAMETER_MOVED) or made
keyword-only (PARAMETER_CHANGED_KIND whose message ends "-> keyword-
only"); R2's, a default changed from a plain literal (PARAMETER_CHANGED_
DEFAULT whose old value is plain and not spelling-only, by
fixer/rewrite.py's `plain` and `cosmetic`) or a parameter made required
(PARAMETER_CHANGED_REQUIRED). A function counts once however many rows
or upgrades carry it. A function the fixer would withhold on (a removal
beside the moved parameter, `connect` in the fixture) still counts: the
evaluation reads withheld lines as well as rewrites (§38.6). On the
bundle: 8,487 rows of the four kinds on 1,331 functions, before the
plain-literal and spelling tests, which the script applies.

**A scanning package uses a function** when one of its pairs names the
function's defining path or an export path (the label's matching, §24),
or, for a constructor, the class's path by either spelling: the scan
records `from redis import Redis` as `redis.Redis`, and locate takes a
`Redis(...)` call to `Redis.__init__`'s rows (§38.13). What the scan
cannot record, a method called on an instance (`r.set(...)`), is not
counted, so the sample leans to constructors, module-level functions
and class attributes written in full; it is the convenience sample
§38.6 calls it, biased to large consumers, and the report says so. [26
Oct, from the review: a pair names a path, not a call. The scan records
a path for any mention, so a class imported as a base or an annotation
counts here as its constructor; the count is an upper bound on the call
sites the fixer will meet.] A pair whose scanner is the changed package
itself, by PEP 503 name, is dropped (the scan excludes self-use
already; the script checks again).

**The ranking** is by the number of distinct rewritable functions a
package uses, ties by name. The first TEN are the sample [amended 26
Oct, below: one entry per source repository]. The next
FIVE are reserves, taken in order only when a sample package's latest
release cannot be downloaded as source, or the old version of the
changed package it uses cannot be installed from a wheel; each
substitution is recorded here with its reason. The script prints the
top 25 with each package's count of functions, of changed packages and
of upgrades; the ten's detail (each changed package with its upgrades
and up to eight function names, marked R1, R2 or both); and the pairs
file's row count and sha256. That output goes into this section, as
printed, before the fixer touches any of the ten; the evaluation's
venvs and the fixer's runs follow in week 5.

**Not decided here, on purpose:** which upgrade the fixer runs for when
a sample package uses rewritable functions from several changed
packages or several of one package's releases. §38.6 says "the upgrade
that produced the change"; where a package meets more than one, every
such upgrade is run and counted, since the unit the evaluation counts
is a proposed rewrite read by hand, and the counts are reported per
upgrade with the totals. Said before the list exists, so the list does
not decide it.

Tested by `scripts/test_eval_sample.py`, 15 checks on the fixture's
forty-five rows and twenty-one hand-written pairs [26 Oct, later: 30
checks and twenty-six pairs after the amendment and the review, below],
the expected ranking written first: fourteen rewritable functions in the fixture (a
parameter added as required alone, a removed parameter, the constants,
the removed objects and the class rows are not); the class path reaches
the constructor; self-use dropped; a package that uses nothing
rewritable absent; ties by name, with a short name listed first in the
file and ranked by name (`aa` among `appa`, `appd`, `appe`); the sample
and the reserves marked; the detail's lines; the csv; a missing pairs
file refused with where it comes from. Ten guards broken on purpose
(self-use kept, the class path dropped, a spelling-only or non-plain
default counted, a kind change to positional-only counted, ties not by
name, the reserves unmarked, export paths ignored, a now-required row
not counted, functions counted per row): all ten caught, the last by
the run failing before a check could print; the tie guard survived the
first fixture (every tied name had the same length) until the short
name was added.

**26 Oct, the count: the first run, as printed from the Mac.** The
test first, 15 ok. Then the script on the real files; the whole output,
unedited:

```
data/usage_pairs.csv: 85,561 pairs, sha256 1f1535089b8a; fixer/data/breakrank.sqlite: 1,071 rewritable function(s) in 120 package(s)
339 scanning package(s) use at least one; 880 (package, function) uses in all

rank  functions  packages  upgrades  scanning package
   1         16         3         6  imbalanced-learn  <- sample
   2         14         6        13  litellm  <- sample
   3         14         7        12  mlflow  <- sample
   4         14         7        12  mlflow-skinny  <- sample
   5         13         8        13  prefect  <- sample
   6         13         3         5  statsmodels  <- sample
   7         13         5         6  wandb  <- sample
   8         12         2         2  dask  <- sample
   9         12         9        15  langchain-community  <- sample
  10         12         6        12  sentry-sdk  <- sample
  11         12         2         2  snowflake-snowpark-python  <- reserve
  12         10         1         5  apache-airflow-providers-cncf-kubernetes  <- reserve
  13         10         5        10  ddtrace  <- reserve
  14         10         7        15  google-adk  <- reserve
  15         10         1         2  grpclib  <- reserve
  16         10         5         6  scikit-learn
  17         10         3         6  shap
  18          9         5         8  fastmcp
  19          9         2         2  geopandas
  20          9         8        11  logfire
  21          9         8        15  sglang
  22          9         2         5  skops
  23          8         4         7  fastmcp-slim
  24          8         7         8  google-cloud-aiplatform
  25          8         1         2  gunicorn

the sample, the 10 with the most rewritable functions (ties by name):

   1. imbalanced-learn: 16 function(s)
      joblib: 1 function(s) in 1 upgrade(s): 1.4.2 -> 1.5.0
          joblib.memory.Memory.__init__   [R1]
      pandas: 1 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas.core.reshape.concat.concat   [R2]
      scikit-learn: 14 function(s) in 4 upgrade(s): 1.5.2 -> 1.6.0, 1.6.1 -> 1.7.0, 1.7.2 -> 1.8.0, 1.8.0 -> 1.9.0
          sklearn.compose._column_transformer.ColumnTransformer.__init__   [R2]
          sklearn.compose._column_transformer.make_column_transformer   [R2]
          sklearn.ensemble._bagging.BaggingClassifier.__init__   [R2]
          sklearn.ensemble._gb.GradientBoostingClassifier.__init__   [R2]
          sklearn.ensemble._hist_gradient_boosting.gradient_boosting.HistGradientBoostingClassifier.__init__   [R2]
          sklearn.ensemble._weight_boosting.AdaBoostClassifier.__init__   [R2]
          sklearn.linear_model._logistic.LogisticRegression.__init__   [R2]
          sklearn.metrics._classification.brier_score_loss   [R2]
          ... and 6 more

   2. litellm: 14 function(s)
      httpx: 2 function(s) in 1 upgrade(s): 0.27.2 -> 0.28.0
          httpx._transports.default.AsyncHTTPTransport.__init__   [R1]
          httpx._transports.default.HTTPTransport.__init__   [R1]
      mcp: 3 function(s) in 3 upgrade(s): 1.29.1 -> 1.30.0, 1.30.0 -> 2.0.0, 2.1.1 -> 2.2.0
          mcp.client.sse.sse_client   [R2]
          mcp.server.lowlevel.server.Server.__init__   [R1+R2]
          mcp.server.streamable_http_manager.StreamableHTTPSessionManager.__init__   [R2]
      pydantic-settings: 1 function(s) in 2 upgrade(s): 2.12.0 -> 2.13.0, 2.14.2 -> 2.15.0
          pydantic_settings.main.BaseSettings.__init__   [R1]
      redis: 6 function(s) in 5 upgrade(s): 7.2.1 -> 7.2.2, 7.3.0 -> 7.3.1, 7.3.1 -> 7.4.0, 7.4.0 -> 7.4.1, 7.4.1 -> 8.0.0
          redis.asyncio.client.Redis.__init__   [R2]
          redis.asyncio.cluster.RedisCluster.__init__   [R1+R2]
          redis.asyncio.connection.Connection.__init__   [R2]
          redis.client.Redis.__init__   [R1+R2]
          redis.cluster.RedisCluster.__init__   [R2]
          redis.connection.Connection.__init__   [R2]
      typing-extensions: 1 function(s) in 1 upgrade(s): 4.12.2 -> 4.13.0
          typing_extensions.TypedDict   [R2]
      uvicorn: 1 function(s) in 1 upgrade(s): 0.52.4 -> 0.53.0
          uvicorn.config.Config.__init__   [R1]

   3. mlflow: 14 function(s)
      click: 2 function(s) in 1 upgrade(s): 8.2.1 -> 8.3.0
          click.core.Option.__init__   [R2]
          click.core.Parameter.__init__   [R2]
      kubernetes: 1 function(s) in 1 upgrade(s): 31.0.0 -> 32.0.0
          kubernetes.client.models.v1_delete_options.V1DeleteOptions.__init__   [R1]
      litellm: 2 function(s) in 1 upgrade(s): 1.98.0 -> 1.99.0
          litellm.main.acompletion   [R1]
          litellm.main.completion   [R1]
      pandas: 3 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas.core.reshape.concat.concat   [R2]
          pandas.core.tools.datetimes.to_datetime   [R1]
          pandas.io.parquet.read_parquet   [R1]
      pyyaml: 1 function(s) in 1 upgrade(s): 5.4.1 -> 6.0
          yaml.load   [R2]
      redis: 1 function(s) in 4 upgrade(s): 7.2.1 -> 7.2.2, 7.3.0 -> 7.3.1, 7.4.0 -> 7.4.1, 7.4.1 -> 8.0.0
          redis.client.Redis.__init__   [R1+R2]
      scikit-learn: 4 function(s) in 3 upgrade(s): 1.6.1 -> 1.7.0, 1.7.2 -> 1.8.0, 1.8.0 -> 1.9.0
          sklearn.metrics._classification.log_loss   [R1]
          sklearn.metrics._plot.precision_recall_curve.PrecisionRecallDisplay.__init__   [R2]
          sklearn.metrics._plot.roc_curve.RocCurveDisplay.__init__   [R2]
          sklearn.metrics._ranking.precision_recall_curve   [R2]

   4. mlflow-skinny: 14 function(s)
      click: 2 function(s) in 1 upgrade(s): 8.2.1 -> 8.3.0
          click.core.Option.__init__   [R2]
          click.core.Parameter.__init__   [R2]
      kubernetes: 1 function(s) in 1 upgrade(s): 31.0.0 -> 32.0.0
          kubernetes.client.models.v1_delete_options.V1DeleteOptions.__init__   [R1]
      litellm: 2 function(s) in 1 upgrade(s): 1.98.0 -> 1.99.0
          litellm.main.acompletion   [R1]
          litellm.main.completion   [R1]
      pandas: 3 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas.core.reshape.concat.concat   [R2]
          pandas.core.tools.datetimes.to_datetime   [R1]
          pandas.io.parquet.read_parquet   [R1]
      pyyaml: 1 function(s) in 1 upgrade(s): 5.4.1 -> 6.0
          yaml.load   [R2]
      redis: 1 function(s) in 4 upgrade(s): 7.2.1 -> 7.2.2, 7.3.0 -> 7.3.1, 7.4.0 -> 7.4.1, 7.4.1 -> 8.0.0
          redis.client.Redis.__init__   [R1+R2]
      scikit-learn: 4 function(s) in 3 upgrade(s): 1.6.1 -> 1.7.0, 1.7.2 -> 1.8.0, 1.8.0 -> 1.9.0
          sklearn.metrics._classification.log_loss   [R1]
          sklearn.metrics._plot.precision_recall_curve.PrecisionRecallDisplay.__init__   [R2]
          sklearn.metrics._plot.roc_curve.RocCurveDisplay.__init__   [R2]
          sklearn.metrics._ranking.precision_recall_curve   [R2]

   5. prefect: 13 function(s)
      asyncpg: 1 function(s) in 1 upgrade(s): 0.29.0 -> 0.30.0
          asyncpg.connection.connect   [R2]
      httpcore: 2 function(s) in 1 upgrade(s): 1.0.6 -> 1.0.7
          httpcore._async.connection_pool.AsyncConnectionPool.__init__   [R1]
          httpcore._sync.connection_pool.ConnectionPool.__init__   [R1]
      httpx: 2 function(s) in 1 upgrade(s): 0.27.2 -> 0.28.0
          httpx._transports.default.AsyncHTTPTransport.__init__   [R1]
          httpx._transports.default.HTTPTransport.__init__   [R1]
      pydantic-settings: 3 function(s) in 3 upgrade(s): 2.12.0 -> 2.13.0, 2.13.1 -> 2.14.0, 2.14.2 -> 2.15.0
          pydantic_settings.main.BaseSettings.__init__   [R1]
          pydantic_settings.sources.providers.dotenv.DotEnvSettingsSource.__init__   [R1]
          pydantic_settings.sources.providers.env.EnvSettingsSource.__init__   [R1]
      redis: 2 function(s) in 4 upgrade(s): 7.2.1 -> 7.2.2, 7.3.0 -> 7.3.1, 7.4.0 -> 7.4.1, 7.4.1 -> 8.0.0
          redis.asyncio.client.Redis.__init__   [R2]
          redis.client.Redis.__init__   [R1+R2]
      typing-extensions: 1 function(s) in 1 upgrade(s): 4.12.2 -> 4.13.0
          typing_extensions.TypedDict   [R2]
      uvicorn: 1 function(s) in 1 upgrade(s): 0.52.4 -> 0.53.0
          uvicorn.config.Config.__init__   [R1]
      websockets: 1 function(s) in 1 upgrade(s): 17.0 -> 17.0.1
          websockets.asyncio.server.Server.__init__   [R1]

   6. statsmodels: 13 function(s)
      pandas: 5 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas._testing.asserters.assert_index_equal   [R2]
          pandas.core.arrays.categorical.Categorical.__init__   [R1]
          pandas.core.reshape.concat.concat   [R2]
          pandas.core.tools.datetimes.to_datetime   [R1]
          pandas.io.parsers.readers.read_table   [R2]
      scikit-learn: 1 function(s) in 1 upgrade(s): 1.7.2 -> 1.8.0
          sklearn.linear_model._logistic.LogisticRegression.__init__   [R2]
      scipy: 7 function(s) in 3 upgrade(s): 1.15.3 -> 1.16.0, 1.16.3 -> 1.17.0, 1.17.1 -> 1.18.0
          scipy.io.matlab._mio.loadmat   [R2]
          scipy.linalg._decomp_qr.qr   [R2]
          scipy.linalg.lapack.get_lapack_funcs   [R2]
          scipy.optimize._minpack_py.fsolve   [R2]
          scipy.sparse._construct.diags   [R2]
          scipy.sparse._construct.diags_array   [R2]
          scipy.stats._stats_py.linregress   [R2]

   7. wandb: 13 function(s)
      click: 2 function(s) in 1 upgrade(s): 8.2.1 -> 8.3.0
          click.core.Option.__init__   [R2]
          click.core.Parameter.__init__   [R2]
      pandas: 1 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas.core.reshape.concat.concat   [R2]
      scikit-learn: 2 function(s) in 2 upgrade(s): 1.5.2 -> 1.6.0, 1.7.2 -> 1.8.0
          sklearn.calibration.CalibratedClassifierCV.__init__   [R2]
          sklearn.linear_model._logistic.LogisticRegression.__init__   [R2]
      typing-extensions: 1 function(s) in 1 upgrade(s): 4.12.2 -> 4.13.0
          typing_extensions.TypedDict   [R2]
      watchdog: 7 function(s) in 1 upgrade(s): 4.0.2 -> 5.0.0
          watchdog.observers.fsevents.FSEventsObserver.__init__   [R1]
          watchdog.observers.inotify.InotifyObserver.__init__   [R1]
          watchdog.observers.kqueue.KqueueObserver.__init__   [R1]
          watchdog.observers.polling.PollingObserver.__init__   [R1]
          watchdog.observers.read_directory_changes.WindowsApiObserver.__init__   [R1]
          watchdog.tricks.AutoRestartTrick.__init__   [R1]
          watchdog.tricks.ShellCommandTrick.__init__   [R1+R2]

   8. dask: 12 function(s)
      pandas: 11 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas._testing.asserters.assert_index_equal   [R2]
          pandas.core.arrays.categorical.Categorical.__init__   [R1]
          pandas.core.arrays.period.PeriodArray.__init__   [R1]
          pandas.core.groupby.groupby.GroupBy.__init__   [R1]
          pandas.core.groupby.grouper.Grouper.__init__   [R1]
          pandas.core.resample.Resampler.__init__   [R2]
          pandas.core.reshape.concat.concat   [R2]
          pandas.core.reshape.merge.merge   [R2]
          ... and 3 more
      pyarrow: 1 function(s) in 1 upgrade(s): 24.0.0 -> 25.0.0
          pyarrow.parquet.core.ParquetFile.__init__   [R2]

   9. langchain-community: 12 function(s)
      datasets: 1 function(s) in 1 upgrade(s): 4.8.4 -> 4.8.5
          datasets.download.download_manager.DownloadManager.__init__   [R2]
      httpx-sse: 2 function(s) in 1 upgrade(s): 0.1.0 -> 0.2.0
          httpx_sse._api.aconnect_sse   [R1]
          httpx_sse._api.connect_sse   [R1]
      networkx: 1 function(s) in 2 upgrade(s): 3.3 -> 3.4, 3.5 -> 3.6
          networkx.readwrite.json_graph.node_link.node_link_data   [R2]
      pandas: 1 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas.core.reshape.concat.concat   [R2]
      protobuf: 1 function(s) in 1 upgrade(s): 6.33.6 -> 7.34.0
          google.protobuf.json_format.MessageToJson   [R1]
      pydantic-settings: 1 function(s) in 2 upgrade(s): 2.12.0 -> 2.13.0, 2.14.2 -> 2.15.0
          pydantic_settings.main.BaseSettings.__init__   [R1]
      redis: 3 function(s) in 4 upgrade(s): 7.2.1 -> 7.2.2, 7.3.0 -> 7.3.1, 7.4.0 -> 7.4.1, 7.4.1 -> 8.0.0
          redis.asyncio.client.Redis.__init__   [R2]
          redis.client.Redis.__init__   [R1+R2]
          redis.cluster.RedisCluster.__init__   [R2]
      tqdm: 1 function(s) in 2 upgrade(s): 4.67.3 -> 4.68.0, 4.68.1 -> 4.68.2
          tqdm.std.tqdm.__init__   [R2]
      typing-extensions: 1 function(s) in 1 upgrade(s): 4.12.2 -> 4.13.0
          typing_extensions.TypedDict   [R2]

  10. sentry-sdk: 12 function(s)
      asyncpg: 1 function(s) in 1 upgrade(s): 0.29.0 -> 0.30.0
          asyncpg.connection.connect   [R2]
      httpcore: 2 function(s) in 1 upgrade(s): 1.0.6 -> 1.0.7
          httpcore._async.connection_pool.AsyncConnectionPool.__init__   [R1]
          httpcore._sync.connection_pool.ConnectionPool.__init__   [R1]
      litellm: 2 function(s) in 1 upgrade(s): 1.98.0 -> 1.99.0
          litellm.main.acompletion   [R1]
          litellm.main.completion   [R1]
      mcp: 2 function(s) in 3 upgrade(s): 1.29.1 -> 1.30.0, 1.30.0 -> 2.0.0, 2.1.1 -> 2.2.0
          mcp.server.lowlevel.server.Server.__init__   [R1+R2]
          mcp.server.streamable_http_manager.StreamableHTTPSessionManager.__init__   [R2]
      redis: 4 function(s) in 5 upgrade(s): 7.2.1 -> 7.2.2, 7.3.0 -> 7.3.1, 7.3.1 -> 7.4.0, 7.4.0 -> 7.4.1, 7.4.1 -> 8.0.0
          redis.asyncio.cluster.RedisCluster.__init__   [R1+R2]
          redis.client.Redis.__init__   [R1+R2]
          redis.cluster.ClusterPipeline.__init__   [R2]
          redis.cluster.RedisCluster.__init__   [R2]
      typing-extensions: 1 function(s) in 1 upgrade(s): 4.12.2 -> 4.13.0
          typing_extensions.TypedDict   [R2]

data/eval_sample.csv: 339 row(s) written
```

**The correction, 26 Oct, after the ranking and before any fixer run:
one entry per source repository.** Rank 4, mlflow-skinny, lists the
same fourteen functions as rank 3, mlflow, changed package for changed
package. PyPI's project_urls name one repository for both,
github.com/mlflow/mlflow, both at 3.17.2 on 26 Oct, and skinny's own
description calls it "a lightweight MLflow package without SQL storage,
server, UI, or data science dependencies": one source tree under two
names. The same pair sits at ranks 18 and 23: fastmcp and fastmcp-slim,
github.com/PrefectHQ/fastmcp, both 4.1.3, "The dependency-slim FastMCP
package." The rule above did not foresee a repository shipping twice;
taken as written it would put the same call sites in the sample twice
and count nine codebases as ten. Amended, before the fixer has run on
any package: ONE ENTRY PER SOURCE REPOSITORY. A second distribution is
named in the script's `SAME_SOURCE` table with the evidence (the
repository PyPI names, the version), marked in the table as "same source
as mlflow, skipped", and the positions close up over it, so the sample
is still ten and the reserves five. The data must agree with the table
or the run stops and writes nothing: a second distribution can only use
what the first does (its functions a subset of the first's), and the
first must be ranked [amended after the review, below: when the first
is not ranked, the second stands, with a note]. The change is to the
sample's validity, not to
any result, since there is none yet; the first run's output stays above
as printed, and the amended run's follows below. Said before the
re-run, from the table above: the sample becomes imbalanced-learn,
litellm, mlflow, prefect, statsmodels, wandb, dask, langchain-community,
sentry-sdk and snowflake-snowpark-python (ranks 1 to 3 and 5 to 11); the
reserves apache-airflow-providers-cncf-kubernetes, ddtrace, google-adk,
grpclib and scikit-learn (ranks 12 to 16); fastmcp-slim at 23 is marked
and skipped though neither it nor fastmcp is in the fifteen. Nine of
the ten are the first run's, with the detail printed above; the one new
entry, snowflake-snowpark-python with 12 functions in 2 changed
packages and 2 upgrades, gets its detail from the re-run.

The test grew first to 19 checks, the expectations written before
the code: a hand-written second distribution of appb (appb-slim, two of
appb's five functions, spelled AppB_Slim in the test's table so that
PEP 503 matching is exercised) is marked and skipped; with three
reserves the positions close up (appe the third reserve, appf nothing);
a table the data contradicts is refused with the functions named (appg
listed as appb's second distribution: it uses Client.from_url and
Client.parse, which appb does not); with --top 5 the fifth sampled is
appd at rank 6, the skipped row inside the sample's span; the csv
carries a role column; the command line exits 2 on a wrong table and
writes no csv. Twelve guards broken on purpose on the new code: 10
caught by a check, 2 stopped the run, 0 survived; the first pass had one
survivor, the detail numbered by rank, because no skipped row fell
inside the fixture's sample span with --top 3, and the --top 5 check was
added for it. One harness correction on record: the harness rewrote the
source in place and restored it within the same second as a same-size
mutant, and Python's timestamp check then ran one test from the
mutant's cached bytecode; the harness now clears the cache and runs
with -B. Week 4's harness copied the tree per mutant and was not
exposed.

**The independent review (26 Oct), fourteen findings, all taken.**
A fresh reader of the two files, given the rule and not the author's
account, found: (1) the same-source table was checked against the data
but not for its shape, so a name on both sides (a pair both ways, a
self-pair, a chain) skipped a repository silently; now refused. (2) A
first distribution absent from the ranking was refused as "the table is
wrong", the least likely cause: the scan has a 120 s alarm and failures
go to data/usage_failures.csv, and in that case the second distribution
is the repository's only entry; now the second stands, with a note
naming the two causes to check, and the subset refusal names its two
causes too (the scan read the two sdists at different versions; a wrong
table). (3) The header printed twelve hex digits of the digest and
called the row count "pairs", though the scan appends across resumed
runs and duplicates are expected; now the full sha256, the row count
and the distinct count. The first run's record above therefore carries
`sha256 1f1535089b8a` as printed; the re-run carries the whole digest.
(4) "Uses" is an upper bound: the scan records a path for any mention,
so a class imported as a base or an annotation counts as its
constructor, and `typing_extensions.TypedDict [R2]` in five of the
ten's details is almost always `class X(TypedDict)`, which R2 has no
call to pin; the docstring says so and so does the rule above, by this
bracket. (5) A function is identified by its defining path, so one that
moved modules between upgrades counts once per module through the
shared export path; the header now counts the paths that reach more
than one defining path, and the docstring says what identity is. On the
committed bundle the count is 2, one function: sglang's
`BenchArgs.__init__`, defined in `bench_one_batch_server` for 0.5.5.post3
-> 0.5.6 and in `test.bench_one_batch_server_internal` for 0.5.8.post1
-> 0.5.9 and 0.5.9 -> 0.5.10, reached by the first module's paths; it
touches no entry of the fifteen. (6)
Spellings were handled three ways (raw in the ranking, PEP 503 in the
table, the dist-info spelling in the mark); now stripped and normalised
once in the ranking, the first spelling kept for display, the mark in
the first distribution's own spelling. (7) The detail's upgrades were
sorted as text (2.10.0 before 2.8.0); now by `fixer.bundle.version_key`.
(8) The docstring said "to or from a plain literal"; the rule is "from".
(9) With --top above the ranking the header claimed the larger number;
with --show below the last reserve the reserves fell off the table; now
the header counts the sampled and the table runs through the last
reserve. (10) A short row in the pairs file died in `re.sub`; now
refused with its line number, exit 2. (11) A tie at either cut, where
"by name" decides, was not said: in the first run sentry-sdk and
snowflake-snowpark-python tie on 12 at the sample's cut and grpclib and
scikit-learn on 10 at the reserves'; in the amended ranking the
sample's cut falls between 12 and 10 and the reserves' cut ties scikit-
learn with shap on 10; the run now says so under the table. (12) The tie-break guard was pinned by appb-slim's position in
the file, not by aa as the docstring claimed; aa's rows are now last in
the file. (13) Self-use was dropped only for identical spellings; a
case variant (AlphaLib) is now dropped by PEP 503 name. The reviewer's
suggested row, Alpha_Lib, is not alphalib's name under PEP 503 (the
underscore makes alpha-lib), and the first run of the reworked test
failed seven checks through that one fixture row before the spelling
was corrected; the expectations were right. (14) Nothing pinned a
doubled row, a name on both sides, --top beyond the ranking, or the
mark's spelling; now pinned.

After the review: 29 checks, 26 guards broken on purpose (the twelve
re-aimed at the reworked text and fourteen for the findings: the shape
check dropped; the absent first skipped silently; the refusal without
its causes; the mark in the normalised name; upgrades sorted as text;
shared paths unreported; distinct pairs by raw spelling, which survived
until the doubled row was made a case variant, APPF; names unstripped;
scanners grouped by raw spelling; the tie unsaid; the table cut before
the last reserve; the header counting --top; a short row skipped; the
tie read from a skipped row): 24 caught by a check, 2 stopped the run
(main not catching its two errors), 0 survived.

The reviewer re-read the reworked files and confirmed the fourteen
fixed, agreeing on the Alpha_Lib correction, and found four more, all
taken: the amended-rule paragraph above still said "the first must be
ranked" with no pointer to the change (bracketed now); the tie sentence
in (11) named the amended ranking's reserve tie as the first run's
(corrected above: the first run's was grpclib and scikit-learn); the
standing note was printed for a second distribution at any rank and
spelled the first in its normalised form, and it reached only stdout,
so the csv called a standing entry a plain "sample"; now the note
spells the first as the table writes it, says "outside the sample and
the reserves" when that is where the entry falls, and goes into a note
column of the csv beside the role. Three guards for these (the note in
the normalised name; the csv's note column empty; the note the same
inside and outside the fifteen), all caught: 30 checks, 29 guards
broken, 27 caught by a check, 2 stopped the run, 0 survived. The
printed form changes with this: three header lines, "note:" lines and
tie lines under the table, the detail header counting the sampled,
"rank N" on each sampled entry, a note column in the csv.

**The amended run, 26 Oct, as printed from the Mac.** The test first,
30 ok; then the script on the same two files. The ten and the five are
the ones said above before the re-run; the pairs file has no doubled
row (85,561 rows, 85,561 distinct); fastmcp-slim's eight functions are
among fastmcp's nine, so the subset check passed for both pairs; the one
tie at a cut, scikit-learn with shap on 10 at the reserves', is said
under the table. The whole output, unedited:

```
data/usage_pairs.csv: 85,561 row(s), 85,561 distinct pair(s), sha256 1f1535089b8a435aafba4337ac70e08e63a05fad657188305577b503311586fe
fixer/data/breakrank.sqlite: 1,071 rewritable function(s) in 120 package(s); 2 path(s) reach more than one defining path
339 scanning package(s) use at least one; 880 (package, function) uses in all

rank  functions  packages  upgrades  scanning package
   1         16         3         6  imbalanced-learn  <- sample
   2         14         6        13  litellm  <- sample
   3         14         7        12  mlflow  <- sample
   4         14         7        12  mlflow-skinny  <- same source as mlflow, skipped
   5         13         8        13  prefect  <- sample
   6         13         3         5  statsmodels  <- sample
   7         13         5         6  wandb  <- sample
   8         12         2         2  dask  <- sample
   9         12         9        15  langchain-community  <- sample
  10         12         6        12  sentry-sdk  <- sample
  11         12         2         2  snowflake-snowpark-python  <- sample
  12         10         1         5  apache-airflow-providers-cncf-kubernetes  <- reserve
  13         10         5        10  ddtrace  <- reserve
  14         10         7        15  google-adk  <- reserve
  15         10         1         2  grpclib  <- reserve
  16         10         5         6  scikit-learn  <- reserve
  17         10         3         6  shap
  18          9         5         8  fastmcp
  19          9         2         2  geopandas
  20          9         8        11  logfire
  21          9         8        15  sglang
  22          9         2         5  skops
  23          8         4         7  fastmcp-slim  <- same source as fastmcp, skipped
  24          8         7         8  google-cloud-aiplatform
  25          8         1         2  gunicorn
the last reserve, scikit-learn, ties on 10 with shap, the first left out: by name

the sample, the 10 with the most rewritable functions (ties by name; one entry per repository):

   1. imbalanced-learn, rank 1: 16 function(s)
      joblib: 1 function(s) in 1 upgrade(s): 1.4.2 -> 1.5.0
          joblib.memory.Memory.__init__   [R1]
      pandas: 1 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas.core.reshape.concat.concat   [R2]
      scikit-learn: 14 function(s) in 4 upgrade(s): 1.5.2 -> 1.6.0, 1.6.1 -> 1.7.0, 1.7.2 -> 1.8.0, 1.8.0 -> 1.9.0
          sklearn.compose._column_transformer.ColumnTransformer.__init__   [R2]
          sklearn.compose._column_transformer.make_column_transformer   [R2]
          sklearn.ensemble._bagging.BaggingClassifier.__init__   [R2]
          sklearn.ensemble._gb.GradientBoostingClassifier.__init__   [R2]
          sklearn.ensemble._hist_gradient_boosting.gradient_boosting.HistGradientBoostingClassifier.__init__   [R2]
          sklearn.ensemble._weight_boosting.AdaBoostClassifier.__init__   [R2]
          sklearn.linear_model._logistic.LogisticRegression.__init__   [R2]
          sklearn.metrics._classification.brier_score_loss   [R2]
          ... and 6 more

   2. litellm, rank 2: 14 function(s)
      httpx: 2 function(s) in 1 upgrade(s): 0.27.2 -> 0.28.0
          httpx._transports.default.AsyncHTTPTransport.__init__   [R1]
          httpx._transports.default.HTTPTransport.__init__   [R1]
      mcp: 3 function(s) in 3 upgrade(s): 1.29.1 -> 1.30.0, 1.30.0 -> 2.0.0, 2.1.1 -> 2.2.0
          mcp.client.sse.sse_client   [R2]
          mcp.server.lowlevel.server.Server.__init__   [R1+R2]
          mcp.server.streamable_http_manager.StreamableHTTPSessionManager.__init__   [R2]
      pydantic-settings: 1 function(s) in 2 upgrade(s): 2.12.0 -> 2.13.0, 2.14.2 -> 2.15.0
          pydantic_settings.main.BaseSettings.__init__   [R1]
      redis: 6 function(s) in 5 upgrade(s): 7.2.1 -> 7.2.2, 7.3.0 -> 7.3.1, 7.3.1 -> 7.4.0, 7.4.0 -> 7.4.1, 7.4.1 -> 8.0.0
          redis.asyncio.client.Redis.__init__   [R2]
          redis.asyncio.cluster.RedisCluster.__init__   [R1+R2]
          redis.asyncio.connection.Connection.__init__   [R2]
          redis.client.Redis.__init__   [R1+R2]
          redis.cluster.RedisCluster.__init__   [R2]
          redis.connection.Connection.__init__   [R2]
      typing-extensions: 1 function(s) in 1 upgrade(s): 4.12.2 -> 4.13.0
          typing_extensions.TypedDict   [R2]
      uvicorn: 1 function(s) in 1 upgrade(s): 0.52.4 -> 0.53.0
          uvicorn.config.Config.__init__   [R1]

   3. mlflow, rank 3: 14 function(s)
      click: 2 function(s) in 1 upgrade(s): 8.2.1 -> 8.3.0
          click.core.Option.__init__   [R2]
          click.core.Parameter.__init__   [R2]
      kubernetes: 1 function(s) in 1 upgrade(s): 31.0.0 -> 32.0.0
          kubernetes.client.models.v1_delete_options.V1DeleteOptions.__init__   [R1]
      litellm: 2 function(s) in 1 upgrade(s): 1.98.0 -> 1.99.0
          litellm.main.acompletion   [R1]
          litellm.main.completion   [R1]
      pandas: 3 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas.core.reshape.concat.concat   [R2]
          pandas.core.tools.datetimes.to_datetime   [R1]
          pandas.io.parquet.read_parquet   [R1]
      pyyaml: 1 function(s) in 1 upgrade(s): 5.4.1 -> 6.0
          yaml.load   [R2]
      redis: 1 function(s) in 4 upgrade(s): 7.2.1 -> 7.2.2, 7.3.0 -> 7.3.1, 7.4.0 -> 7.4.1, 7.4.1 -> 8.0.0
          redis.client.Redis.__init__   [R1+R2]
      scikit-learn: 4 function(s) in 3 upgrade(s): 1.6.1 -> 1.7.0, 1.7.2 -> 1.8.0, 1.8.0 -> 1.9.0
          sklearn.metrics._classification.log_loss   [R1]
          sklearn.metrics._plot.precision_recall_curve.PrecisionRecallDisplay.__init__   [R2]
          sklearn.metrics._plot.roc_curve.RocCurveDisplay.__init__   [R2]
          sklearn.metrics._ranking.precision_recall_curve   [R2]

   4. prefect, rank 5: 13 function(s)
      asyncpg: 1 function(s) in 1 upgrade(s): 0.29.0 -> 0.30.0
          asyncpg.connection.connect   [R2]
      httpcore: 2 function(s) in 1 upgrade(s): 1.0.6 -> 1.0.7
          httpcore._async.connection_pool.AsyncConnectionPool.__init__   [R1]
          httpcore._sync.connection_pool.ConnectionPool.__init__   [R1]
      httpx: 2 function(s) in 1 upgrade(s): 0.27.2 -> 0.28.0
          httpx._transports.default.AsyncHTTPTransport.__init__   [R1]
          httpx._transports.default.HTTPTransport.__init__   [R1]
      pydantic-settings: 3 function(s) in 3 upgrade(s): 2.12.0 -> 2.13.0, 2.13.1 -> 2.14.0, 2.14.2 -> 2.15.0
          pydantic_settings.main.BaseSettings.__init__   [R1]
          pydantic_settings.sources.providers.dotenv.DotEnvSettingsSource.__init__   [R1]
          pydantic_settings.sources.providers.env.EnvSettingsSource.__init__   [R1]
      redis: 2 function(s) in 4 upgrade(s): 7.2.1 -> 7.2.2, 7.3.0 -> 7.3.1, 7.4.0 -> 7.4.1, 7.4.1 -> 8.0.0
          redis.asyncio.client.Redis.__init__   [R2]
          redis.client.Redis.__init__   [R1+R2]
      typing-extensions: 1 function(s) in 1 upgrade(s): 4.12.2 -> 4.13.0
          typing_extensions.TypedDict   [R2]
      uvicorn: 1 function(s) in 1 upgrade(s): 0.52.4 -> 0.53.0
          uvicorn.config.Config.__init__   [R1]
      websockets: 1 function(s) in 1 upgrade(s): 17.0 -> 17.0.1
          websockets.asyncio.server.Server.__init__   [R1]

   5. statsmodels, rank 6: 13 function(s)
      pandas: 5 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas._testing.asserters.assert_index_equal   [R2]
          pandas.core.arrays.categorical.Categorical.__init__   [R1]
          pandas.core.reshape.concat.concat   [R2]
          pandas.core.tools.datetimes.to_datetime   [R1]
          pandas.io.parsers.readers.read_table   [R2]
      scikit-learn: 1 function(s) in 1 upgrade(s): 1.7.2 -> 1.8.0
          sklearn.linear_model._logistic.LogisticRegression.__init__   [R2]
      scipy: 7 function(s) in 3 upgrade(s): 1.15.3 -> 1.16.0, 1.16.3 -> 1.17.0, 1.17.1 -> 1.18.0
          scipy.io.matlab._mio.loadmat   [R2]
          scipy.linalg._decomp_qr.qr   [R2]
          scipy.linalg.lapack.get_lapack_funcs   [R2]
          scipy.optimize._minpack_py.fsolve   [R2]
          scipy.sparse._construct.diags   [R2]
          scipy.sparse._construct.diags_array   [R2]
          scipy.stats._stats_py.linregress   [R2]

   6. wandb, rank 7: 13 function(s)
      click: 2 function(s) in 1 upgrade(s): 8.2.1 -> 8.3.0
          click.core.Option.__init__   [R2]
          click.core.Parameter.__init__   [R2]
      pandas: 1 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas.core.reshape.concat.concat   [R2]
      scikit-learn: 2 function(s) in 2 upgrade(s): 1.5.2 -> 1.6.0, 1.7.2 -> 1.8.0
          sklearn.calibration.CalibratedClassifierCV.__init__   [R2]
          sklearn.linear_model._logistic.LogisticRegression.__init__   [R2]
      typing-extensions: 1 function(s) in 1 upgrade(s): 4.12.2 -> 4.13.0
          typing_extensions.TypedDict   [R2]
      watchdog: 7 function(s) in 1 upgrade(s): 4.0.2 -> 5.0.0
          watchdog.observers.fsevents.FSEventsObserver.__init__   [R1]
          watchdog.observers.inotify.InotifyObserver.__init__   [R1]
          watchdog.observers.kqueue.KqueueObserver.__init__   [R1]
          watchdog.observers.polling.PollingObserver.__init__   [R1]
          watchdog.observers.read_directory_changes.WindowsApiObserver.__init__   [R1]
          watchdog.tricks.AutoRestartTrick.__init__   [R1]
          watchdog.tricks.ShellCommandTrick.__init__   [R1+R2]

   7. dask, rank 8: 12 function(s)
      pandas: 11 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas._testing.asserters.assert_index_equal   [R2]
          pandas.core.arrays.categorical.Categorical.__init__   [R1]
          pandas.core.arrays.period.PeriodArray.__init__   [R1]
          pandas.core.groupby.groupby.GroupBy.__init__   [R1]
          pandas.core.groupby.grouper.Grouper.__init__   [R1]
          pandas.core.resample.Resampler.__init__   [R2]
          pandas.core.reshape.concat.concat   [R2]
          pandas.core.reshape.merge.merge   [R2]
          ... and 3 more
      pyarrow: 1 function(s) in 1 upgrade(s): 24.0.0 -> 25.0.0
          pyarrow.parquet.core.ParquetFile.__init__   [R2]

   8. langchain-community, rank 9: 12 function(s)
      datasets: 1 function(s) in 1 upgrade(s): 4.8.4 -> 4.8.5
          datasets.download.download_manager.DownloadManager.__init__   [R2]
      httpx-sse: 2 function(s) in 1 upgrade(s): 0.1.0 -> 0.2.0
          httpx_sse._api.aconnect_sse   [R1]
          httpx_sse._api.connect_sse   [R1]
      networkx: 1 function(s) in 2 upgrade(s): 3.3 -> 3.4, 3.5 -> 3.6
          networkx.readwrite.json_graph.node_link.node_link_data   [R2]
      pandas: 1 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas.core.reshape.concat.concat   [R2]
      protobuf: 1 function(s) in 1 upgrade(s): 6.33.6 -> 7.34.0
          google.protobuf.json_format.MessageToJson   [R1]
      pydantic-settings: 1 function(s) in 2 upgrade(s): 2.12.0 -> 2.13.0, 2.14.2 -> 2.15.0
          pydantic_settings.main.BaseSettings.__init__   [R1]
      redis: 3 function(s) in 4 upgrade(s): 7.2.1 -> 7.2.2, 7.3.0 -> 7.3.1, 7.4.0 -> 7.4.1, 7.4.1 -> 8.0.0
          redis.asyncio.client.Redis.__init__   [R2]
          redis.client.Redis.__init__   [R1+R2]
          redis.cluster.RedisCluster.__init__   [R2]
      tqdm: 1 function(s) in 2 upgrade(s): 4.67.3 -> 4.68.0, 4.68.1 -> 4.68.2
          tqdm.std.tqdm.__init__   [R2]
      typing-extensions: 1 function(s) in 1 upgrade(s): 4.12.2 -> 4.13.0
          typing_extensions.TypedDict   [R2]

   9. sentry-sdk, rank 10: 12 function(s)
      asyncpg: 1 function(s) in 1 upgrade(s): 0.29.0 -> 0.30.0
          asyncpg.connection.connect   [R2]
      httpcore: 2 function(s) in 1 upgrade(s): 1.0.6 -> 1.0.7
          httpcore._async.connection_pool.AsyncConnectionPool.__init__   [R1]
          httpcore._sync.connection_pool.ConnectionPool.__init__   [R1]
      litellm: 2 function(s) in 1 upgrade(s): 1.98.0 -> 1.99.0
          litellm.main.acompletion   [R1]
          litellm.main.completion   [R1]
      mcp: 2 function(s) in 3 upgrade(s): 1.29.1 -> 1.30.0, 1.30.0 -> 2.0.0, 2.1.1 -> 2.2.0
          mcp.server.lowlevel.server.Server.__init__   [R1+R2]
          mcp.server.streamable_http_manager.StreamableHTTPSessionManager.__init__   [R2]
      redis: 4 function(s) in 5 upgrade(s): 7.2.1 -> 7.2.2, 7.3.0 -> 7.3.1, 7.3.1 -> 7.4.0, 7.4.0 -> 7.4.1, 7.4.1 -> 8.0.0
          redis.asyncio.cluster.RedisCluster.__init__   [R1+R2]
          redis.client.Redis.__init__   [R1+R2]
          redis.cluster.ClusterPipeline.__init__   [R2]
          redis.cluster.RedisCluster.__init__   [R2]
      typing-extensions: 1 function(s) in 1 upgrade(s): 4.12.2 -> 4.13.0
          typing_extensions.TypedDict   [R2]

  10. snowflake-snowpark-python, rank 11: 12 function(s)
      pandas: 11 function(s) in 1 upgrade(s): 2.3.3 -> 3.0.0
          pandas.core.frame.DataFrame.groupby   [R1]
          pandas.core.frame.DataFrame.transpose   [R2]
          pandas.core.groupby.grouper.Grouper.__init__   [R1]
          pandas.core.resample.Resampler.__init__   [R2]
          pandas.core.resample.TimeGrouper.__init__   [R1]
          pandas.core.reshape.concat.concat   [R2]
          pandas.core.reshape.merge.merge   [R2]
          pandas.core.tools.datetimes.to_datetime   [R1]
          ... and 3 more
      protobuf: 1 function(s) in 1 upgrade(s): 6.33.6 -> 7.34.0
          google.protobuf.text_format.MessageToString   [R1]

data/eval_sample.csv: 339 row(s) written
```

This is the sample. The fixer has not run on any of the ten; week 5's
venvs and runs start from here, each substitution from the reserves, if
one is needed, recorded in this section with its reason.

**Commits.** ff3effc (26 Oct, 10:53, "wip: eval_sample script with
tests, notes") holds the first script, its 15-check test and this
section as first written, and a .gitignore line meant to add `logs/`
that landed on the end of `Thumbs.db`, which had no final newline, so
the file read `Thumbs.dblogs/`; the next commit puts the two on their
own lines. d6dce8c (26 Oct, 14:35) is that commit: the amended script,
the 30-check test, this section through the amended run, and the
.gitignore fix.

### 38.17 The 30 Oct target, done on 28 Oct: a fresh clone, `pipx install`, one run with the network off

The API side's fresh-clone test (§38.10, §38.13): install the tool from a
clone of the public repository with nothing of the development tree on
the path, then run it with the network off, so that the bundle inside
the installed package and the old version read from the project's venv
are all it has. Done on the Mac on 28 Oct, two days before the date,
in a new terminal window with no venv active:

```
cd ~/Projects
git clone --branch ml/db-writer https://github.com/breakrank-dev/BreakRank.git breakrank-fresh
git -C ~/Projects/breakrank-fresh log --oneline -1
pipx install ~/Projects/breakrank-fresh
which breakrank-fix
breakrank-fix --version
networksetup -listallhardwareports | grep -A 1 Wi-Fi
networksetup -setairportpower en0 off
networksetup -getairportpower en0
ping -c 1 pypi.org
cd ~/Projects/redisdemo
breakrank-fix redis --to 8.0.0 --env ~/Projects/redis741
networksetup -setairportpower en0 on
```

What it showed, as printed (pipx 1.17.2):

```
Cloning into 'breakrank-fresh'...
remote: Enumerating objects: 1146, done.
remote: Counting objects: 100% (273/273), done.
remote: Compressing objects: 100% (189/189), done.
remote: Total 1146 (delta 140), reused 181 (delta 77), pack-reused 873 (from 1)
Receiving objects: 100% (1146/1146), 4.60 MiB | 4.26 MiB/s, done.
Resolving deltas: 100% (672/672), done.
d6dce8c (HEAD -> ml/db-writer, origin/ml/db-writer) eval sample: one entry per source repository, the review's eighteen points taken, the first and the amended run recorded in NOTES 38.16; .gitignore: logs/ on its own line
determining package name from '/Users/dev/Projects/breakrank-fresh'...
Using Python 3.14.7 environment at: .
Resolved 1 package in 1.28s
      Built breakrank-fix @ file:///Users/dev/Projects/breakrank-fresh
Prepared 1 package in 789ms
Installed 1 package in 3ms
 + breakrank-fix==0.1.0 (from file:///Users/dev/Projects/breakrank-fresh)
installing breakrank-fix from spec '/Users/dev/Projects/breakrank-fresh'...
Using Python 3.14.7 environment at: .
Resolved 8 packages in 1.30s
      Built breakrank-fix @ file:///Users/dev/Projects/breakrank-fresh
Prepared 8 packages in 760ms
Installed 8 packages in 10ms
 + breakrank-fix==0.1.0 (from file:///Users/dev/Projects/breakrank-fresh)
 + colorama==0.4.6
 + griffe==2.4.1
 + griffecli==2.4.1
 + griffelib==2.4.1
 + libcst==1.9.0
 + packaging==26.3
 + pyyaml==6.0.3
  installed package breakrank-fix 0.1.0, installed using Python 3.14.7
  These apps are now available
    - breakrank-fix
done! ✨ 🌟 ✨
/Users/dev/.local/bin/breakrank-fix
breakrank-fix 0.1.0
Hardware Port: Wi-Fi
Device: en0
Wi-Fi Power (en0): Off
PING pypi.org (151.101.64.223): 56 data bytes

--- pypi.org ping statistics ---
1 packets transmitted, 0 packets received, 100.0% packet loss
redis 7.4.1 -> 8.0.0: 1 release(s) crossed, 134 change(s); bundle built 2026-10-20T17:03:32Z
  8.0.0          compared with the one before it: 134 change(s)

project /Users/dev/Projects/redisdemo: 1 file(s) read, 1 mention the import root(s) redis
  old version redis 7.4.1 read from /Users/dev/Projects/redis741/lib/python3.12/site-packages (import roots: redis): its classes' bases and signatures are known.
  2 line(s) use 49 of the 134 change(s), 2 hit(s): 2 resolved, 0 referenced, 0 unverified.

PART 1  changes your code uses, in the site's order (shortest public path first, then by name):

    1  redis.client.Redis.__init__   used by 2   (2 line(s))
         PARAMETER_CHANGED_DEFAULT (protocol)   2 -> None
         PARAMETER_CHANGED_DEFAULT (retry)   Retry(backoff=ExponentialWithJitterBackoff(base=1, cap=10), retries=3) -> Retry(backoff=ExponentialWithJitterBackoff(base=DEFAULT_RETRY_BASE, cap…
         PARAMETER_CHANGED_DEFAULT (socket_connect_timeout)   None -> DEFAULT_SOCKET_CONNECT_TIMEOUT
         PARAMETER_CHANGED_DEFAULT (socket_keepalive)   None -> True
         PARAMETER_CHANGED_DEFAULT (socket_keepalive_options)   None -> SENTINEL
         PARAMETER_CHANGED_DEFAULT (socket_timeout)   None -> DEFAULT_SOCKET_TIMEOUT
         PARAMETER_MOVED (cache)
         PARAMETER_MOVED (cache_config)
         PARAMETER_MOVED (client_name)
         PARAMETER_MOVED (connection_pool)
         PARAMETER_MOVED (credential_provider)
         PARAMETER_MOVED (decode_responses)
         PARAMETER_MOVED (driver_info)
         PARAMETER_MOVED (encoding)
         PARAMETER_MOVED (encoding_errors)
         PARAMETER_MOVED (event_dispatcher)
         PARAMETER_MOVED (health_check_interval)
         PARAMETER_MOVED (lib_name)
         PARAMETER_MOVED (lib_version)
         PARAMETER_MOVED (maint_notifications_config)
         PARAMETER_MOVED (max_connections)
         PARAMETER_MOVED (oss_cluster_maint_notifications_handler)
         PARAMETER_MOVED (protocol)
         PARAMETER_MOVED (redis_connect_func)
         PARAMETER_MOVED (retry)
         PARAMETER_MOVED (retry_on_error)
         PARAMETER_MOVED (retry_on_timeout)
         PARAMETER_MOVED (single_connection_client)
         PARAMETER_MOVED (socket_keepalive)
         PARAMETER_MOVED (socket_keepalive_options)
         PARAMETER_MOVED (ssl)
         PARAMETER_MOVED (ssl_ca_certs)
         PARAMETER_MOVED (ssl_ca_data)
         PARAMETER_MOVED (ssl_ca_path)
         PARAMETER_MOVED (ssl_cert_reqs)
         PARAMETER_MOVED (ssl_certfile)
         PARAMETER_MOVED (ssl_check_hostname)
         PARAMETER_MOVED (ssl_ciphers)
         PARAMETER_MOVED (ssl_exclude_verify_flags)
         PARAMETER_MOVED (ssl_include_verify_flags)
         PARAMETER_MOVED (ssl_keyfile)
         PARAMETER_MOVED (ssl_min_version)
         PARAMETER_MOVED (ssl_ocsp_context)
         PARAMETER_MOVED (ssl_ocsp_expected_cert)
         PARAMETER_MOVED (ssl_password)
         PARAMETER_MOVED (ssl_validate_ocsp)
         PARAMETER_MOVED (ssl_validate_ocsp_stapled)
         PARAMETER_MOVED (unix_socket_path)
         PARAMETER_MOVED (username)
       app/cache.py:9:5             resolved    call      r = Redis("localhost", 6379, 0, None, 5)
                                    -> rewritten: Redis("localhost", 6379, 0, None, 5, socket_connect_timeout=None, socket_keepalive=None, socket_keepalive_options=None, protocol=2)
                                       R1: the moved parameter(s) are not passed here: cache, cache_config, client_name, connection_pool, credential_provider, decode_responses and 37 more
                                       R2, pin the old default: socket_connect_timeout=None (now DEFAULT_SOCKET_CONNECT_TIMEOUT), socket_keepalive=None (now True), socket_keepalive_options=None (now SENTINEL), protocol=2 (now None); not pinned: retry (old default Retry(backoff=ExponentialWithJitterBackoff(base=1, cap=10), retries=3) is not a plain value; now Retry(backoff=ExponentialWithJitterBackoff(base=DEFAULT_RETRY_BASE, cap…); already passed: socket_timeout; delete an argument to accept its new default
       app/cache.py:16:22           resolved    call      self.plain = Redis("h", connection_pool=pool)
                                    -> rewritten: Redis("h", connection_pool=pool, socket_timeout=None, socket_connect_timeout=None, socket_keepalive=None, socket_keepalive_options=None, protocol=2)
                                       R1: already passed by name: connection_pool
                                       R2, pin the old default: socket_timeout=None (now DEFAULT_SOCKET_TIMEOUT), socket_connect_timeout=None (now DEFAULT_SOCKET_CONNECT_TIMEOUT), socket_keepalive=None (now True), socket_keepalive_options=None (now SENTINEL), protocol=2 (now None); not pinned: retry (old default Retry(backoff=ExponentialWithJitterBackoff(base=1, cap=10), retries=3) is not a plain value; now Retry(backoff=ExponentialWithJitterBackoff(base=DEFAULT_RETRY_BASE, cap…); delete an argument to accept its new default

PART 2  the upgrade's other 85 change(s), ranked, which your code does not name:
       redis.client.Redis.response_callbacks   ATTRIBUTE_CHANGED_VALUE   CaseInsensitiveDict(_RedisCallbacks) -> CaseInsensitiveDict(get_response_callbacks(user_protocol=connection_kwa…   used by 0
       redis.cluster.REDIS_ALLOWED_KEYS   ATTRIBUTE_CHANGED_VALUE   ('connection_class', 'connection_pool', 'connection_pool_class', 'clien… -> ('connection_class', 'connection_pool', 'connection_pool_class', 'clien…   used by 0
       redis.cluster.RedisCluster.__init__ (cluster_error_retry_attempts)   PARAMETER_CHANGED_DEFAULT   3 -> DEFAULT_RETRY_COUNT   used by 0
       redis.cluster.RedisCluster.cluster_response_callbacks   ATTRIBUTE_CHANGED_VALUE   CaseInsensitiveDict(self.__class__.CLUSTER_COMMANDS_RESPONSE_CALLBACKS) -> CaseInsensitiveDict(cluster_response_callbacks)   used by 0
       redis.connection.Connection.__init__ (socket_keepalive)   PARAMETER_CHANGED_DEFAULT   False -> True   used by 0
       redis.connection.Connection.__init__ (socket_keepalive_options)   PARAMETER_CHANGED_DEFAULT   None -> SENTINEL   used by 0
       redis.connection.URL_QUERY_ARGUMENT_PARSERS   ATTRIBUTE_CHANGED_VALUE   {'db': int, 'socket_timeout': float, 'socket_connect_timeout': float, '… -> {'db': int, 'socket_timeout': float, 'socket_connect_timeout': float, '…   used by 1
       redis.connection.UnixDomainSocketConnection.__init__ (socket_timeout)   PARAMETER_CHANGED_DEFAULT   None -> DEFAULT_SOCKET_TIMEOUT   used by 0
       redis.asyncio.client.Redis.__init__ (protocol)   PARAMETER_CHANGED_DEFAULT   2 -> None   used by 0
       redis.asyncio.client.Redis.__init__ (retry)   PARAMETER_CHANGED_DEFAULT   Retry(backoff=ExponentialWithJitterBackoff(base=1, cap=10), retries=3) -> Retry(backoff=ExponentialWithJitterBackoff(base=DEFAULT_RETRY_BASE, cap…   used by 0
       redis.asyncio.client.Redis.__init__ (socket_connect_timeout)   PARAMETER_CHANGED_DEFAULT   None -> DEFAULT_SOCKET_CONNECT_TIMEOUT   used by 0
       redis.asyncio.client.Redis.__init__ (socket_keepalive)   PARAMETER_CHANGED_DEFAULT   None -> True   used by 0
       redis.asyncio.client.Redis.__init__ (socket_keepalive_options)   PARAMETER_CHANGED_DEFAULT   None -> SENTINEL   used by 0
       redis.asyncio.client.Redis.__init__ (socket_timeout)   PARAMETER_CHANGED_DEFAULT   None -> DEFAULT_SOCKET_TIMEOUT   used by 0
       redis.asyncio.client.Redis.response_callbacks   ATTRIBUTE_CHANGED_VALUE   CaseInsensitiveDict(_RedisCallbacks) -> CaseInsensitiveDict(get_response_callbacks(user_protocol=connection_kwa…   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (cluster_error_retry_attempts)   PARAMETER_CHANGED_DEFAULT   3 -> DEFAULT_RETRY_COUNT   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (max_connections)   PARAMETER_CHANGED_DEFAULT   2 ** 31 -> 100   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (protocol)   PARAMETER_CHANGED_DEFAULT   2 -> None   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (socket_connect_timeout)   PARAMETER_CHANGED_DEFAULT   None -> DEFAULT_SOCKET_CONNECT_TIMEOUT   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (socket_keepalive)   PARAMETER_CHANGED_DEFAULT   False -> True   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (socket_keepalive_options)   PARAMETER_CHANGED_DEFAULT   None -> SENTINEL   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (socket_timeout)   PARAMETER_CHANGED_DEFAULT   None -> DEFAULT_SOCKET_TIMEOUT   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (address_remap)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (event_dispatcher)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (policy_resolver)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (protocol)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (socket_connect_timeout)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (socket_keepalive)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (socket_keepalive_options)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (socket_timeout)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (ssl)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (ssl_ca_certs)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (ssl_ca_data)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (ssl_cert_reqs)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (ssl_certfile)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (ssl_check_hostname)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (ssl_ciphers)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (ssl_exclude_verify_flags)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (ssl_include_verify_flags)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (ssl_keyfile)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.RedisCluster.__init__ (ssl_min_version)   PARAMETER_MOVED   used by 0
       redis.asyncio.connection.Connection.__init__ (socket_keepalive)   PARAMETER_CHANGED_DEFAULT   False -> True   used by 0
       redis.asyncio.connection.Connection.__init__ (socket_keepalive_options)   PARAMETER_CHANGED_DEFAULT   None -> SENTINEL   used by 0
       redis.asyncio.connection.URL_QUERY_ARGUMENT_PARSERS   ATTRIBUTE_CHANGED_VALUE   MappingProxyType({'db': int, 'socket_timeout': float, 'socket_connect_t… -> MappingProxyType({'db': int, 'socket_timeout': float, 'socket_connect_t…   used by 0
       redis.cluster.ClusterPipeline.__init__ (cluster_error_retry_attempts)   PARAMETER_CHANGED_DEFAULT   3 -> DEFAULT_RETRY_COUNT   used by 0
       redis.commands.bf.BFBloom (BFCommands,AbstractBloom)   CLASS_REMOVED_BASE   used by 0
       redis.commands.bf.CFBloom (CFCommands,AbstractBloom)   CLASS_REMOVED_BASE   used by 0
       redis.commands.bf.CMSBloom (CMSCommands,AbstractBloom)   CLASS_REMOVED_BASE   used by 0
       redis.commands.bf.TDigestBloom (TDigestCommands,AbstractBloom)   CLASS_REMOVED_BASE   used by 0
       redis.commands.bf.TOPKBloom (TOPKCommands,AbstractBloom)   CLASS_REMOVED_BASE   used by 0
       redis.connection.AbstractConnection.__init__ (driver_info)   PARAMETER_CHANGED_DEFAULT   DEFAULT_SENTINEL -> SENTINEL   used by 0
       redis.connection.AbstractConnection.__init__ (lib_name)   PARAMETER_CHANGED_DEFAULT   DEFAULT_SENTINEL -> SENTINEL   used by 0
       redis.connection.AbstractConnection.__init__ (lib_version)   PARAMETER_CHANGED_DEFAULT   DEFAULT_SENTINEL -> SENTINEL   used by 0
       redis.connection.AbstractConnection.__init__ (protocol)   PARAMETER_CHANGED_DEFAULT   2 -> None   used by 0
       redis.connection.AbstractConnection.__init__ (socket_connect_timeout)   PARAMETER_CHANGED_DEFAULT   None -> DEFAULT_SOCKET_CONNECT_TIMEOUT   used by 0
       redis.connection.AbstractConnection.__init__ (socket_read_size)   PARAMETER_CHANGED_DEFAULT   65536 -> DEFAULT_SOCKET_READ_SIZE   used by 0
       redis.connection.AbstractConnection.__init__ (socket_timeout)   PARAMETER_CHANGED_DEFAULT   None -> DEFAULT_SOCKET_TIMEOUT   used by 0
       redis.connection.AbstractConnection.__init__ (command_packer)   PARAMETER_MOVED   used by 0
       redis.connection.AbstractConnection.__init__ (event_dispatcher)   PARAMETER_MOVED   used by 0
       redis.connection.AbstractConnection.__init__ (maint_notifications_config)   PARAMETER_MOVED   used by 0
       redis.connection.AbstractConnection.__init__ (maint_notifications_pool_handler)   PARAMETER_MOVED   used by 0
       redis.connection.AbstractConnection.__init__ (maintenance_notification_hash)   PARAMETER_MOVED   used by 0
       redis.connection.AbstractConnection.__init__ (maintenance_state)   PARAMETER_MOVED   used by 0
       redis.connection.AbstractConnection.__init__ (orig_host_address)   PARAMETER_MOVED   used by 0
       redis.connection.AbstractConnection.__init__ (orig_socket_connect_timeout)   PARAMETER_MOVED   used by 0
       redis.connection.AbstractConnection.__init__ (orig_socket_timeout)   PARAMETER_MOVED   used by 0
       redis.connection.AbstractConnection.__init__ (oss_cluster_maint_notifications_handler)   PARAMETER_MOVED   used by 0
       redis.asyncio.cluster.ClusterNode.__init__ (max_connections)   PARAMETER_CHANGED_DEFAULT   2 ** 31 -> 100   used by 0
       redis.asyncio.cluster.ClusterNode.__slots__   ATTRIBUTE_CHANGED_VALUE   ('_connections', '_free', '_lock', '_event_dispatcher', 'connection_cla… -> ('_background_tasks', '_connections', '_free', '_lock', '_event_dispatc…   used by 0
       redis.asyncio.connection.AbstractConnection.__init__ (driver_info)   PARAMETER_CHANGED_DEFAULT   DEFAULT_SENTINEL -> SENTINEL   used by 0
       redis.asyncio.connection.AbstractConnection.__init__ (lib_name)   PARAMETER_CHANGED_DEFAULT   DEFAULT_SENTINEL -> SENTINEL   used by 0
       redis.asyncio.connection.AbstractConnection.__init__ (lib_version)   PARAMETER_CHANGED_DEFAULT   DEFAULT_SENTINEL -> SENTINEL   used by 0
       redis.asyncio.connection.AbstractConnection.__init__ (protocol)   PARAMETER_CHANGED_DEFAULT   2 -> None   used by 0
       redis.asyncio.connection.AbstractConnection.__init__ (socket_connect_timeout)   PARAMETER_CHANGED_DEFAULT   None -> DEFAULT_SOCKET_CONNECT_TIMEOUT   used by 0
       redis.asyncio.connection.AbstractConnection.__init__ (socket_read_size)   PARAMETER_CHANGED_DEFAULT   65536 -> DEFAULT_SOCKET_READ_SIZE   used by 0
       redis.asyncio.connection.AbstractConnection.__init__ (socket_timeout)   PARAMETER_CHANGED_DEFAULT   None -> DEFAULT_SOCKET_TIMEOUT   used by 0
       redis.commands.search.AsyncPipeline.client   OBJECT_CHANGED_KIND   used by 0
       redis.commands.timeseries.info.TSInfo.labels   ATTRIBUTE_CHANGED_VALUE   list_to_dict(response.get('labels')) -> []   used by 0
       redis.commands.timeseries.info.TSInfo.rules   ATTRIBUTE_CHANGED_VALUE   response.get('rules') -> []   used by 0
       redis.commands.vectorset.commands.VSimResult   ATTRIBUTE_CHANGED_VALUE   Optional[List[Union[List[EncodableT], Dict[EncodableT, Number], Dict[En… -> list[list[EncodableT] | dict[EncodableT, Number] | dict[EncodableT, dic…   used by 0
       redis.http.http_client.HttpClient.__init__ (retry)   PARAMETER_CHANGED_DEFAULT   Retry(backoff=ExponentialWithJitterBackoff(base=1, cap=10), retries=3) -> Retry(backoff=ExponentialWithJitterBackoff(base=DEFAULT_RETRY_BASE, cap…   used by 0
       redis.multidb.config.MultiDbConfig.__init__ (command_retry)   PARAMETER_CHANGED_DEFAULT   Retry(backoff=ExponentialWithJitterBackoff(base=1, cap=10), retries=3) -> Retry(backoff=ExponentialWithJitterBackoff(base=DEFAULT_RETRY_BASE, cap…   used by 0
       redis.multidb.config.MultiDbConfig.command_retry   ATTRIBUTE_CHANGED_VALUE   Retry(backoff=ExponentialWithJitterBackoff(base=1, cap=10), retries=3) -> Retry(backoff=ExponentialWithJitterBackoff(base=DEFAULT_RETRY_BASE, cap…   used by 0
       redis.asyncio.multidb.config.MultiDbConfig.__init__ (command_retry)   PARAMETER_CHANGED_DEFAULT   Retry(backoff=ExponentialWithJitterBackoff(base=1, cap=10), retries=3) -> Retry(backoff=ExponentialWithJitterBackoff(base=DEFAULT_RETRY_BASE, cap…   used by 0
       redis.asyncio.multidb.config.MultiDbConfig.command_retry   ATTRIBUTE_CHANGED_VALUE   Retry(backoff=ExponentialWithJitterBackoff(base=1, cap=10), retries=3) -> Retry(backoff=ExponentialWithJitterBackoff(base=DEFAULT_RETRY_BASE, cap…   used by 0

getattr, strings and importlib are invisible to this tool. In the files that import the package, a method called on an object whose class the tool does not know is listed as unverified; an object made by another package's call or bound to a literal is not the package's and is not listed; a project module that re-exports the package's names is not followed.
R1, pass by name: 0 call(s) rewritten, 0 withheld, 2 need nothing. R2, pin the old default: 2 call(s) pinned, 0 withheld, 0 left to you, 0 need nothing; the diff follows.
changes found with griffe.

--- a/app/cache.py
+++ b/app/cache.py
@@ -6,14 +6,14 @@
 from redis import Redis
 
 pool = redis.ConnectionPool(host="localhost", port=6379, db=0)
-r = Redis("localhost", 6379, 0, None, 5)
+r = Redis("localhost", 6379, 0, None, 5, socket_connect_timeout=None, socket_keepalive=None, socket_keepalive_options=None, protocol=2)
 client = redis.from_url("redis://localhost")
 
 
 class Cache:
     def __init__(self, url):
         self.r = redis.Redis.from_url(url)
-        self.plain = Redis("h", connection_pool=pool)
+        self.plain = Redis("h", connection_pool=pool, socket_timeout=None, socket_connect_timeout=None, socket_keepalive=None, socket_keepalive_options=None, protocol=2)
 
     def put(self, key, value):
         self.r.set(key, value, 60)
```

Read against what was expected: the clone's head is d6dce8c; pipx
built the wheel from the clone and installed it with its three
dependencies (griffe 2.4.1, now split into griffelib and griffecli;
libcst 1.9.0; packaging 26.3) under Python 3.14.7, pipx's default
interpreter on that Mac, which is neither the project venv's nor the
demo venv's (3.12); `which` names `~/.local/bin/breakrank-fix`, so the
development tree is not on the path; the Wi-Fi was off and the one
packet to pypi.org was lost (the name resolved from the Mac's cache,
the packet went nowhere); the report is the one of §38.15(c) to the
character, two calls pinned, the diff printed, the old version read
from the 3.12 venv's site-packages by a 3.14 interpreter, griffe
2.4.1 reading what griffe 2.3.0 read on 26 Oct with the same result.
The target is met: the installed tool carries its bundle, reads the
old version from a venv it was not installed in, and needs no network.
On the 30th the lines from the Wi-Fi off to the Wi-Fi on are repeated
as the demo; nothing else is needed. The clone stays at ~/Projects/breakrank-fresh for that and
is deleted after, as is the pipx install (`pipx uninstall
breakrank-fix`) once the development venv's `pip install -e .` is the
only `breakrank-fix` on the Mac again, so that the two are never
confused.


### 38.18 Week 5: the evaluation of §38.6 on the ten. The rule, fixed before any download (28 Oct)

§38.17's commit is 71a169b (28 Oct). The sample is §38.16's ten, the
measure is §38.6's second number, and what follows fixes everything
§38.6 left open, before a byte is downloaded. Where this section and
§38.6 differ in a word, §38.6 is the promise and this is how it is kept.

**Where it runs.** On the Linux machine, as every heavy run has since
§20 (the Mac's rule); the tool is `breakrank-fix` installed from the
repository at 71a169b into a venv there (`pip install -e .`), its
griffe and libcst versions recorded by the harness. The fixer package
has not changed since 08bf6db.

**The ten trees.** On the day the harness runs (stated in the manifest
and here after), PyPI's JSON record of each sample package
(`/pypi/<name>/json`) is read once and the newest release that is
final (no pre-, dev- or yanked release) by PEP 440 order is taken; its
sdist is downloaded once into a directory of its own, unpacked, and
never built, installed or imported. Its filename, size, sha256 and
upload time go into `data/eval/manifest.json`. A newest release
without an sdist gives its pure-Python wheel (`py3-none-any`) as the
source, unpacked the same way; a release with neither falls to the
reserve rule (§38.16), the substitution recorded here. The tree given
to the fixer is the whole unpacked tree, tests and examples included:
they are downstream code too, and the report says the trees were read
whole. The network use is this: ten JSON records, ten archives, and
the old and new versions below.

**The old versions.** 86 runs over 39 distinct (changed package, old
version) pairs, counted from §38.16's detail (every upgrade a sample
package meets is run, as §38.16 decided before the list existed). Each
old version is installed from its wheel with Python 3.12, `pip install
--only-binary=:all: --no-deps --target data/eval/old/<package>-<version>
<package>==<version>`: a flat directory holding the package and its
dist-info, which is a site-packages directory to `--env` (fixer/env.py)
[§38.6 said "a venv per package"; a target directory is the same thing
to the tool and runs the same code, none]. `--no-deps` because the
reading is static: griffe reads the sources and imports nothing, so
pandas 2.3.3 needs no numpy beside it. Where no wheel exists for 3.12
(expected: pyyaml 5.4.1, whose wheels stop at 3.9) the sdist is
unpacked, not built, and its package directory is placed in a bare
directory with a hand-written dist-info (METADATA naming the
distribution and version; top_level.txt naming the package), which is
recorded in the manifest; nothing of any old version is executed. The
new version of each changed package is fetched the same way into
`data/eval/new/`, for the reader's eyes only: the verdicts below need
the new signature beside the old.

**The runs.** For each (sample package, changed package, from, to), one
command, no `--apply`:

    breakrank-fix <changed> <tree> --from <from> --to <to> --env data/eval/old/<changed>-<from> --diff data/eval/<sample>/<changed>-<from>-<to>.diff

stdout and stderr to `data/eval/<sample>/<changed>-<from>-<to>.txt`,
exit code and wall time to the manifest. A run that exits 2 is recorded
with its message and not retried with other flags; a tree the tool
cannot read in ten minutes is recorded as such. The harness,
`scripts/eval_run.py`, has the stages resolve, fetch, old, run and
count, each re-runnable alone; its test runs the last two on the fixture
(§38.13's project against §38.15's bundle) with the counts of
scripts/test_fixer_rewrite.py as the expected values, and nothing of it
touches the network.

**What is counted, per run, by the harness from the report**: files
read and files mentioning the import root; lines using the upgrade's
changes; hits by confidence (resolved, referenced, unverified); R1's
rewritten / withheld / need nothing; R2's pinned / withheld / left to
you / need nothing; rewritten calls (a line the report shows as
`-> rewritten`, which may carry R1 and R2 at once); withheld calls
(`-> withheld`). Totals per sample package, per changed package and
overall, with the unverified share beside the hits as §38.6 asks.

**The reading.** The unit is one rewritten call. It gets one of the
four verdicts of §38.6: CORRECT, the rewritten call does under the new
version what the original did under the old, and the original would
not have (the upgrade broke it or silently changed it); NO-OP, the
rewritten call behaves as the original would under the new version
too, so the change is harmless and needless (the pinned value is what
the new default does for this call; the name was already in effect);
UNSAFE, it parses and runs but means something else than the original
did under the old version (a pin of an old default that was contextual,
a sentinel pinned as a value); WRONG, it fails under the new version
(a name that does not exist there, a value it refuses) or changes a
call the upgrade did not touch. A call carrying both rules takes the
worse verdict of its two parts, and counts in both rules' tallies, said
so. If the rewritten calls number 200 or fewer in all, every one is
read. If more, 200 are read: the list sorted by (sample package,
changed package, from, to, file, line), the 200 drawn by Python's
`random.Random(20261028)` as a proportional allocation over the runs
with at least three from every run that has three, all from a run with
fewer; the rest are counted and said unread. Thirty withheld calls are
drawn the same way (seed 20261029) and read as JUSTIFIED (the tool was
right to hold back), NOT JUSTIFIED (the call could have been rewritten
safely), or NOTHING NEEDED (the line needed no change, so the flag only
cost a look). The author reads every drawn call with a prepared sheet
beside it: the call before and after, the old and new signatures from
the two directories above, the rule's printed reason, and a suggested
verdict; the author's verdict is the one recorded, and every case
where it differs from the sheet's suggestion is recorded with the
reason. The verdicts are a table, one row per read call (sample
package, changed package, from, to, file, line, rules, verdict, note),
committed as `docs/eval/verdicts.csv` with a one-line exception in
.gitignore for that path, since it is the evaluation's record and not
data; the raw reports stay under `data/eval/` and are not committed.

**What is reported.** Counts over counts, never a percentage alone:
rewritten calls read and total; correct, no-op, unsafe, wrong; the
same per rule and per sample package; hits by confidence with the
unverified share; the thirty withheld calls' three counts. Fewer than
twenty rewritten calls in all: the counts and no rate. Recall is not
claimed and the report says why (§38.6). The sample is the convenience
sample §38.16 says it is and the upper-bound caveat of its "uses"
holds: a package in the ten may meet an upgrade at no call site at all.

**Bugs the evaluation finds.** Before the freeze of 13 Nov a bug in the
fixer is fixed, the affected runs re-run and both results kept here;
from 13 Nov a bug is recorded in the write-up and not fixed (§38.10).

**The four choices in this, put to the author on 28 Oct with a
recommendation each, and the recommendations taken.** (1) How much is
read: 200 rewritten calls and 30 withheld ones. With the sheet beside
each call the reading is a minute or two a call, four to six hours over
the week; fewer would leave the per-rule and per-package splits too
thin to say anything, and more would not be read with care. If the
total is under 200, all of it. (2) Where the verdicts live: committed,
`docs/eval/verdicts.csv`, with the one-line exception in .gitignore,
because a reader of the report must be able to see every row the
counts come from; the raw reports stay under `data/eval/`,
uncommitted, as every run's output has. (3) Where it runs: on Linux,
as every heavy run has (§20's rule for the Mac); the Mac does nothing
in this step. (4) The trees whole: tests and examples are downstream
code too, there is no principled line that leaves them out, and a line
drawn after the counts are in would be drawn by the counts; the report
says the trees were read whole.

**Not decided here, on purpose:** nothing about the numbers. The
expected values written before this run are the harness test's, on the
fixture; the ten's counts are the result.

**The harness, built 28 Oct, after 503068e.** Three scripts, each with
its test on the fixture and its expectations written first.
`scripts/eval_run.py`: the stages plan, resolve, fetch, old, new, run,
count, draw, as above; `scripts/eval_sheet.py`: one numbered block per
drawn call with the call before and after, the rule lines as printed,
the symbol's signature in the old and the new version read statically
with griffe from the two directories (fixer/oldapi.py's reading, "not
read" when a version cannot answer), the three source lines around it,
and the columns suggested, reason, verdict, note; `scripts/
eval_verdicts.py`: the filled sheet read back (a rewritten call's
verdict one of correct, no-op, unsafe, wrong; a withheld one's one of
justified, not justified, nothing needed; anything else, or an empty
one, refused with the call's id), the counts over counts overall, per
rule and per sample package, the unread beside them, and the record
written as docs/eval/verdicts.csv. `scripts/test_eval_run.py` (24
checks): the plan from a sample csv and the fixture bundle, a reserve
and a skipped row planning nothing, a function the bundle has no row
on refused; the newest final release chosen from a hand-written PyPI
record in eight cases (pre-, dev- and yanked releases passed over, the
sdist before the wheel, a release with neither giving no source); one
real run on the fixture project with the fixture site and bundle, the
command pinned to §38.18's with no --apply, and the report parsed to
scripts/test_fixer_rewrite.py's numbers (2 files, 48 lines, 50 hits of
which 48 resolved and 2 unverified, R1 16/9/4, R2 26/10/2/3, 32
rewritten, 13 withheld, 1 left to you, 2 need nothing, a diff of 2
files); a report without hits, a run that stopped, a report cut off
before its footer, a "[stderr]" trailer, the "were not read" line, a
path with a space; the draw's allocation in five cases and the pooled
fallback; the placed sdist read back by fixer/env.py; a single-module
distribution. `scripts/test_eval_sheet.py` (9 checks) and
`scripts/test_eval_verdicts.py` (6 checks) likewise. Guards broken on
purpose, after the review below: 25 on the harness (21 caught by a
check, 4 stopped the run, 0 survived, after one survivor, the pooled
draw taken from the list's head, got its check), 8 on the sheet and 6
on the verdicts (13 caught, 1 stopped the run, 0 survived, after three
survivors got theirs: the new signature read from the old directory,
which the fixture could not show while its "new" was its old; a drawn
call the report lacks passed over silently; the signature looked up
under the first of a call's symbols only).

**The independent review of the harness (28 Oct), fifteen findings,
all taken.** The important ones: (1) the counting unit was a printed
decision line, not a call: the report prints a call's decision under
every entry whose rows the call meets (scripts/test_fixer_rewrite.py
asserts as much for a call resolving to two defining paths), so the
harness would have counted such a call twice and could have drawn it
twice; decisions are now merged on (file, line, column, use, kind,
call) with the symbols collected, and the counts are of calls. (2) When
even one call from every run that has one exceeds the budget, the
allocation handed one call to the first runs alphabetically; now the
calls are drawn from all of them as one list, proportional in
expectation, and the manifest says which of the two ways applied
[§38.18's draw paragraph, read with this]. (3) Two calls on one line at
one column (`Client("h", 1).send(b"t", 5)`) were one identity; the use
and the call's text now tell them apart, and draw.csv carries use,
symbol and call. (4) A path with a space was not read as a hit. (5) A
report cut off before its footer (a timeout) parsed as a clean zero;
now an error, with the fixer's stderr kept. (6) pip's every failure
sent the version to the sdist fallback; now only "No matching
distribution found" does. (7) A skipped run or a FAILED version counted
as done and was never retried without --redo. (8) The totals lacked
the per-changed-package table and the unverified share §38.18 asks
for; the record lacked griffe's and libcst's versions; the plan stage
never wrote the manifest; a single-module distribution could not be
placed from its sdist; an archive error aborted the stage instead of
being recorded; `py2.py3-none-any` is a pure-Python wheel too and now
counts as one [§38.18 says py3-none-any and means pure Python]. The
test gained the ten checks that pin these. The reviewer re-read the
reworked files, confirmed thirteen fixed and two partly, and found six
more, all taken: a root-level single module (six.py) still could not
be placed, and pip's offline message ends in the same line as its
no-wheel message, so the fallback would have been tried offline and
the recorded cause wrong (now "(from versions: none)" and "Retrying"
mean not that); two chained method calls on one line, both withheld,
still collided (the rule lines now enter the merge key, and the parser
checks that the calls it counts add up to the footer, writing an error
when they do not); a bare tool name on PATH gave the tool record
garbage for the interpreter and its libraries (now resolved with
shutil.which); a sample whose tree the manifest did not name had its
source context read from the working directory; the rule lines were
joined with " | ", which a withheld line itself contains ("| would be:
..."), so they could not be split back (now " || ", which the report
never prints); the signature was looked up under the first of a call's
symbols while the fixer takes the first the old version can show (now
the first that answers); and a re-run after a fix would have
overwritten the first run's report and record (now each run record
carries the tool's version and commit, and a superseded report is kept
as <stem>.<commit>.txt). Eleven checks and eight guards came with
these; the counts above are the final ones.

**The run, 28 Oct, on the Linux machine.** The tool: breakrank-fix
0.1.0 from the tree at 503068e (the fixer package unchanged since
08bf6db), Python 3.13.17, griffe 2.4.1, libcst 1.9.0, packaging 26.3;
the old and new versions installed with Python 3.12's pip. The ten
trees, the newest final release of each on PyPI that day (filename,
size, upload date, the first twelve hex digits of the sha256 PyPI
states and the download matched):

    dask                       2026.8.0   dask-2026.8.0.tar.gz                       11,561,752  2026-08-24  8a94c37b5de6
    imbalanced-learn           0.14.2     imbalanced_learn-0.14.2.tar.gz             19,172,446  2026-06-07  f80ce7eafbce
    langchain-community        0.4.2      langchain_community-0.4.2.tar.gz           33,268,708  2026-05-22  a99308160d53
    litellm                    1.106.5    litellm-1.106.5.tar.gz                     21,194,762  2026-10-27  c1a3869f31da
    mlflow                     3.17.2     mlflow-3.17.2.tar.gz                       11,165,270  2026-10-21  3fcdb58c6833
    prefect                    3.9.0      prefect-3.9.0.tar.gz                        6,319,483  2026-10-21  ef29cf3a1883
    sentry-sdk                 2.73.0     sentry_sdk-2.73.0.tar.gz                    1,079,078  2026-10-22  4a2ab97b16e4
    snowflake-snowpark-python  1.55.3     snowflake_snowpark_python-1.55.3.tar.gz     1,824,761  2026-10-22  c4a158545d0e
    statsmodels                0.15.0     statsmodels-0.15.0.tar.gz                  15,736,853  2026-08-27  5d257fe58d07
    wandb                      0.31.0     wandb-0.31.0.tar.gz                        40,420,416  2026-10-16  dcdaa635576f

161,743,529 bytes in all, every one an sdist, no reserve needed. The
39 old and 39 new versions: 38 of each from wheels; pyyaml 5.4.1 and
6.0 from their sdists unpacked (their wheels stop before Python 3.12),
`lib3/yaml` and `lib3/_yaml` placed beside a hand-written dist-info,
as foreseen above. 86 runs, 40.3 minutes in all, the longest
statsmodels against pandas 2.3.3 -> 3.0.0 at 232 s; 78 ended with hits
(exit 1), 8 with none (exit 0: wandb against watchdog, langchain-
community against datasets, and six more where the tree mentions the
package without meeting a changed function), none stopped, none timed
out. The counts, as the harness printed them (the unverified beside
the hits as a count over a count; "R1 rw" and "R2 pin" the rules'
footers; a call both rules rewrote counts once under rewritten):

```
sample package               runs  hits unverified/hits rewritten withheld left nothing R1 rw R2 pin  no report
dask                            2  4137       3025/4137       250      206    0     179     0    250  0
imbalanced-learn                6   996         776/996        64       83    0       4     0     64  0
langchain-community            15   117          21/117        30        4    0       2     0     30  0
litellm                        13  2369        149/2369        11       11    2      10     0     11  0
mlflow                         12   319         236/319         8        7    0      13     1      7  0
prefect                        13    58            1/58        12        1    0       5     0     12  0
sentry-sdk                     12   321          20/321       112       12    1      56     0    112  0
snowflake-snowpark-python       2   421         330/421         3        4    0      10     0      3  0
statsmodels                     5  4468       3352/4468       150       27    0      35     0    150  0
wandb                           6    47           37/47         3        1    0       1     0      3  0
ALL                            86 13253      7947/13253       643      356    3     315     1    642  0

changed package              runs  hits unverified/hits rewritten withheld left nothing R1 rw R2 pin  no report
asyncpg                         2    36            0/36        35        1    0       0     0     35  0
click                           2     2             0/2         1        0    0       0     0      1  0
datasets                        1     0             0/0         0        0    0       0     0      0  0
httpcore                        2     5             3/5         0        0    0       0     0      0  0
httpx                           2   120          55/120         0        0    0      12     0      0  0
httpx-sse                       1     2             0/2         0        2    0       0     0      0  0
joblib                          1     3             0/3         0        0    0       3     0      0  0
kubernetes                      1     1             0/1         0        0    0       1     0      0  0
litellm                         2    67            0/67         0        6    0      57     0      0  0
mcp                             6   780         112/780        40        8    1       0     0     40  0
networkx                        2     4             0/4         2        2    0       0     0      2  0
pandas                          7  8489       6190/8489       398      234    0     229     0    398  0
protobuf                        2     7             0/7         0        0    0       3     0      0  0
pyarrow                         1     4             0/4         2        2    0       0     0      2  0
pydantic-settings               7    50            0/50         0        0    0       0     0      0  0
pyyaml                          1    31           29/31         0        0    0       2     0      0  0
redis                          22   190           0/190        45       15    2       0     0     45  0
scikit-learn                   10   899         699/899        59       86    0       1     1     58  0
scipy                           3   972         859/972        20        0    0       4     0     20  0
tqdm                            2    28            0/28        18        0    0       0     0     18  0
typing-extensions               5  1556          0/1556        23        0    0       0     0     23  0
uvicorn                         2     5             0/5         0        0    0       3     0      0  0
watchdog                        1     0             0/0         0        0    0       0     0      0  0
websockets                      1     2             0/2         0        0    0       0     0      0  0
ALL                            86 13253      7947/13253       643      356    3     315     1    642  0

data/eval/counts.csv: 86 row(s)
```

Read before any verdict: of 13,253 hits, 7,947 (three in five) are
unverified, almost all of them pandas's and scipy's methods on objects
the tool cannot type (`df.groupby(...)`, the upper bound §38.16 warned
of); 643 calls were rewritten and R1 accounts for ONE of them
(mlflow's `sk_metrics.log_loss(y_true, y_pred=y_proba, ...)` against
scikit-learn 1.8.0 -> 1.9.0, `y_pred` made keyword-only): downstream
code passes moved parameters by name already, so on this sample the
fixer's rewriting is R2's, the pinning of changed defaults, 642 calls.
pandas 2.3.3 -> 3.0.0 alone gives 398 of them: `concat` 171 (`sort`
and `copy`), `DataFrame.set_index` 77, `merge` 37, `astype` 27,
`assert_index_equal` 16, `Series.rename` 13 and a tail of methods;
then redis's constructors 45, mcp's two constructors 40, asyncpg's
`connect` 35, typing-extensions's functional `TypedDict(...)` 23,
scipy's `fsolve` and others 20, tqdm's constructor 18, scikit-learn's
`make_scorer` and estimators. 356 calls were withheld, 234 of them
pandas's; 315 needed nothing.

**The draw, 28 Oct, 09:33 UTC.** Rewritten: 643 calls in 41 runs, 200
drawn by Random(20261028) as the allocated way (three from every run
with three, the rest in proportion), over 22 (sample, changed package)
pairs: dask/pandas 47, statsmodels/pandas 26, imbalanced-learn/
scikit-learn 20, sentry-sdk/mcp 15, sentry-sdk/redis 13, prefect/
redis 12, sentry-sdk/asyncpg 9, langchain-community/redis 8, langchain-
community/tqdm 8, statsmodels/scipy 8, and twelve pairs with 1 to 5.
Withheld: 356 calls in 19 runs, 30 drawn by Random(20261029), one from
every run and the eleven over in proportion (dask/pandas 8, litellm/
redis 5, imbalanced-learn/scikit-learn 4, the rest 1 or 2). The sheet:
230 calls, every one with both signatures read. The harness, its
tests and this record through the draw are 613b2ea (28 Oct, 16:03;
the three tests 28, 9 and 6 ok on the Mac). The verdicts follow, in
docs/eval/verdicts.csv and here.

**The sheet's suggestions, and their correction on 10 Nov before the
reading.** Each of the 230 calls got a suggested verdict and a reason
on 28 Oct, written from the new version's source (the files under
data/eval/new, read beside data/eval/old): by group of (changed
package, upgrade, function, parameters pinned), on the ground that one
pin of one default means one thing. First tally of the suggestions:
rewritten, correct 35, no-op 85, unsafe 68, wrong 12; withheld,
justified 10, nothing needed 20. The reading began on 10 Nov, one call
at a time with the author, and the second call showed the group grade
wrong for its line: the 47 `concat` calls where `sort=False` was
pinned had all been suggested unsafe with the caveat "no change where
the other axis cannot be all dates", and dask's
`_collection.py:4096` joins Series that share one index object, where
nothing is combined or sorted in either version. A caveat the reader
is left to resolve is not a suggestion, so before any further verdict
each of the 47 was read on its own, in its tree, against the rule the
two pandas sources give (pandas/core/indexes/api.py: the indexes of
the other axis are first reduced to distinct objects; 2.3.3 set
sort=True for a union of all-DatetimeIndex indexes whatever the caller
passed; 3.0.0 does so only for the no_default sentinel and obeys an
explicit False). The pin can change a result only where the other axis
holds two or more different indexes, all DatetimeIndex, joined outer,
their union not already in order. 43 of the 47 cannot meet that
(Series joined end to end; frames joined end to end with string or
identical columns; side-by-side joins on a RangeIndex, a PeriodIndex,
a MultiIndex, string labels, or one shared index; one inner join) and
are suggested no-op, each with its own reason. Four can, all through
user data whose column labels are dates: mlflow's `load_table` over
runs whose wide tables have one column per date (#105, unusual but
real: read_json turns date-like labels into a DatetimeIndex, and runs
arrive newest first), and three far-fetched ones (#103 mlflow's
per-row predictions, #104 `log_table`'s append, #161 snowpark's
`map_in_pandas`); those four stay unsafe, by the criterion now said
outright: a rewritten call is unsafe when some input that can reach
its line gives a different result than the original gave under the old
version, however unusual, and no-op when none can. The same second
look at the other caveats: scipy's three `diags` calls (statsmodels
mixed_linear_model.py) pass 1 / vc_var, a float array, added into a
float matrix, where the old and the new dtype inference agree: no-op,
not unsafe; scikit-learn's four `BaggingClassifier()` examples fit
without sample weights, as the suggestion assumed; redis's
`driver_info=None` pins were re-read in 7.2.1 and 7.2.2
(`resolve_driver_info`) and stand as unsafe: the old defaults announced
redis-py and its version to the server, the pinned None announces
nothing. Suggestions after the correction: rewritten, correct 35,
no-op 131, unsafe 22, wrong 12; withheld unchanged. 46 suggestions
changed, all from unsafe to no-op (ids 2, 3, 4, 5, 7, 8, 11, 13, 14,
15, 21, 23, 24, 33, 34, 50 to 53, 76, 77, 102, 162, 164 to 170, 173,
174, 175, 178, 179, 182 to 192). One verdict had been given before the
correction, #1, no-op, which the correction does not touch.

**What the pins cost, found in the same reading (10 Nov).** A default
that changes to a sentinel is usually a parameter on its way out, and
the new version says so when the parameter is passed at all. Of the
200 rewritten calls on the sheet, the pins of 128 add a warning under
the new version, each read in its source: pandas 3.0's Pandas4Warning
for `copy` (concat, merge, astype, rename, rename_axis, to_timestamp)
and for set_index's `verify_integrity`; scikit-learn's FutureWarning
for `force_all_finite` (1.6), `response_method=None` (1.6),
`force_int_remainder_cols` (1.7), `criterion` and `probability` (1.9)
and the renamed `y_pred` (1.9, the one R1 call); redis's deprecated
`lib_name`, `lib_version` and `cluster_error_retry_attempts`; scipy
1.18's `lwork`; networkx 3.4's `link`. By suggestion: 102 of the 131
no-ops, all 22 unsafe, 4 of the 35 correct. A warning is not a failure
of the call, and the four verdicts of §38.6, fixed before the run, are
about what the call does; but three of the ten sample packages run
their own tests with such warnings as errors (pytest `filterwarnings`:
dask "error", prefect "error", imbalanced-learn "error::FutureWarning"
and "error::DeprecationWarning"), and 71 of the 128 are theirs (dask
46, imbalanced-learn 16, prefect 9): applied there, the edit would
fail the project's own suite wherever the line runs under it. Each
such sheet says so in its reason, between brackets. Whether that
changes a verdict is the author's decision, put to him on 10 Nov and
recorded with his answer below.

**Two readers, from 19 Nov (an amendment to "the author reads every
drawn call").** The review is set for 1 Dec, and on 19 Nov one call of
the 230 had a verdict. The reading is divided between the project's
two authors, by sheet number, fixed before either reads further:
Reader A reads the rewritten calls #1 to #100 and the withheld calls
#201 to #215; Reader B reads the rewritten calls #101 to #200 and the
withheld calls #216 to #230; 115 each. The sheet's order is the draw's
(sample package, changed package, upgrade, file, line), so the cut
falls inside litellm's calls and gives each reader all four suggested
verdicts: the first hundred are dask, imbalanced-learn, langchain-
community and all but one of litellm's (suggested: correct 11, no-op
76, unsafe 9, wrong 4); the second the last of litellm's, mlflow,
prefect, sentry-sdk, snowflake-snowpark-python, statsmodels and wandb
(correct 24, no-op 55, unsafe 13, wrong 8). Each reader's verdict
stands for his calls and the record names the reader on every row.
Both read from the same sheet, sorted for reading by kind of edit (the
same function with the same parameters pinned, 53 kinds over the 200),
each kind opened by a plain-language account of what the edit does and
what the new version does with it; the verdict words, their meaning
and the criterion for unsafe are stated once at the head of each
reader's file, the same for both. No call is read by both: agreement
between two readers who see the same suggestion would measure the
readers and not the suggestion. What checks the suggestions is below.

**A second, blind reading of the suggestions (19 Nov).** The
suggestions were one reader's; before two more readers rely on them,
one call of every kind of edit (43 calls; the 47 `concat` calls had
their own call-by-call reading on 10 Nov) and all 30 withheld calls
were given to readers who had the sheet without its suggestion and
reason, the two versions' sources and the sample's tree, and the
verdict definitions, and nothing else of this record. Their verdicts
are set against the sheet's, every disagreement re-read in the source
and settled with the lines that decide it; the outcome is recorded
below before the readers' files go out.

**The blind reading's outcome (19 Nov).** Three sets were read:
22 and 21 rewritten calls, one from each of 43 of the 53 groups
(package, upgrade, function, parameters pinned), and the 30 withheld
calls. The ten groups not drawn: the 47 `concat` calls with `sort`
pinned, read call by call on 10 Nov; six redis groups that differ from
a drawn one only in the patch upgrade (7.3.0 to 7.3.1, 7.4.0 to
7.4.1), whose `driver_info.py` and client defaults are the same files
as 7.2.1's and 7.2.2's (diff, 19 Nov); and `pd.merge` beside
`DataFrame.merge`, `make_column_transformer` beside
`ColumnTransformer`, `diags_array` beside `diags`. Against the 10 Nov
suggestions: the first set gave the same verdict on 22 of 22 and
corrected two reasons in their mechanism (#68: scikit-learn 1.8's
`make_scorer` refuses 'default' at the call, not when the scorer is
used; #70: 1.9 builds the stage trees with squared_error whatever
`criterion` says, so the pin cannot bring friedman_mse back). The
withheld set gave the same verdict on 22 of 30; the other eight were
all justified on the sheet and nothing needed in the reading (#209,
#215 to #219, #223, #224): the 28 Oct suggestions had taken a true
reason for holding back ("the call unpacks `**`") as justification by
itself, where this section's own words ask first whether the line
needed a change. The third set gave the same verdict on 15 of 21. Its
six differences: #94 and #97 (litellm passes its own
`connection_pool`, and redis reads the constructor's connection
arguments only under `if not connection_pool:`, so the pins are never
read: no-op, not unsafe and not correct); #128 (the helper is only
called with `stateless=True`, where mcp keeps no session to time out:
no-op, not correct); #86 (tqdm wraps a generator, has no total, draws
no bar, and `ascii` is read only where a bar is built: no-op, not
correct); #119 (asyncpg 0.30's `direct_tls=None` falls back to the
same negotiation as False unless the connection string or the
environment variable PGSSLNEGOTIATION says otherwise, and this
connection string is fixed: no-op, not correct); #198 (click 8.3
builds the Option without error and silently turns `--entity NAME`
into a flag: unsafe, not wrong). The first three had already been
corrected from the withheld set's reading of the same lines (#216 to
#220 sit beside #94 to #97, #224 on #128's line) when the third set
reported, and it reached them on its own. All 14 differences, of 73
calls read blind, were re-read in the two versions' sources and
settled as the blind reading had them: in every one the suggestion was
the reading at fault, and in 12 of the 14 it had been the kinder of
the two to the tool (a correct that is a no-op, a justified that is
nothing needed).

**What the differences had in common, and the re-reading it called
for.** Each was a fact about the one call (what it passes, where it
sits), which a grade given by kind cannot see: the lesson of the
`concat` calls on 10 Nov, learnt a second time. So on 19 Nov every
call of a kind where the call's own arguments can decide the grade was
read on its own line: the 24 redis client calls for a
`connection_pool` (#95 and #96 are #94's line; no other passes one);
the eight tqdm calls for a total (#87 and #91 wrap `self.lazy_load()`,
a generator, as #86 does; #88, #89, #92 and #93 pass a list and #90
`total=len(items)`, so a bar is drawn and they stay correct); the nine
asyncpg calls for their connection string (all built in the test file
as postgresql://user:password@host, eight with /database, none with a
query part: #120 to #127 follow #119); the eight mcp session managers
for `stateless` (only #128 passes it); the nine `TypedDict` calls for
`extra_items` (none); the three `force_all_finite` calls for an
`ensure_all_finite` beside it (none); the two `assert_index_equal`
calls for a MultiIndex (neither can get one); the pandas method calls
whose receiver is a variable, for the receiver being pandas and not
its dask twin (each is built by `pd.DataFrame(...)` in the same test).
And the 66 calls then suggested other than no-op or nothing needed, on
47 lines, were each read inside their function for whether the line
can run under the new version at all. Three lines cannot.
langchain-community's `falkordb_graph.py:129` (#78, #80, #82, #84)
follows `from redis.commands.graph import Graph` in the same function,
a module that none of the seven redis versions under data/eval has
(7.2.1 to 8.0.0), and the caller turns the ImportError into its own.
sentry-sdk's `test_mcp.py:1886` (#136) is in a test marked
`skipif(IS_MCP_V2)`, so the pinned `version=None` is never built under
mcp 2.0.0 and is the default under 1.30.0. snowpark's
`resample_overrides.py:180` (#226, withheld) follows a call that
always raises, as the comment above it says. One line is the opposite
case: imbalanced-learn's `_easy_ensemble.py:285` (#55) is the
project's own branch for scikit-learn 1.6 and later (the branch above
it passes algorithm="SAMME" for 1.4 and 1.5), so it does not run under
1.5.2 at all, and under 1.6.0 the pin puts the removed 'SAMME.R' on
exactly the line written for the new version. Wrong stands, and it is
the plainest case in the sample of what pinning an old default can do.
Three final suggestions depart from the blind verdict, each on the
caveat that reading wrote itself, that the line cannot run: #78 (read
unsafe), #84 (read correct), #226 (read justified).

**The criterion as it now stands, the same for both readers and
printed at the head of each reader's file.** A rewritten call, three
questions in order. (1) Does the new version refuse the edited line
with an error, at the call or as soon as what it builds is used?
Wrong. (2) If not, does the edited line do exactly what the unedited
line does under the new version? No-op; a warning alone does not
change this (it is counted beside the verdicts, below, and the
author's word on it is still awaited). (3) If not, the edit changes
something: it brings back what the call did before the upgrade,
correct; or it does what the call did neither before the upgrade nor
after it, for some value that can reach the line, however unusual,
unsafe. A withheld call, two questions. Does the line need any change
or decision for this upgrade? If not, nothing needed, even where the
tool's reason for holding back is true. If it does, could the tool
have made the edit safely by its rules? Then not justified; if it
could not, justified. Three clauses hold for every call. The call is
judged in its project, over the values that can reach its line. A line
that cannot run under the new version, or a pinned parameter the
library does not read on that call, changes nothing: no-op, or nothing
needed. And the machine is an ordinary one: environment variables that
exist for the library (PGSSLNEGOTIATION for asyncpg, tqdm's own
overrides of its defaults) are unset, and an input only the new
version accepts (scikit-learn 1.6's FrozenEstimator at wandb's two
`CalibratedClassifierCV` calls) has no old result to keep and is not
counted. The clauses are not free, and what each costs is said here so
that the report can say it. Were the four calls on the falkordb line
graded as if they ran, three would be unsafe and one correct; #136
would be wrong; #226 would be justified. With PGSSLNEGOTIATION=direct
set, the nine asyncpg pins keep 0.29's negotiation where the unedited
call follows the variable, which by the letter is correct. And where a
tqdm environment override sets `ascii`, an explicit keyword overrides
it, so there the five tqdm pins graded correct would by the letter be
unsafe.

**The suggestions after the blind reading (19 Nov).** Rewritten:
correct 20, no-op 153, unsafe 17, wrong 10. Withheld: justified 1
(#220), nothing needed 29. Since 10 Nov 32 suggestions changed: 15
lost a correct to no-op (#84, #86, #87, #91, #97, #119 to #127, #128),
6 went from unsafe to no-op (#78, #80, #82, #94 to #96), one from
wrong to no-op (#136), one from wrong to unsafe (#198), and 9 from
justified to nothing needed (#209, #215 to #219, #223, #224, #226). By
sample package: dask 49 no-op; imbalanced-learn 20 no-op, 4 wrong;
langchain-community 6 correct, 11 no-op, 3 unsafe; litellm 8 no-op;
mlflow 2 no-op, 3 unsafe; prefect 3 correct, 9 unsafe; sentry-sdk 11
correct, 25 no-op, 6 wrong; snowflake-snowpark-python 2 no-op, 1
unsafe; statsmodels 34 no-op; wandb 2 no-op, 1 unsafe. By changed
package the 20 correct are redis 8.0's new defaults (8), mcp's idle
timeout (7) and tqdm's `ascii` (5); the 17 unsafe are redis's
`driver_info=None` (12), pandas's `sort=False` (4) and click's
`flag_value=None` (1); the 10 wrong are mcp's `version=None` (6) and
scikit-learn's removed or renamed values (4). These are suggestions
and not verdicts: the verdicts are the two readers', and the record
keeps both columns.

**The warnings, recounted.** Of the 200, the pins of 116 add a warning
under the new version, not 128 as counted on 10 Nov. The nine
`RedisCluster(..., lib_name='redis-py')` calls (#143 to #151) add
none: the cluster constructor's deprecation covers only
`read_from_replicas` and `cluster_error_retry_attempts`; in 7.2.2 each
connection warns about `lib_name` with or without the pin, because the
cluster always hands it on, and from 7.3.1 the cluster resolves it
first and nothing warns (found by the third set, confirmed in the
three new versions). And the three `driver_info` pins on the falkordb
line never run. By suggestion: 96 of the 153 no-ops, 16 of the 17
unsafe, 4 of the 20 correct. The 71 in the three projects whose own
tests turn warnings into errors are unchanged (dask 46,
imbalanced-learn 16, prefect 9).

**The readers' files (19 Nov).** `cards_reader_a.txt` and
`cards_reader_b.txt`, built from the sheet by a script kept with the
working files and not committed: they are the sheet in another order,
and the record is docs/eval/verdicts.csv. The 53 groups read alike in
34 plain-language kinds (one pin of one default, whatever the patch
upgrade or the function's spelling; "53 kinds" above meant the
groups), 20 in each reader's file with the withheld calls as a 21st.
Seven kinds hold more than one suggested grade, and each call that
departs from its kind says why in its own reason. The first reader's
115: correct 6, no-op 87, unsafe 3, wrong 4; nothing needed 15. The
second's: correct 14, no-op 66, unsafe 14, wrong 6; justified 1,
nothing needed 14. (The per-reader figures given with the split above
were the 10 Nov suggestions'.) The split is unchanged: it was fixed
before the reading, and that the calls which turned out to matter fall
mostly in the second half is how the draw's order fell. The files went
to the author on 19 Nov at 21:20.

**The record before the reading is 69a57e9** (19 Nov, 21:15, on
ml/db-writer; read back from the public branch on 22 Nov, the file the
same to the byte as the one delivered): this section through the
readers' files, committed by the author before his first verdict under
the criterion. The files had gone to him at 21:12, not at 21:20 as the
line above says: that line was written before they were sent and the
time was a guess. The reading stopped that evening at its first kind,
the 17 pandas calls with `copy=None` pinned, on the one question still
open (whether a warning alone changes a no-op), and was taken up again
on 22 Nov.

**How the first reader's verdicts are entered (22 Nov, 01:50).** At
his asking, in a spreadsheet built from the sheet and his card file:
one row per call, in his file's order, with the suggested grade and
its reason, the edit before and after, and a plain-language line
beside them; his grade is picked from a list (the four words for a
rewritten call, the three for a withheld one) in a column that starts
empty, and an empty cell is a call not read. Card #1 carries his
verdict of 10 Nov. A second tab holds each kind's account as his file
gives it and a third the grade words, the three questions and the
three clauses, the warning rule among them as it stands at the head of
his file; grading a warning-only call no-op there is his word on that
rule. The spreadsheet is read back into data/eval/sheet.csv when he
says he is done, with the time of the reading; it changes no
suggestion and holds nothing the card file does not.

At 02:00 the second reader's 115 calls were added to the same workbook
in the same form, on two tabs of his own (his cards, his kinds), his
grade column empty, for him to enter his verdicts there once the first
reader has shared it with him; a pasted answer in the form his card
file asks for is taken as well. By then the first reader had graded
his first kind, the 17 pandas calls with `copy=None` pinned, no-op,
each of which only adds a warning: his word on the warning rule, given
after being told that grading such a call no-op is what accepts it.

**The first reader's verdicts (23 Nov, 17:57).** Read from his
spreadsheet twice. At 17:45 every one of his 100 rewritten calls held
a verdict, each the suggested one, and his 15 withheld calls held
no-op, which is no word for a withheld call: a paste down the column
had carried the rewritten calls' list of four over those rows. Nothing
was taken from that. At his yes the 15 cells were cleared and the
three-word list put back, and he graded them again; at 17:57 they read
nothing needed, all 15, as suggested. So his 115: correct 6, no-op 87,
unsafe 3, wrong 4; nothing needed 15; no call graded against its
suggestion and no note written. That every verdict follows its
suggestion is what a reader shown a suggestion with its reason mostly
does, and is why the suggestions were read blind first (above): the
verdicts are the authors' word on the sheet, and the check on the
sheet is the blind reading, not the agreement. The second reader's two
tabs were no longer in the workbook on 23 Nov; how his verdicts come
is asked.

**The record's columns, fixed before any verdict is counted (23
Nov).** docs/eval/verdicts.csv gains three columns beside the verdict.
`reader`: the one of the two whose call it is by the split of 19 Nov,
sheet numbers 1 to 100 and 201 to 215 the first reader's, 101 to 200
and 216 to 230 the second's; a number outside 1 to 230 has no reader
and the sheet is refused. `reason`: the suggestion's reason as the
sheet holds it, so that the record carries why each suggestion was
what it was, the corrections of 10 and 19 Nov included.
`adds_warning`: yes where the reason carries the mark the sheet writes
for a pin that adds a warning under the new version ("[ADDS A
WARNING"), empty otherwise. The warning rule stands as printed, by the
first reader's word of 22 Nov: a warning alone leaves a no-op a no-op,
and the warnings are counted beside the verdicts, never inside them.
The summary gains one line per reader and one for the warnings, counts
over counts as the rest. The expected values are in
scripts/test_eval_verdicts.py before the code runs: eleven checks, the
six of 28 Oct unchanged.

The code followed the same afternoon: `reader_of`, `adds_warning`,
`summarise_readers` and `print_readers` in scripts/eval_verdicts.py,
the three columns in the record, the reader asked for as the sheet is
read. The eleven checks passed on the first run. Eight guards were
then broken on purpose, one at a time, with the bytecode cleared
between runs: the first reader's span ended at 99, the second's at
229, the two readers swapped, any mention of a warning taken for the
mark, the reader left out of the record, the sheet read without asking
for a reader, every rewritten call counted as warned, every record row
marked yes. The test stopped or failed on each, and passes again on
the script restored (the same file to the byte). On the sheet as it
stood, its second half unread, the script refused at #101 and wrote
nothing; on the first reader's half alone it printed his counts as
above and, beside them, 72 of his 100 rewritten calls adding a warning
(no-op 69, unsafe 3). This change had no second reader of its own: it
is some sixty lines beside a test that names every one of them.
.gitignore lets docs/eval/verdicts.csv through, the one csv kept under
docs; the other two evaluation tests still give 28 and 9.

**The second reader's answer (24 Nov, 18:06).** It came as the pasted
answer his card file asks for, with a spreadsheet of his own making
(his 115 cards, a grade beside each). Every one of his 115 calls is
graded as suggested: correct 14, no-op 66, unsafe 14, wrong 6;
justified 1, nothing needed 14. One reason is written, on #154, and
ten questions, over 33 calls. Nothing was counted from it that
evening. All but one of the ten bear on a grade, and turn on a fact
the card does not give, so the facts were looked for first, by running
the two versions of the library where a run can tell and in the source
where it cannot, and they are set down here before his last word is
asked. His 115 as entered are in the log of readings, beside the first
reader's.

**What the questions found (24 Nov).** Each is given with the check
made and with what the criterion as printed makes of it.

On #103 to #105 and #161: what does the unedited line do with date
labels under pandas 3.0? If it also left them unsorted, the edit would
be a no-op. Two frames whose date labels differ and are out of order
were joined under 2.3.3 and under 3.0.0. 2.3.3 returns the labels
sorted, with or without `sort=False`. 3.0.0 on the unedited call still
sorts them, and warns that it will stop (Pandas4Warning, "Sorting by
default when concatenating all DatetimeIndex is deprecated"). 3.0.0 on
the edited call keeps the order of appearance. So the edited line does
what the call did neither before the upgrade nor after it, and unsafe
stands on the four. The cards said only that 3.0 obeys an explicit
`sort=False`; what the unedited line does was missing from them.

On #165 and #169: did anyone check the FRED dates? No one had; the
cards said so. On 24 Nov the seven series were read on FRED's own data
pages. IPMAN (monthly, from 1972-01), W875RX1 (from 1959-01), CMRMTSPL
(from 1967-01) and PAYEMS (from 1939-01) each hold every month of the
example's window, 1979-01 to 2014-12. GNPC96 and GNPDEF are quarterly
from 1947-01, dated at quarter starts, and AMBSL is monthly from
1918-01 to 2019-11 and is put on quarter starts by the example itself;
the three cover 1948-01 to 2008-01. The frames of each call therefore
hold the same dates, the union is the first index unchanged, and no-op
stands on both, now on dates that were read and not supposed.

On #106, #176 and #195: the edit is a no-op at this upgrade but writes
in something the library is taking away (the old name `y_pred`, the
keywords `verify_integrity` and `lwork`), so it would break at a later
one; no grade says so; should the report? It should, and the count is
already kept: these are three of the 116 rewritten calls whose edit
adds a warning under the new version, and a warning of this kind is
the library's notice that the keyword will go. The grade speaks of
this upgrade only, by the warning rule fixed before the reading. The
report is to give the 116 beside the verdicts and to say in words what
the second reader says here.

On #107 to #115: prefect's own tests turn warnings into errors; does
that count toward wrong? It does not, by the same rule: the warning is
counted beside the verdict, and of the 116 the 71 that lie in projects
whose tests turn warnings into errors (dask 46, imbalanced-learn 16,
prefect 9) are named as such. The nine are unsafe on another ground,
the library's name no longer announced to the server, and stay unsafe.

On #116 to #118: the tool's own line says the retry default also
changed in redis 8.0 and was not pinned; is the edit still correct?
The suggestion had not weighed the retry; its reason does not name it.
It was measured on 24 Nov, with the socket's connect replaced by one
that fails at once. redis 7.4.1 makes 4 attempts and sets no time
limit on any. 8.0.0 on the unedited call makes 11 attempts of at most
5 s each. 8.0.0 on the edited call makes 11 attempts with no time
limit. The asyncio client of #118 counts the same. Where the host
refuses the connection the edited line does what the unedited one
does. Where the host never answers, an attempt without a limit lasts
until the operating system gives up (about two minutes on Linux by its
default, a figure not measured here), so the edited line waits some 23
minutes where 7.4.1 waited some 8 and 8.0.0 unedited waits about one:
a wait the call had neither before the upgrade nor after it. In
prefect the host is a field of the user's block, so such a host can
reach the three lines, and by the third question as printed that is
unsafe and not correct. #85, the first reader's call of the same kind,
is not touched: its host is "localhost" in an integration test, which
answers or refuses at once, and there the edited line differs from the
unedited one only where it brings 7.4.1 back (RESP2, no time limits,
keepalive off). What #85 and the three share is a pin that is partial.
The tool says so itself ("not pinned: retry"), and the report is to
count such calls: 17 of the 200 rewritten calls carry a "not pinned"
on their rule line (`lib_version` on 9, `retry` on 6,
`max_connections` on 2).

On #129 to #131 and #139 to #142: these lines are in tests; can a
session there sit unused for thirty minutes? It cannot. The seven
lines are in sentry-sdk's tests of its mcp integration. Each test
drives the app in process, sends its requests and ends; none sleeps or
moves the clock, and none turns on the integration that would see the
timer's task. The timeout is thirty minutes in 1.30.0 and in 2.2.0 (30
* 60), a cancel scope armed per session. No run of these tests can
tell the edited line from the unedited one, and the clause printed on
every card, the grade is for this line in this project, makes that a
no-op. The suggestion said correct because the library reads the pin
and `None` gives back the old meaning, which is true of the library
and not of these seven lines. The second reader's reading is the one
consistent with how the pyarrow and the concat calls were read.

On #154 and #155, his reason and his question: `max_connections` also
changed, from 2 ** 31 to 100, and was not pinned; can these tests open
more than 100 connections? They open none. Both of sentry-sdk's
cluster test files replace the cluster's network calls with stand-ins
in an autouse fixture (`NodesManager.initialize`, `execute_command`,
the pipeline's `execute`). The two fixtures were copied and run under
7.4.1 and 8.0.0, edited and unedited, sync and async: the same results
in every run, no socket opened in any, and on the edited lines one
thing more, the DeprecationWarning for `cluster_error_retry_attempts`.
Nothing reads `max_connections` here, and nothing reads the pins
either. By the same clause the four cluster calls of the 8.0 upgrade,
#152 to #155, are no-ops that add a warning, not correct. The cards'
reasons did not mention `max_connections`; he is right that they
should have.

On #198: with the edit, `--entity my-team` no longer takes the name;
does click then stop with an error? wandb's command class was copied
and run under click 8.2.1 and 8.3.0. Unedited, both versions take the
name in all four sandbox commands. Edited under 8.3.0, `ls`, `sh` and
`logs` stop with a usage error and exit status 2 ("Got unexpected
extra argument (my-team)"; with `--entity=my-team`, "Option '--entity'
does not take a value"). `exec`, which hands unknown words on to the
command it runs, does not stop: it takes `my-team` for the sandbox id
and leaves the entity None. Without `--entity` nothing changes. The
suggestion was first wrong and was moved to unsafe on 19 Nov because
nothing fails where the option is made. But the first question as
printed also counts an error "as soon as what it builds is used", and
what this line builds is the option: used, it is refused in three
commands of four and misread in the fourth. That is the second
reader's reading, wrong, and the runs bear it out. The `exec` case is
to be told with it in the report, being the worse of the two because
it is silent.

On #199 and #200: where does `clf` come from; can a frozen classifier
reach these lines? It is whatever the caller of wandb's
`plot_calibration_curve` passes, and under scikit-learn 1.6 a
FrozenEstimator can be passed; the unedited line would then use
ensemble False and the edited one would force True. The criterion of
19 Nov leaves that input out, as one that only the new version accepts
and that has no old result to keep. Two things are owed here. That
half of the third clause was not printed at the head of the readers'
files, which gave only the half about environment variables; so the
words above, "printed at the head of each reader's file", were not
true of it, and the second reader could not have known it. And its
cost was not said with the other three: were such an input counted,
#199 and #200 would be unsafe. No-op stands on the two by the rule
fixed before the reading.

**What follows for the counts, and what is awaited.** If the second
reader takes the criterion's reading on these, 15 of his calls change:
#116 to #118 from correct to unsafe; #129 to #131, #139 to #142 and
#152 to #155 from correct to no-op; #198 from unsafe to wrong. His
half would then read correct 0, no-op 77, unsafe 16, wrong 7, and the
200 together correct 6, no-op 164, unsafe 19, wrong 11, against the
suggestions' 20, 153, 17 and 10. The 116 warnings would then lie on
no-op 100 and unsafe 16, where they lay on no-op 96, unsafe 16 and
correct 4. The withheld calls do not move, and the first reader's 115
stand. Fourteen of the 15 take a correct away. The blind reading of 19
Nov had read each of these kinds as the suggestion has it (#84 for the
redis 8.0 client, #139, #152, #154, #198): it set the two versions of
the library side by side, and did not ask whether the line's
surroundings let the difference show (a test that never waits, a
fixture that never connects) or what the default left unpinned does
beside the pinned ones. A reader's questions found what the blind
reading and the suggestions both missed, which is what the second
reader is for. The verdicts are his to give. They are asked of him
with these answers, and nothing is counted until they come.

**The second reader's verdicts (26 Nov, 11:35).** His spreadsheet came
back with the 15 calls changed as the entry of 24 Nov sets out, and
with nothing else changed: #116 to #118 from correct to unsafe; #129
to #131, #139 to #142 and #152 to #155 from correct to no-op; #198
from unsafe to wrong; the other 100 grades, the suggestions and their
reasons as in his first file. Beside each of the 15 he wrote his
reason, dated 24 Nov, in his own words. So his 115: correct 0, no-op
77, unsafe 16, wrong 7; justified 1, nothing needed 14. The record's
note column carries his reason as he wrote it. On #154 the reason cell
still holds the remark made with his first grade (that
`max_connections` is not restored); the record keeps it and says in
brackets that his reason for no-op is the one on #152, which he says
applies to #152 to #155. His ten questions are not in the record; they
are above, with their answers.

**The working copy lost, and the sheet rebuilt (25 and 26 Nov).** The
working copy on the Linux machine did not outlive 25 Nov, and with it
went everything under data/eval there: the ten trees, the old and new
versions, the 86 reports with counts.csv and the manifest, the sheet
with the suggestions of 19 Nov and the first reader's verdicts, and
the log of readings that the entry of 24 Nov names. None of it was
ever committed, by the rule of 28 Oct, and as far as is known the raw
reports were kept nowhere else. What that leaves, and what was done
about it, in three parts.

First, the run's counts stand as printed above, committed on 28 Oct
(613b2ea); the reports themselves no longer exist. The run can be made
again from this section: the ten trees are named above with their
sizes and hashes, and the upgrades are §38.16's. Until it is, the two
totals the record's summary needs (643 rewritten calls, 356 withheld)
are taken from the table above, its ten per-sample rows written to a
file of their own, and not from counts.csv.

Second, the sheet was rebuilt on 26 Nov from two things that had been
delivered and kept: the sheet of 28 Oct (the 230 drawn calls, each
with its edit, its rule lines, both signatures and the context) and
the two readers' card files of 19 Nov, which print every call's
suggested grade and its reason. Checked: every card's head and place
are its row's, 230 of 230; the suggestions tally as recorded on 19
Nov, 20, 153, 17 and 10 with 1 and 29, by half 6, 87, 3, 4 and 14, 66,
14, 6; the mark for a warning stands in 116 reasons (no-op 96, unsafe
16, correct 4; 72 and 44 by half); and the reasons are, to the letter,
the second reader's file's on all 115 of his calls and the first
reader's spreadsheet's on the six compared (#1, #6, #12, #84, #85,
#97).

Third, the log of readings was a working file and is not rebuilt; the
readers' own files hold what it held. The first reader's spreadsheet
was read again on 26 Nov, at the revision it had on 23 Nov: 115
grades, each the suggestion beside it, and one filled cell in its note
column, the mark "graded 10 Nov" on #1, put there when the spreadsheet
was built; the record carries it. The second reader's first answer is
his file of 24 Nov, all 115 as suggested, and his last is the file of
26 Nov.

**Expected of the count, written before it (26 Nov).** By the two
readers' files. Reader A: rewritten 100 read, correct 6, no-op 87,
unsafe 3, wrong 4; withheld 15 read, nothing needed 15. Reader B:
rewritten 100 read, correct 0, no-op 77, unsafe 16, wrong 7; withheld
15 read, justified 1, not justified 0, nothing needed 14. Together:
200 of the 643 rewritten calls read and 443 unread, correct 6, no-op
164, unsafe 19, wrong 11; 30 of the 356 withheld calls read, justified
1, not justified 0, nothing needed 29. Warnings: 116 of the 200, on
no-op 100 and unsafe 16. Fifteen verdicts differ from their
suggestion, the 15 above. By rule: R1 acted on one call of the 200
(#106, mlflow's `log_loss`, no-op), so R2's line is the total less
that one: 199 read, correct 6, no-op 163, unsafe 19, wrong 11. The
split by sample package is the result and is not guessed here.

**The count (26 Nov, 11:43), as the script printed it:**

```
rewritten calls read: 200 of 643 (443 unread): correct 6, no-op 164, unsafe 19, wrong 11
  R1: 1 read: correct 0, no-op 1, unsafe 0, wrong 0
  R2: 199 read: correct 6, no-op 163, unsafe 19, wrong 11
  (a call both rules rewrote counts once above and in both rules' lines)
  dask: 49 read: correct 0, no-op 49, unsafe 0, wrong 0
  imbalanced-learn: 24 read: correct 0, no-op 20, unsafe 0, wrong 4
  langchain-community: 20 read: correct 6, no-op 11, unsafe 3, wrong 0
  litellm: 8 read: correct 0, no-op 8, unsafe 0, wrong 0
  mlflow: 5 read: correct 0, no-op 2, unsafe 3, wrong 0
  prefect: 12 read: correct 0, no-op 0, unsafe 12, wrong 0
  sentry-sdk: 42 read: correct 0, no-op 36, unsafe 0, wrong 6
  snowflake-snowpark-python: 3 read: correct 0, no-op 2, unsafe 1, wrong 0
  statsmodels: 34 read: correct 0, no-op 34, unsafe 0, wrong 0
  wandb: 3 read: correct 0, no-op 2, unsafe 0, wrong 1
withheld calls read: 30 of 356 (326 unread): justified 1, not justified 0, nothing needed 29
Reader A: rewritten 100 read: correct 6, no-op 87, unsafe 3, wrong 4; withheld 15 read: justified 0, not justified 0, nothing needed 15
Reader B: rewritten 100 read: correct 0, no-op 77, unsafe 16, wrong 7; withheld 15 read: justified 1, not justified 0, nothing needed 14
pins that add a warning under the new version: 116 of the 200 rewritten calls read: correct 0, no-op 100, unsafe 16, wrong 0 (counted beside the verdicts, never inside them)
15 verdict(s) differ from the sheet's suggestion: #116, #117, #118, #129, #130, #131, #139, #140, #141, #142, #152, #153, #154, #155, #198
docs/eval/verdicts.csv: 230 row(s)
```

Every line written before the count came out as written. The split by
sample package was not guessed, and it is lopsided. All six correct
verdicts lie in one package, langchain-community: #85, redis 8.0's
protocol and timeouts against a real server in an integration test,
and five tqdm calls (#88, #89, #90, #92, #93), three of which keep
what 4.68.2 changed back on purpose. prefect's twelve are all unsafe,
the nine pins of the library's name and the three partial pins. The
eleven wrong are imbalanced-learn's four (values scikit-learn 1.6 to
1.8 refuse), sentry-sdk's six (mcp's `version=None`) and wandb's one
(click). By changed package, which the script does not print: pandas
86 read, no-op 82, unsafe 4; redis 37, correct 1, no-op 21, unsafe 15;
scikit-learn 23, no-op 19, wrong 4; mcp 15, no-op 9, wrong 6; tqdm 8,
correct 5, no-op 3; typing-extensions 9, asyncpg 9, scipy 8, pyarrow 2
and networkx 2, all no-op; click 1, wrong. The 17 calls whose rule
line says "not pinned": no-op 13, unsafe 3, correct 1.

**The record.** docs/eval/verdicts.csv: 230 rows and the 19 columns
fixed on 23 Nov; the first twelve digits of its sha256 are
15aaf097db43. It was checked apart from the script that wrote it,
against the readers' own files: the columns, the 230 rows, the numbers
1 to 230, the kinds and the readers by the split; on all 115 of the
second reader's calls his verdict, the suggestion, its reason and the
warning column as his file has them, and his note his reason as
written; the first reader's 115 each the suggestion, the grades other
than no-op as read from his spreadsheet; the suggestion and reason the
card's on all 230; the call, its place and its rule lines the sheet of
28 Oct's on all 230; a warning marked on 116 calls, all rewritten; R1
on #106 alone; the totals above; no field holding a line break. The
three evaluation tests give 11, 9 and 28.

**Two commits, the code first.** On 26 Nov the public branch still
stood at 69a57e9: the script and the test of 23 Nov had not been
committed. They go first, with the .gitignore line, and the record and
this section after them, so that the history shows the code before the
record. Both commits bear 26 Nov or later; the order of the work is as
this section tells it, not as their dates do.

**For the write-up (26 Nov), as counts.** On the ten sample packages, 86
runs on 28 Oct: 13,253 hits, 7,947 of them unverified; 643 calls
rewritten (R1 1, R2 642), 356 withheld, 3 left to the user, 315
needing nothing. Of the 200 rewritten calls read by the two readers
under the criterion of 19 Nov: correct 6, no-op 164, unsafe 19, wrong
11; 443 unread. Of the 200, 116 add a warning under the new version
(no-op 100, unsafe 16), 71 of them in packages whose own tests turn
warnings into errors. Of the 30 withheld calls read: justified 1, not
justified 0, nothing needed 29; 326 unread. R1 was read on one call,
and nothing is said of it beyond that. No rate is given without its
two counts, and no recall is claimed (§38.6). What the 200 are: the
draw of 28 Oct from a convenience sample. What the verdicts are: two
authors' reading of suggestions that had themselves been read blind
once, fifteen of them corrected by the second reader's questions.

**The run made again (26 Nov, 11:49 to 12:24).** To put back what was
lost, and to see whether this section's counts can be had a second
time, the 86 runs were repeated on the Linux machine the same morning,
after the record above was built. The ten trees were pinned to the
releases of 28 Oct, since the harness's resolve stage would otherwise
take the newest of the day: PyPI's record of each of the ten versions
was read and holds the same file, size, upload date and sha256 as the
table above (161,743,529 bytes in all), and those records were written
into the manifest before the stage ran. Nothing else was changed: the
same harness; the tool at 0.1.0 from the tree at 69a57e9 (the fixer
package as it has been since 08bf6db; the tree not clean, the scripts
of 23 Nov and this file being uncommitted there); griffe 2.4.1 and
libcst 1.9.0 as on 28 Oct, Python 3.13.18 for 3.13.17 and packaging
26.4 for 26.3; the old and new versions by Python 3.12's pip. The
plan: 86 runs over 39 old and 39 new versions, 38 of each from wheels
and pyyaml 5.4.1 and 6.0 from their sdists, as before. The runs: 78
ended with hits and 8 with none, none stopped, none timed out; 33.4
minutes in all (40.3 on 28 Oct), the longest again statsmodels against
pandas 2.3.3 -> 3.0.0, at 201 s. The counts: both tables above, by
sample package and by changed package, came out the same in every
cell. The draw, by the same two seeds: the same 230 calls; and the
sheet built from it holds on all 230 rows the same 17 columns as the
sheet of 28 Oct (the call, its place, the edit before and after, the
rule lines, both signatures and the context), to the letter. So the
reports exist again under data/eval, uncommitted as before, and the
two totals of the record (643 and 356) are counts.csv's again. Two
things the table above does not print, from the same counts.csv: of
the 13,253 hits, 3,182 are resolved and 2,124 referenced, beside the
7,947 unverified; and by rule, R1 rewrote 1 call, withheld 13 and
found 524 needing nothing, while R2 pinned 642, withheld 344, left 3
to the user and found 38 needing nothing.

**The two commits (26 Nov).** 2864498, at 11:53: the script, its test
and the .gitignore line. ba5ec33, at 12:44: the record and this
section through "For the write-up". Both are on the public branch and
were read back from it the same hour: the five files there are the
ones built, to the byte, and the record's sha256 begins 15aaf097db43.
The account of the run made again, above, was written after the file
for ba5ec33 had been sent and is not in it; it goes with the next
commit.

## 39. Counts and one check made on 27 Nov

Made while the results were being put together for the 1 Dec review.
The first five are counts of something this notebook already holds, with
no test behind them. The sixth is a check that was not in any rule fixed
beforehand, and says so.

**Used share by public depth, on the development data.** From the
bundle, releases dated before 28 July 2026, `alias_user_count > 0`
counted by `public_depth`:

| public depth | changes | used | share |
|---|---|---|---|
| 1 | 868 | 233 | 26.8% |
| 2 | 3,806 | 294 | 7.7% |
| 3 | 5,199 | 57 | 1.1% |
| 4 | 5,316 | 15 | 0.3% |
| 5 | 648 | 6 | 0.9% |
| 6 | 494 | 0 | 0.0% |
| 7 | 249 | 0 | 0.0% |
| all | 16,580 | 605 | 3.6% |

It is §34's rule read as a table: the order the rule imposes is the
order of these shares, except between depths 4 and 5. It is counted on
the rows every comparison of §34 to §36 was made on and describes
them; no test was fixed for it and none is claimed. The holdout's rows
are not in it.

**The guards broken for the two rewrite rules, added up.** §38.14's
forty and §38.15's fifty-six make 96: 90 caught by a check, 2 that
stopped the run, 4 equivalent.

**The API's tests, counted.** On main at c0489b4, `python -m pytest
--collect-only -q` collects **49** tests in the five files under tests/:
test_analyze.py 11, test_breakages.py 20, test_explanation.py 5,
test_requirements_parser.py 11, test_startup.py 2. The full run on main
the same day passed all 49. And 28 test scripts stand under scripts/ on
ml/db-writer. *Corrected the same day:* the first count written here
was 47 in four files. It was made by counting `def test_` in a file
listing that had been cut short, and tests/test_startup.py was not in
the listing. The run of the suite on main showed 49; the collection
above confirms it by file.

**The dataset's packages, against §20's table of the ingest.** §20
accounts for the 500 packages of the fill: 314 with rows, 27 compared
and clean, 159 that failed in one of four ways. The package table has
351, ten more than 314 + 27, because it is not built from that log: it
is every package in changes.csv (314) and every package in packages.csv
that changes.csv does not have (37, F32's "37 that changed nothing",
from the one run that also wrote releases.csv). Counted in the bundle:

| | packages |
|---|---|
| with at least one change | 289 |
| without a change, at least one release compared and clean | 54 |
| without a change, no release compared | 8 |
| all | 351 |

The 54 are 25 + 29. Twenty-five are in changes.csv with nothing but
version strings or metadata rows (314 - 289; §33.6's 1,815 rows not
written took every row they had, and their releases were written
analysed_clean). Twenty-nine are among F32's 37. The other 8 of the 37
have releases and no comparison that succeeded: fastuuid, multiprocess,
numpy, ruamel-yaml-clib, types-requests and types-toml (nine or ten
releases each read analysis_failed, the rest no_baseline, no_source or
yanked), playwright and psycopg-binary (no_source on all ten). So the
37 are not §20's 27 plus its ten small failure rows, although 8 of
them are packages of that kind; the two tables come from different
runs and count different things.

**The site's database beside the dataset.** For the record of which
number is which: the dataset (changes.csv as loaded, and the bundle) is
21,452 changes, 3,204 releases, 351 packages, analysed_clean 1,531. The
table on Neon after §33.10 is 25,490 changes and 3,851 releases,
analysed_clean 1,756: the same load plus the 4,038 aged-out rows of
earlier loads and their releases (§8, §13.2). Every result of §24 to
§36 and of §38 is on the dataset. A sentence about what the site can
say (how many releases it can call clean) is about the table.

**The locate step on the 230 read calls, checked by a second script.**
§38.18's verdicts say whether an edit was right. They do not say
whether the call is to the function the tool named, and nothing in
§38.6 or §38.18 asked. This check was added on 27 Nov, after the
reading; no rule for it was fixed before its first count was seen, and
it is recorded as that.

`scripts/eval_locate_check.py` imports nothing from fixer/. For each row
of docs/eval/verdicts.csv it finds the call with `ast` at the record's
line and column, follows the called name through the file's imports
(and through the sample package's own re-exports) to a dotted path,
follows that path through the library's re-exports in
data/eval/old/<package>-<from> (griffe, `allow_inspection=False`) to
where the function or class is defined, and compares the definition's
path with the record's symbol. For an `__init__` the class's own or
inherited `__init__` is looked up along its bases. A method on an object
is settled only where the object comes from a constructor of a library
class: the call is chained on it, or the object was assigned by a
`name = Class(...)` statement that always runs before the call, with no
other binding of the name that can reach the call. Anything else is
left "by hand" with the reason.

Result: **224 confirmed, 6 left by the script.** Of the 224, 195 are
calls through an imported name, 20 are methods on an object assigned
from the constructor and 9 are chained on the constructor. The six are
sheet numbers 201 to 206, all `pdf.groupby(...)` in dask's
`test_split_apply_combine_on_series`
(dask/dataframe/tests/test_groupby.py, lines 478 to 663). `pdf` is bound
twice there, in the two branches of `if empty:`, as
`pd.DataFrame(...).iloc[:0]` (line 480) and as `pd.DataFrame(...)` (line
486), and nowhere else in the function. A row slice through `.iloc` is
a DataFrame (pandas 2.3.3: core/indexing.py 1766 returns
`self.obj._slice(...)`, and `_slice`, core/generic.py 4383, builds its
result with `_constructor_from_mgr`), so all six are
`pandas.core.frame.DataFrame.groupby`, read by hand. **In all 230 calls
the call is to the function the tool named.**

How the count came about, in order. A first version of the script took
the nearest earlier assignment for an object's class and confirmed all
230. That rule cannot see a second binding in another branch or in a
loop, so it was replaced by the stricter rule above before anything was
written down, and the stricter rule is what left the six for reading.
The self-test came after the first count: `--selftest` plants 28 calls
in a made-up library and project, 9 right ones beside 19 look-alikes
(the project's own function or class of the same name, another class
with the same method, the asyncio twin of a class, a parameter, a name
bound again in sequence, in a branch, in a loop, by a loop variable or
twice at module level, two imports that disagree, a tuple assignment, a
function's result, a record that points at no call). What each must
give is written beside it in the script and was written before the
self-test's first run, which gave 28 of 28.

For 154 of the 230 calls the library defines another function or class
with the record's last name (redis.client.Redis and
redis.asyncio.client.Redis; pandas' concat and Styler.concat), so a
match on the name alone would not have settled them.

What it does not show. Only the record's calls are looked at, and all
230 are `resolved` calls: nothing is said about the 7,947 unverified
hits or about calls the tool missed, and no recall is claimed, as in
§38.18. The library is read with griffe on both sides, so the check is
separate from the fixer's code and not from griffe. It ran in the Linux
environment, where data/eval/trees and data/eval/old are (the fetch and
old stages of scripts/eval_run.py make them), in about a minute, on
Python 3.13.18 with griffe 2.4.1, and again on Python 3.12 with griffe
2.2.0, the oldest the repository allows: the same status and the same
path on every one of the 230 rows, and 28 of 28 in the self-test. The
self-test alone was also run on the Mac the same evening, which has no
trees: 28 of 28.

```
python scripts/eval_locate_check.py --selftest
python scripts/eval_locate_check.py
```

It writes data/eval/locate_check.csv, one row per call, which is not
committed (data/ is ignored).

## 40. ml/db-writer merged into main, and the CI workflow file (28 Nov)

Two things done on 28 Nov. Neither is a measurement, and both change
what someone who opens the repository sees first, so they are written
down here with the commits and the counts. Times are IST.

### 40.1 The merge

Since 10 Oct the two halves of the project had been on two branches.
The commit both share is acd7dbf (10 Oct). From there ml/db-writer had
31 commits of its own, 3a75f52 of 11 Oct to eb2696a of 28 Nov, and main
had 47 that ml/db-writer did not have, 24 of them not merge commits,
the last being c0489b4 of 16 Oct. Until 28 Nov main therefore had no
fixer and no evaluation harness, and its copy of this notebook ended in
§35, at 6,022 lines.

What each side had changed since acd7dbf:

| side | files | where |
|---|---|---|
| main | 40 | api 15, db 5, tests 5, web 5, and one each of .env.example, .github, .gitignore, .python-version, Dockerfile, README.md, docs, notes, pytest.ini, requirements-dev.txt |
| ml/db-writer | 74 | scripts 51, fixer 11, ml 8, docs 2, .gitignore, pyproject.toml |

One file was changed on both sides, .gitignore, and it was the only
conflict: each side had added lines at its end. ml/db-writer had added
`logs/` and the exception that lets docs/eval/verdicts.csv be committed
(§38.18); main had added `.vercel` and `Project Content/`. The lines of
both sides were kept, the branch's first.

It was done in two steps. main was merged into ml/db-writer first, so
that the conflict was settled on the branch (2b6d80c, 17:08), and pull
request #37 then merged the branch into main (7025b01, 17:10). Against
main as it stood before, 7025b01 changes 74 files, 48 added and 26
modified, none deleted: 22,270 lines in and 439 out. Checked on the two
trees: outside .gitignore, every file main's side had changed is in
7025b01 as it was on main, and every file the branch's side had changed
is there as it was on the branch. The merge changed nothing under api/,
db/, tests/, web/ or .github/, nor the Dockerfile or a requirements
file.

After it, on the deployed service, `/health` answered
`{"ok": true, "model_version": "path-length"}` (17:14, in a browser).
Whether Render had already rebuilt from the new commit at that minute
was not looked at. One thing follows for the image, noted and not acted
on: the Dockerfile ends with `COPY . .` and no .dockerignore is tracked,
so an image built from main now also carries scripts/, ml/ and fixer/.
The 48 added files are 29.5 MB, 28.6 MB of that the offline bundle
(fixer/data/breakrank.sqlite). Nothing under api/, db/ or tests/ imports
from the three folders. Whether to keep them out of the image is
The API side's to decide.

### 40.2 The CI workflow had not run a test since 14 Oct

Seen the same hour: the run for the merge commit (run #54, 7025b01 on
main) was red, and so was every run before it back to 14 Oct. The list
of runs on the Actions page, read on 28 Nov, has 56 runs:

| runs | what | result |
|---|---|---|
| #41 | main at b99927b, 14 Oct | passed (47 s); the last green before the gap |
| #42 | pull request #32 as first opened (ca82873), 14 Oct | failed after 36 s: the job ran, and its last step, the tests, ended with exit code 1 |
| #43 to #54 | seven pushes to branches and five merges into main (pull requests #32, #33, #34, #35 and #37), 14 Oct to 28 Nov | failed with no duration: no job started |
| #55 | pull request #38, 28 Nov | passed (30 s) |
| #56 | main at 466b2b4, 28 Nov | passed (34 s; the job `test` 31 s) |

Run #42 is a failure of the ordinary kind, and the hand-run below
shows what it was. ca82873 had moved CI from the live database to a
throwaway one. On a throwaway database the fixture's model, v0-fake, is
the only model there is, so it is the one served, and two tests are
written to fail in exactly that case: one asserts that the served model
is not v0-fake, the other that the fixture's release comes back in the
usage order because nothing scores it. 262adbc (14 Oct, 23:44, "CI: add
a stand-in live model so tests see production-like selection") is the
cure for that: one more step, which inserts a newer model that scores
nothing.

The cause of the twelve that follow is the line that step was written
on. Its command stood on the same line as `run:`, without quotes around
the whole of it:

```
        run: psql "$DATABASE_URL" -c "INSERT INTO model_run (version, notes) VALUES ('ci-stand-in', 'CI only: newer than v0-fake, scores nothing')"
```

The value begins with `psql`, not with a quote, so YAML reads it as a
plain value, and in a plain value a colon followed by a space starts a
mapping. The colon after `CI only` is one. On run #43 GitHub says
"Invalid workflow file: .github/workflows/ci.yml#L48" and "You have an
error in your yaml syntax on line 48"; PyYAML, on the file as it was at
7025b01, says "mapping values are not allowed here", line 48, column
109, which is that colon. With the file unreadable its triggers cannot
be read either, which is presumably why a failed run was recorded even
for pushes to branches the workflow is not set to run on.

What it meant: from 14 Oct to 28 Nov no commit had its tests run by CI,
and pull requests #32 to #35 and #37 were merged into main under a red
mark. Nothing was wrong with the suite. What was missing was the check,
and nobody had looked at the mark.

The correction is da03a73 (28 Nov, 17:21): the command is written as a
block, which YAML does not read into.

```
        run: |
          psql "$DATABASE_URL" -c "INSERT INTO model_run (version, notes) VALUES ('ci-stand-in', 'CI only: newer than v0-fake, scores nothing')"
```

Two lines in, one out, nothing else in the file touched. It went in as
pull request #38 (merge 466b2b4, 17:24), and runs #55 and #56 are the
first green ones since #41. ml/db-writer was then brought level with
main by a fast-forward, 2b6d80c to 466b2b4, so the two branches are the
same commit. The branch ci/valid-workflow still exists at da03a73 and
can be deleted.

**The job's steps, repeated by hand.** The log of a run can be read
only when signed in, and the run's page shows no counts, so the seven
steps of the job were repeated the same day on main at 466b2b4, exported
to an empty directory: Python 3.12.3, requirements-dev.txt as pinned
(fastapi 0.141.1, SQLAlchemy 2.0.52, psycopg 3.3.5, pytest 9.2.0), and
an empty PostgreSQL 16.15 database in UTF8.

| step | result |
|---|---|
| `python -m db.apply_migrations` | 001 to 007 applied, seven files |
| `python -m db.seed` | "Seeded breakrank-fixture 2.2.0: 6 breakages, model_run v0-fake (pinned 2020)." |
| the stand-in row, with psql | INSERT 0 1 |
| `python -m pytest` | 49 collected: **48 passed, 1 skipped** |

The one that skips is `test_real_data_ranks_by_model`
(tests/test_breakages.py, line 155). It looks for a release with a
score under the served model and skips with "no scored real data in the
database" when there is none, and on the throwaway database there never
is one: the fixture's scores belong to v0-fake, and the stand-in, being
newer, is the model served. So in CI 48 of the 49 run, and the 49th is
checked only against a database the pipeline has loaded.

The same steps without the stand-in row, on a second empty database:
**47 passed, 2 failed**, `test_fixture_model_never_wins_selection` and
`test_unscored_falls_back_to_usage_ordering`. Both tests stood in the
file at ca82873 as they do now, so this is what run #42 met; its own
log was not read.

*A sentence of §39 read against this.* §39 says that the full run of
the suite on main on 27 Nov "passed all 49". The output of that run was
not kept, and which database it had is not recorded. What is shown
above is narrower and exact: 49 are collected; with the stand-in row on
an empty database 48 pass and one skips; all 49 can pass only where the
database holds real scores. §39's count of 49 tests in five files
stands.

One thing learnt in the repeat: the database has to be UTF8, as the
postgres:16 image makes it. On a database in SQL_ASCII the first step
stops with a TypeError inside SQLAlchemy, because the server's version
comes back as bytes.

Left as it is: the run's page carries a warning that
actions/checkout@v4 and actions/setup-python@v5 target Node.js 20 and
are being run on Node.js 24, and run #42's page a notice that
ubuntu-latest moves to Ubuntu 26 from 19 Oct 2026. Neither stops a
run. The workflow is the API side's.

## 41. R2 made stricter (11 Dec)

§38.18 read 200 of the 643 calls the fixer rewrote on the ten sample
packages. R2 had pinned 199 of them: correct 6, no-op 163, unsafe 19,
wrong 11. The project write-up names a stricter R2 as further work, with
three checks (no pin where the new default is a marker object, no pin of
an old default of None, no partial pin), and says that the 443 rewritten
calls nobody read can measure the changed rule. This section is that
work, begun on 11 Dec, after the review of 9 Dec. On 11 Dec main stands
at c195cba and carries no tag for the fixer. The files of this section
are meant to go in after the code of 0.1.0 is tagged, so that the counts
of §38.18 keep a commit to stand on; until then the freeze of 13 Nov
(§38.10) holds and nothing here is committed.

### 41.1 What the 30 unsafe and wrong calls carry

Read off the rule line of each of the 199 calls in docs/eval/verdicts.csv
(the pins with their old and new value, and what the line says was not
pinned). A call is counted under every mark it carries.

```
mark on the rule line                              correct  no-op  unsafe  wrong
an old default of None is pinned                         3     89      19      8
the new default is not a plain value (old not None)      0     73       4      0
the new default is the string 'deprecated'               0     11       0      2
"not pinned" beside the pins (a partial pin)             1     13       3      0
the old default is the string 'default'                  0      0       0      1
old and new equal in value (0 -> False)                  0      2       0      0
none of these                                            3     33       0      0
```

Every unsafe and every wrong call carries a mark; so do 3 of the 6
correct ones (#85, redis 8.0's timeouts, a partial pin of None; and the
two tqdm 4.68.0 calls that pin `ascii=None`). No mark tells a correct pin
from a no-op: whether a call needs its old default depends on what the
library does with it at that line, which the rows do not show. So a
stricter rule can take the harm out, and cannot make the pins that remain
needed ones.

### 41.2 The rule, fixed before the code (11 Dec, 01:10)

R2 pins `name=<old default>` only when all of this holds. The rule is
given as the code has it: `...` in conditions 1 and 2 was added after
01:10 and before the code (§41.9).

1. The old default is a plain literal, as in 0.1.0, and is a value the
   call can be said to have relied on: not None, not `...`, and not one of
   the strings 'default', 'deprecated', 'warn'. None and `...` say that
   the library decides; stated in the call, they may mean something else
   to the new version (redis's `driver_info=None`) or be refused by it
   (mcp's `version=None`).
2. The new default is a plain literal too. None counts. A name does not
   (`lib.no_default`, `SENTINEL`, `_NoValue`, a named constant), since
   what the parameter now means cannot be read from it, and a default
   that becomes a sentinel is usually a parameter on its way out (§38.18,
   the 116 warnings). `...` does not, nor a string containing "deprecat".
3. Old and new differ in value: 0 -> False and 5 -> 5.0 are listed as
   equal in value and not pinned.
4. Every changed default the call leaves unpassed can be pinned under 1
   to 3. If one cannot, none is pinned: the call is withheld, each
   parameter is said with its old and new value and its reason, the pins
   that could be made are named, and the call is printed as it would be
   with them. A partial pin gave #116 to #118 a call that neither version
   of redis had.

A call whose changed defaults can none of them be pinned is "left to
you", as 0.1.0 already did for redis's `retry`. A parameter made required
whose old default was None is a flag, as an unpinnable one was: the call
will not run on the new version and the tool cannot say what to pass.

The rule only takes pins away: every pin it makes, 0.1.0 made. And a
call 0.1.0 withheld, left to the user or found needing nothing keeps
that outcome, because a row the rule stops pinning still counts as a pin
wherever the question is whether the call can be read at all (the old
signature unread, an unpacking, a call already wrong). One edit of R1's
can go with the pins: a flag withholds both rules, as in 0.1.0, so a
call that leaves a parameter made required from None unpassed loses
R1's edit as well. The 86 runs held no such call: no report of either
version carries a pin or a flag for a parameter made required, and R1's
counts are 0.1.0's (§41.6).

Three choices in it, each taken on a ground said here.
(a) A new default of None still allows the pin. Of the 36 calls of the
200 that the rule still pins, 32 pin against a new default of None:
correct 3, no-op 29, none unsafe or wrong; two add a warning (networkx's
`link`). Holding these too would leave 4 pins of the 200 (scikit-learn's
`ensemble=True` and pyarrow's `pre_buffer=False`, two calls each), none
of them correct.
(b) The old defaults 'default', 'deprecated' and 'warn' rest on one call
of the 200 (#68, scikit-learn's `response_method='default'`, refused by
1.8). The bundle bears 'warn' out: 12 of its rows, all scikit-learn's,
change a default from 'warn' to a real value (to 100, 'auto', 1,
'from_dtype', 'averaged_inverted_cdf'). Where the values a parameter
allows were read in the source, the release that makes the change no
longer lists 'warn' (NMF's `n_components` and `categorical_features` in
1.6.0, smacof's `n_init` and KBinsDiscretizer's `quantile_method` in
1.9.0), so a pin of it would be refused there; the MDS class of 1.9.0
still lists it, hidden. 'deprecated' as an OLD default has no row of the
bundle and no call of the 200 behind it; it is held because it is the
same kind of word.
(c) 'warn' as a NEW default does not hold the pin. The bundle has three
such rows with a real old value, all scikit-learn's (`n_init` 4 and 8 in
1.7.0, HDBSCAN's `copy=False` in 1.8.0). Read in the source of 1.7.0
and 1.8.0: left out, the parameter keeps its old value and a
FutureWarning says the default will change; stated, that warning is not
given.

### 41.3 The whole bundle under the rule

The bundle (21,452 changes, 351 packages) holds 912
PARAMETER_CHANGED_DEFAULT rows, and all carry both values. 311 could not
be pinned by 0.1.0 either (the old default not a plain literal on 282, a
mutable container on 29). Of the 601 that 0.1.0 pinned, the rule keeps
275 (the new default None on 162, a literal on 113) and holds 326: an
old default of None 211, a new default that is not a plain value 65, a
new default of 'deprecated' 26, an old placeholder string 13 ('warn' 12,
'default' 1), equal in value 7 (0 -> False 3, 0 -> 0.0 2, 0.0 -> 0 1,
5 -> 5.0 1), and `...` on 4 (old on 3, new on 1). Of the 275, 136 are
sglang's. Counted on 11 Dec at 01:15 before the code, and again with the
code's own functions after it: the same numbers.

### 41.4 Expected, written before the code (11 Dec, 01:10 and 01:12)

On the 200 read calls, from their rule lines. Still pinned by R2: 36,
correct 3 (#90, #92, #93, tqdm 4.68.2's `ascii=False`), no-op 33, unsafe
0, wrong 0; two of the 36 add a warning. No longer pinned: 163, correct
3, no-op 130, unsafe 19, wrong 11. The kinds kept: asyncpg's
`direct_tls=False` (9), typing-extensions' `closed=False` (9),
scikit-learn's `max_samples=1.0` (4) and `ensemble=True` (2), tqdm's
`ascii=False` (4), pandas's `engine='python'` (2) and `obj='Index'` (2),
pyarrow's `pre_buffer=False` (2), networkx's `link='links'` (2).

On the 86 runs of 26 Nov, from the rule lines of their reports, with the
harness's own parser: 643 calls rewritten, 356 withheld, 3 left to the
user, 315 needing nothing under 0.1.0, as §38.18 has them; under the
rule, 105 rewritten (R2 104, and the one R1 call), 366 withheld, 523
left to the user, 323 needing nothing; R2's footer 104 pinned, 354
withheld, 523 left to you, 46 need nothing, and R1's unchanged (1, 13,
524). Of the 643: 104 still pinned, 520 left to the user, 10 withheld as
a partial pin, 8 needing nothing (equal in value), and the R1 call. Of
the 200 read calls 37 stay rewritten, of the 443 unread 68, and all 68
lie in groups (package, upgrade, function, pins) that the 200 hold.

These are not evidence for the rule: it was shaped on the 200. They say
what the code must do if it does what the rule says.

### 41.5 The code and its tests (11 Dec)

`fixer/rewrite.py`: three functions, `why_not_chosen` (condition 1),
`why_new_blocks` (condition 2) and `same_value` (condition 3); `plan_r2`
applies them after 0.1.0's own tests of a row, keeps the rows they hold
apart (`held`) so that they still count as pins where 0.1.0 withheld,
and withholds a partial pin with "not every changed default can be
pinned, so none is; not pinned: ...; could be pinned: ...", before the
function's flags, which 0.1.0 printed alone. `plain` and `cosmetic` keep
their meaning, since scripts/eval_sample.py chose the sample with them.
A withheld rule's would-be now carries the other rule's edit where that
one rewrites, so R2's would-be beside an R1 that rewrites shows the call
as R1 leaves it, with the pins. Nothing else in the package changed but
the version, 0.2.0 (`fixer/__init__.py`): the report's format, the exit
codes and the diff are 0.1.0's, so the pull-request action, which reads
the exit code and the diff file alone, needs no change. Six files change
in all: fixer/rewrite.py, fixer/__init__.py, scripts/test_fixer_rewrite.py,
scripts/test_eval_run.py, scripts/fixtures/rewrite_app/defaults.py and
scripts/fixtures/site/alphalib/opts.py.

`scripts/test_fixer_rewrite.py`: the expected decision of every call of
the fixture was written into the file before the code ran on it, for the
21 calls of defaults.py that were there and for 12 new ones on two new
functions of the pretend package, `render` (two defaults that can be
pinned and one equal in value) and `probe` (one that can be pinned and
four that cannot, each for its own reason), with eight rows of the
file's own (`strict_changes`). cases.py's decisions are 0.1.0's to the
letter. The first run gave 65 checks of 65; two were added after it, each
written before it ran and each passing at once: a parameter made required
(pinned from False, a flag from None) and a partial pin beside an R1 that
rewrites. 67 checks when the runs of §41.6 were made, where 0.1.0's file
had 53; three more came after them (below), 70 in all.

`scripts/test_eval_run.py` runs the tool on the same fixture with the
forty-five rows of test_fixer_locate.py, so its three counts follow from
the decisions above for cases.py and for the 21 calls of defaults.py
that were there: R2 13 pinned, 20 withheld, 5 left to you, 3 need
nothing, and the calls 19 rewritten, 23 withheld, 4 left to you, 2
needing nothing, with 50 hits as before. The first run gave these, and
the file now states them (it had 26, 10, 2, 3 and 32, 13, 1, 2). The
other tests are untouched and pass: test_fixer_locate 75,
test_fixer_bundle 50, test_eval_sample 30, test_eval_sheet 9,
test_eval_verdicts 11, test_no_execution 7.

**Guards broken on purpose (11 Dec, 02:23 to 02:30, after the runs of
§41.6).** The new conditions were changed one at a time, 37 changes in
all (a word dropped from the placeholders, a condition switched off, a
held row no longer counted as a pin 0.1.0 made, a part of a reason
dropped), and scripts/test_fixer_rewrite.py and scripts/test_eval_run.py
were run on each. 30 were caught by a check, 2 stopped the run with an
error, and 5 went unnoticed. Four of the five showed a missing check.
Three checks were added to case_edges, each written before it ran and
each passing at once: a row equal in value still counts as a pin 0.1.0
made (an unpacking names it, an unread signature withholds the call that
leaves only it, and the left-to-you reason says it); a call already
wrong is still withheld when every row it leaves is one the rule holds;
a parameter made required from None is flagged under an unpacking. With
them 34 are caught and 2 stop the run. The one left makes no difference
to any input: R1's would-be asks whether R2 rewrites, but R1 is withheld
with an edit only under a flag, and a flag withholds R2 too.
fixer/rewrite.py was not touched after the runs; only the test file was.
All eight test scripts pass on a fresh copy of main with the six files
moved in, under Python 3.13.18, 3.12.3 and 3.11.18.
[13 Dec: the eight run on macOS under Python 3.12.16 (.venv), at commit
c195cba (main) with the seven files of §41 in the working tree, not
committed.
Lines starting "ok": test_fixer_rewrite 70, test_fixer_locate 75,
test_fixer_bundle 50, test_eval_run 28, test_eval_sample 30,
test_eval_sheet 9, test_eval_verdicts 11, test_no_execution 7; each
exits 0 and ends with "All checks passed".]

### 41.6 The 86 runs made again with the rule (11 Dec, 01:28 to 02:07)

On a Linux machine, from a copy of main at c195cba with the six files
of §41.5 changed and nothing committed. The trees and the old and new
versions are those of the run of 26 Nov (§38.18), in place: only the
harness's stages run and count were made, into data/eval_strict beside
data/eval, so the reports of 26 Nov stand as they were. The tool at
0.2.0; griffe 2.4.1, libcst 1.9.0, packaging 26.4, Python 3.13.18, as on
26 Nov. 86 runs, 78 ending with hits and 8 with none, each with the exit
code it had on 26 Nov; none stopped, none timed out; 39.5 minutes.

The counts: 13,253 hits, 7,947 of them unverified, and no run differs
from 26 Nov in files read, lines or hits. Calls: 105 rewritten, 366
withheld, 523 left to the user, 323 needing nothing. Footers: R1 1
rewritten, 13 withheld, 524 need nothing; R2 104 pinned, 354 withheld,
523 left to you, 46 need nothing. Each is the number of §41.4, and each
of the 86 runs gave the four counts expected of it.

Call by call against 0.1.0's reports:

```
0.1.0            0.2.0             calls
rewritten        rewritten           105
rewritten        left to you         520
rewritten        withheld             10   (a partial pin)
rewritten        needs nothing         8   (equal in value)
withheld         withheld            356
left to you      left to you           3
needs nothing    needs nothing       315
```

No call that 0.1.0 did not rewrite changed its outcome. By sample
package the 105: sentry-sdk 51, statsmodels 18, langchain-community 11,
dask 9, litellm 7, imbalanced-learn 6, wandb 2, mlflow 1 (R1's call),
prefect and snowflake-snowpark-python none. By changed package: asyncpg
35, pandas 25, typing-extensions 23, scikit-learn 9 (R1's call among
them), tqdm 9, networkx 2, pyarrow 2.

The 200 read calls, by what 0.2.0 does with them and what the two
readers found (§38.18):

```
0.2.0                    read  correct  no-op  unsafe  wrong
still rewritten            37        3     34       0      0
withheld, a partial pin     8        1      4       3      0
left to you               153        2    124      16     11
needs nothing               2        0      2       0      0
```

The three correct calls still rewritten are #90, #92 and #93; the R1
call #106 is one of the 34. Three of the 37 add a warning under the new
version (#106 and networkx's two), where 116 of the 200 did. The 30
withheld calls that were read are withheld still.

### 41.7 What this shows, and what it does not

It shows that the code does what the rule says: every count was written
before the code and came out as written. It shows that on these 86 runs
the rule takes away every pin the readers found unsafe or wrong, 538 of
the 643 rewrites in all, and half of the six they found correct.

It does not show how the rule does on code it was not shaped on. The
rule was written from the 200 read calls, so its count on them is no
measurement. And of the 443 calls nobody read, the 68 it still rewrites
are all of six kinds the 200 already hold (asyncpg's `direct_tls=False`
26, pandas's `obj='Index'` 14 and `engine='python'` 7, typing-extensions'
`closed=False` 14, tqdm's `ascii=False` 5, scikit-learn's
`max_samples=1.0` 2): reading them can show whether the place of a call
changes the verdict for a kind already read, and nothing about changes
of other libraries. That needs other upgrades or other sample packages
(data/eval_sample.csv holds five reserves, ranks 12 to 16 of §38.16's
list), and is not claimed here.

Nor does the rule make the pins that remain needed ones: 34 of the 37
were read as no-ops. What it keeps is §38.4's claim in a narrower place:
the call states a value it relied on, where that value is a real one and
the whole call can state it.

### 41.8 The pass mark for the unread calls, and the draw

Written at 01:10 on 11 Dec, before any of these calls was looked at and
before the code. The set: the calls the rule still rewrites among the
443 not drawn on 28 Oct; all of them if 60 or fewer, else 60 drawn by
`random.Random(20261211)` with the harness's allocation. The verdicts
and the criterion of 19 Nov, the two readers splitting the sheet by
number. PASS: of n read, at most n // 20 unsafe or wrong (60 read: at
most 3); fewer than 20, counts and no claim. A pass keeps the pins in
the default diff; a fail makes them a choice the user asks for.

The draw (02:07): 60 of the 68, allocated: dask/pandas 6 of 7,
imbalanced-learn/scikit-learn 2 of 2, langchain-community/tqdm 5 of 5,
litellm/typing-extensions 3 of 3, sentry-sdk/asyncpg 22 of 26,
sentry-sdk/typing-extensions 10 of 11, statsmodels/pandas 12 of 14. The
sheet is data/eval_strict/sheet.csv (60 calls, both signatures read on
all), its verdict column empty. None has been read on 11 Dec.

### 41.9 Known, and left as it is

- The review's demo project (two `Redis(...)` calls against redis 7.4.1
  -> 8.0.0) was rewritten on both calls by 0.1.0 and is rewritten on
  neither by 0.2.0: both are withheld as partial pins, with protocol=2 as
  the pin that could be made. `--apply` writes nothing there.
- "Left to you" was 3 calls of the 86 runs and is now 523. Each is true
  (a changed default the tool does not pin, with both values), and on
  the 200 most were read as no-ops: the tool's report now asks for a
  look where 0.1.0 proposed a needless edit. One line per function in
  place of one per call would serve better, and is not done here.
- A default whose type changes between two literals is still pinned: 15
  rows of the bundle. Twelve go from a bool, a number or a tuple to a
  string or another container (scikit-learn's `ensemble` True -> 'auto'
  is one, met in the runs and read as a no-op on two calls). Three go
  from a str to bytes ('' -> b'' in pynacl 1.5.0 and execnet 2.0.0, '.'
  -> b'.' in itsdangerous 2.0.0), where the new version may refuse the
  old value; none of those three packages is among the 24 the runs met.
- A new default of None can be a parameter on its way out too:
  networkx's `link='links'` pin adds a warning in 3.4 (2 of the 37).
- `...` counts as None does for an old default and as a name does for a
  new one. This was added to the rule of 01:10 before the code. The
  bundle holds five rows with it (pyzmq's three, where it is the old
  default; matplotlib's and psycopg's, where it is the new one) and the
  86 runs met none: the expectation of §41.4, made without it, came out
  run by run.
- A parameter made required from None is not named among what an
  unpacking "may already pass" (0.1.0, which pinned it, named it there).
  The call is withheld either way and the flag names the parameter; a
  check now states this, so that a change to it is a decision.
- scripts/eval_sample.py still counts a row as R2's by 0.1.0's `plain`
  and `cosmetic`, since the sample of §38.16 was chosen so; a new sample
  should count by the rule of this section.
- The README still describes 0.1.0: its status line names that version,
  and its limitation on the fixer gives §38.18's counts for 0.1.0's
  rewrites. It is left until the branch of the pull-request action,
  which changes the README too, is merged.

### 41.10 Carried over to the rewritten history (14 Dec)

On 14 Dec the repository's history was rewritten: 191 of main's 199
commits got a new id, and the files at every commit stayed as they were.
The ids in this section are the new ones: the commit this section was
written against was 11b11cd and is c195cba, with the same files. The
pull-request action was merged on 13 Dec, and on 14 Dec v0.1.0 was tagged
at 7cbd90a, so the freeze named at the top of this section has ended and
the files of this section can go in.

Between c195cba and 7cbd90a main changed two of the six files of §41.5,
in docstrings only: one line of fixer/rewrite.py and two of
scripts/test_fixer_rewrite.py. The files that go in carry those lines.
Once docstrings and comments are set aside, the syntax tree of each of
the six is the one of 11 Dec; fixer/rewrite.py is therefore the code the
86 runs of §41.6 were made with, and the runs were not made again. All
eight test scripts pass on 7cbd90a with the six files in, under Python
3.13.18, 3.12.3 and 3.11.18 on Linux: 75, 70, 28, 50, 30, 9, 11 and 7
checks.

The README was rewritten on 14 Dec and still describes 0.1.0: its results
table and its limitation on the fixer give §38.18's counts. The outputs
of §41.6 (data/eval_strict) are not in the repository.

### 41.11 Kept as written, and the pull request (18 Dec)

On 18 Dec, at about 01:00, the author kept the three choices of §41.2
and the pass mark of §41.8 as they were written on 11 Dec. None of the
60 drawn calls had been read by then, so the mark could still have been
changed, and it was not.

The six files of §41.5 and this section go in through one pull request,
before the 60 are read. Their reading follows it and is recorded here
when it is done. The pull request leaves the README and docs/design.md
as they are: their figures for the fixer are those of v0.1.0, the
version the README's install lines name, and they change with the next
tag.

On 17 Dec the eight test scripts were run on macOS under Python 3.12.16
(.venv), in a fresh clone at 7cbd90a with the seven files in and not
committed: 70 (rewrite), 75 (locate), 50 (bundle), 28 (eval_run), 30
(sample), 9 (sheet), 11 (verdicts) and 7 (no_execution) ok lines; each
exits 0 and ends with "All checks passed".

### 41.12 The 60 drawn calls read, and the mark (19 to 21 Dec)

The reading that §41.11 says follows the pull request. The set, the
criterion and the mark are §41.8's, written on 11 Dec. None of the 60
calls was read before #46 was merged (18 Dec, 23:58).

**The split (19 Dec).** By sheet number, as §41.8 says: Reader A reads
#1 to #30 and Reader B #31 to #60, 30 calls each. It was proposed on 18
Dec at 23:55 and taken up by the second reader on 19 Dec at 01:26,
before the readers' files existed. The sheet's order is the draw's, so
the first half holds dask's 6 calls, imbalanced-learn's 2,
langchain-community's 5, litellm's 3 and 14 of sentry-sdk's 22 asyncpg
calls; the second half holds the other 8, sentry-sdk's 10 `TypedDict`
calls and statsmodels' 12. All five tqdm calls fall to the first reader.
As in §38.18, no call is read by both, each reader's verdict stands for
his calls, and the record names the reader on every row.

**The suggestions (19 Dec, 00:05 to 00:30).** Written after the merge
and not before. Each call was read on its own line in its tree, against
the old and the new version's source under data/eval, and given a
suggested verdict with a reason that names the lines that decide it. By
kind, all six being kinds the 200 hold (§41.7):

- asyncpg's `direct_tls=False`, 22 calls, all in sentry-sdk's
  test_asyncpg.py: no-op. 0.30.0's None takes the negotiation from the
  connection string or from PGSSLNEGOTIATION and otherwise uses the one
  False gives (connect_utils.py:515-535); the file's connection string
  has no query part (test_asyncpg.py:43-44).
- typing-extensions' `closed=False`, 13 calls: no-op. 4.13.0 only stores
  the value (typing_extensions.py:1094). sentry-sdk's ten stand under
  `if TYPE_CHECKING:` and never run; litellm's three run at import, pass
  no `extra_items`, and nothing in litellm reads `__closed__`.
- pandas's `obj='Index'` at `assert_index_equal`, 12 calls: no-op.
  3.0.0's None becomes 'Index' unless the left index is a MultiIndex
  (asserters.py:245-246) and is used only in a failure's message; none
  of the twelve can get a MultiIndex.
- pandas's `engine='python'` at `DataFrame.apply`, 6 calls: no-op. 3.0.0
  turns None into 'python' first (frame.py:12401-12402), and each
  receiver is a pandas frame built in the same function.
- scikit-learn's `max_samples=1.0` at `BaggingClassifier`, 2 calls:
  no-op. Without `sample_weight`, 1.0 and None draw the same rows in
  1.8.0 (_bagging.py:78-79, 92-93), and both examples fit without it.
- tqdm's `ascii=False`, 5 calls, 4.68.1 -> 4.68.2. #9 wraps a generator,
  so there is no total and no bar and `ascii` is not read: no-op, as
  #86, #87 and #91. #10 to #13 pass a list, so a bar is drawn: correct,
  as #90, #92 and #93, the same pin on the same upgrade.

In all: no-op 56, correct 4, unsafe 0, wrong 0; the first half no-op 26
and correct 4, the second no-op 30. No pin adds a warning under the new
version, so no reason carries the mark for one.

**The blind reading (19 Dec, 15:05 to 15:30).** As on 19 Nov, and this
time of every call, not of one call of a kind. The 60 went in three sets
of 20 (#1 to #20, #21 to #40, #41 to #60) to readers who had the sheet
without suggestion or reason, each call's tree and the two versions'
sources, and the verdicts, the criterion, the three clauses and the
warning rule as §38.18 prints them, less the sentences that name earlier
calls or their grades. They had nothing else of this record, were told
to run nothing, and the suggestions were put out of their reach first.
They gave the suggested verdict on 60 of 60, and none found a pin that
adds a warning. Their reasons name lines the suggestions had not: tqdm's
std.py:975-979 and 657-660 on #9, and asyncpg 0.29.0's
connect_utils.py:386-390, where a query key 0.29.0 does not know goes to
the server as a setting, so that an `sslnegotiation` in the connection
string is an input only 0.30.0 reads. The reasons of #7, #9, #10 to #13
and #17 to #38 were added to from them. No suggestion changed.

Two facts they left open were settled before the readers' files were
made. #7: whether `skore.evaluate(bagging, X_test, y_test,
splitter='prefit')`, which follows the fit in the documentation's copy
of the example, fits the classifier again. skore 0.30.0 builds a report
on the test data alone for 'prefit'
(skore/_dispatch/evaluate.py:230-242), so nothing is fitted again and
no-op stands. #10 to #13: whether an output stream that cannot encode
the bar's block characters (an io.StringIO, a redirect to a cp1252 file)
is a value that can reach the line. It was counted as one, as November
counted it, and that is what makes the four correct and not no-op.
Neither way of counting touches the mark, which counts unsafe and wrong.

**The readers' files (19 Dec, about 15:40).** `cards_reader_a_60.txt`
and `cards_reader_b_60.txt`, each with a verdict file
(`verdicts_reader_a_60.csv`, `verdicts_reader_b_60.csv`: number,
package, file, line and suggestion, with an empty verdict and note),
built from the sheet and the suggestions by a script kept with the
working files. At the head of each: what to do, the rules as the blind
readers had them, and the kinds of pin in the file in plain language;
then every call with the edit before and after, its rule line, its
context, the suggested verdict and the reason. The first twelve digits
of their sha256: 3a983b337035 and 68be54c79694 (the cards), 392a84f3d971
and fbe09f6efe41 (the verdict files). Unlike 19 Nov, nothing was
committed between the suggestions and the reading. What the repository
held before the reading is §41.8 and §41.11; what the readers were given
is these four files.

**How the first reader's verdicts were entered (21 Dec).** At his
asking, as in November, in a spreadsheet built from his card file: one
row per call, #1 to #30, with the suggested verdict and its reason, the
pin, the project, the place, the call as written and as edited, and its
context; his verdict picked from a list of the four words in a column
that starts empty, a note column beside it, and a second tab with the
rules and the six kinds as his card file gives them. Every cell was
checked against the cards' source when the spreadsheet was built. He
said he was done at 14:29. It was read then and again at 16:41, at the
same revision: 30 verdicts, each the suggested one, no-op 26 and correct
4, and a note on every call, each beginning "Agree." and saying what he
looked at. Nothing but his two columns had changed.

What his notes state was looked up the same day. #2 to #6: the dask call
stands on the line above the pandas one (test_dataframe.py:2870, :2874,
:2882) or is the `result` beside it (:3266, :3274). #14 to #16: his note
takes `TypedDict` to be typing_extensions' own, the import not being
among the lines his spreadsheet shows ("K" in the note is its context
column); it is (prometheus.py:18, types/caching.py:5,
types/integrations/newrelic.py:6). #10 to #13 are below.

**The second reader's verdicts (21 Dec, 16:34).** His verdict file came
back with the 30 rows as sent (number, package, file, line and
suggestion unchanged) and 30 verdicts, each no-op, each the suggested
one. One note, on #49, statsmodels' `cohn.apply`: no warning in pandas
3.0.0, but its docstring says string values for `engine` will stop being
supported in a future version, so the pin may need removing later. That
is right (frame.py:12276-12278), the reason says it too, and it holds
for all six `engine='python'` pins.

**The first reader's note on #10 to #13 corrects their reason.** The
reason printed for the four says that on an output stream that cannot
encode the block characters the unedited call now draws a '#' bar "and
the pin brings back the old Unicode bar". His note on each says that
output which is not Unicode does reach the line; that tqdm's notes on
4.68.2 call the old default an accident that gave users a
UnicodeEncodeError; and that on such output the pin brings back what
4.68.1 did, "which can be that error and not a bar". He marked the four
"Flagged for the rules owner." Three checks were made the same
afternoon.

tqdm's release notes for 4.68.2, dated 9 Jun 2026 and read in Zenodo's
record 20612004, call the change of the `ascii` default accidental, give
its undoing as the fix of issue #1760, and say that a UnicodeEncodeError
of the 'charmap' codec is avoided by installing neither 4.68.0 nor
4.68.1. Between the two versions under data/eval, the default at
std.py:955 (False to None) is the only changed line in the package that
mentions `ascii`. And both versions were run under Python 3.13.18 on a
list of three items, with sys.stderr set to four kinds of stream:

```
sys.stderr                 4.68.1         4.68.2    4.68.2 with the pin
UTF-8                      blocks         blocks    blocks
io.StringIO                blocks         '#'       blocks
cp1252, backslashreplace   escape codes   '#'       escape codes
cp1252, strict             the error      '#'       the error
```

"Escape codes" is the bar written out as `\u2588` over and over; "the
error" is UnicodeEncodeError from the 'charmap' codec, raised inside the
loop when the bar is first written with a block in it. backslashreplace
is what Python gives its own sys.stderr; a strict stream is one a
program has put in its place.

So the note is right and one sentence of the reason is wrong: a stream
that cannot encode the block characters cannot show them. With the pin,
4.68.2 writes on every stream what 4.68.1 wrote there: the blocks on a
stream that has no encoding, escape codes where the stream replaces what
it cannot encode, and the error on a strict one. The plain-language
account of the kind at the head of his file has the same slip ("always
drew the bar with Unicode blocks"). The record keeps the reason as it
stood in his file and carries his note beside it. The suggestion's
verdict does not rest on the sentence.

**The verdict on the four, and what the mark rests on.** Correct: under
4.68.2 the edited line does on each of the four streams what the line
did under 4.68.1, and on three of them the unedited line does not. That
is the third question of the criterion and the definition of correct.
November gave the same pin the same verdict (#90, #92, #93), and its
reason there already says that "'correct' here preserves a behaviour the
upgrade meant to undo". The suggestion, the blind reading and the first
reader give that verdict here. What the first reader flags is that the
behaviour kept is a fault the library has since mended, and on a strict
stream an error. There the words of two verdicts fit at once: the edited
line "fails under the new version", which is how wrong is defined, and
it does "what the original did under the old", which is how correct is.
The examples the definition of wrong gives are a name the new version
does not have and a value it refuses; 4.68.2 accepts `ascii=False`, and
the error is 4.68.1's own, brought back. The verdicts were not written
for a pin that brings back a failure. The four are recorded as the
readers gave them, correct, and the criterion, fixed on 19 Nov, is not
changed after the reading. What that costs is said here, as §38.18 says
what its clauses cost: counted as wrong, the four would make 4 of 60,
one more than the mark of §41.8 allows. The second reader read none of
the four; the question is put to him with the pull request that carries
this part.

**Expected of the count, written before it (21 Dec, 16:47).** By the two
readers' files. Reader A: 30 read, correct 4, no-op 26. Reader B: 30
read, no-op 30. Together: 60 of the 105 calls that 0.2.0 rewrites on the
86 runs, correct 4, no-op 56, unsafe 0, wrong 0, all 60 of them R2's. By
sample package: dask 6, imbalanced-learn 2, litellm 3, sentry-sdk 32 and
statsmodels 12, all no-op; langchain-community correct 4 and no-op 1. No
withheld call read, of 366. No warning. No verdict against its
suggestion.

**The count (21 Dec, 16:48), as the script printed it:**

```
rewritten calls read: 60 of 105 (45 unread): correct 4, no-op 56, unsafe 0, wrong 0
  R1: 0 read: correct 0, no-op 0, unsafe 0, wrong 0
  R2: 60 read: correct 4, no-op 56, unsafe 0, wrong 0
  (a call both rules rewrote counts once above and in both rules' lines)
  dask: 6 read: correct 0, no-op 6, unsafe 0, wrong 0
  imbalanced-learn: 2 read: correct 0, no-op 2, unsafe 0, wrong 0
  langchain-community: 5 read: correct 4, no-op 1, unsafe 0, wrong 0
  litellm: 3 read: correct 0, no-op 3, unsafe 0, wrong 0
  sentry-sdk: 32 read: correct 0, no-op 32, unsafe 0, wrong 0
  statsmodels: 12 read: correct 0, no-op 12, unsafe 0, wrong 0
withheld calls read: 0 of 366 (366 unread): justified 0, not justified 0, nothing needed 0
Reader A: rewritten 30 read: correct 4, no-op 26, unsafe 0, wrong 0; withheld 0 read: justified 0, not justified 0, nothing needed 0
Reader B: rewritten 30 read: correct 0, no-op 30, unsafe 0, wrong 0; withheld 0 read: justified 0, not justified 0, nothing needed 0
pins that add a warning under the new version: 0 of the 60 rewritten calls read: correct 0, no-op 0, unsafe 0, wrong 0 (counted beside the verdicts, never inside them)
0 verdict(s) differ from the sheet's suggestion
docs/eval/verdicts_41.csv: 60 row(s)
```

Every line came out as written. The 45 calls the first line calls unread
are the 37 that were read in November (§41.6) and the 8 of the 68 that
were not drawn (§41.8).

**The mark of §41.8.** 60 read, 0 unsafe or wrong, where at most 3 were
allowed: a pass. The pins stay in the default diff of 0.2.0.

**What the reading shows, and what it does not.** Kind by kind, the
verdicts are November's:

```
pin (the new default is None on all six)   Nov, in the 200     Dec, in the 60
asyncpg direct_tls=False                   no-op 9             no-op 22
typing-extensions closed=False             no-op 9             no-op 13
pandas obj='Index'                         no-op 2             no-op 12
pandas engine='python'                     no-op 2             no-op 6
scikit-learn max_samples=1.0               no-op 4             no-op 2
tqdm ascii=False                           correct 3, no-op 1  correct 4, no-op 1
```

So for these six kinds the place of a call did not change the verdict,
which is what §41.7 says the reading can show. tqdm's two no-ops are the
two calls without a total, a fact of the call itself, in November as
now.

With the 37 of November, 97 of the 105 calls that 0.2.0 rewrites on the
86 runs are now read and 8 are not (asyncpg 4, pandas 3,
typing-extensions 1, by §41.8's allocation): correct 7, no-op 90, unsafe
0, wrong 0. The 7 are one pin, tqdm's `ascii=False` against 4.68.2, and
each keeps a default its library took back as a mistake. So what 0.2.0
still rewrites on these runs is, where it was read, edits that change
nothing (90) and that one pin (7). §41.7's last paragraph stands.

It does not show how the rule does on changes of other libraries
(§41.7): the 60 are six kinds from five packages, all with a new default
of None. And as in November every verdict follows its suggestion. What
checks the suggestions is the blind reading, 60 of 60, and this time the
first reader's note as well: it found what the suggestion had wrong and
the blind reading, which ran nothing, did not see.

**Known, added by this reading.** R2 cannot tell a default that was
changed back on purpose from any other: it reads two signatures, not why
they differ. tqdm's `ascii=False` is such a pin: it is on 9 of the 105
calls, 7 with a bar and 2 without.

**The script and its test (21 Dec).** scripts/eval_verdicts.py knew one
split, November's. It now has two, each under a name (`SPLITS`):
"19nov", the default, and "19dec", 1 to 30 the first reader's and 31 to
60 the second's. `--split` chooses one on the command line, and
`reader_of`, `read_sheet`, `summarise_readers` and `write_record` take
the split as an argument that defaults to November's, so every call
written before today does what it did. A number outside the split asked
for is refused in words that give that split's range.

The expected values went into scripts/test_eval_verdicts.py first
(16:44; run then, the test stopped at the first new check, the script
not yet having the name): five checks more, 16 in all. The code's first
run gave 15. The check of the command line failed on the test's own way
of catching what the script prints, the two print functions holding the
output stream they were defined with; the check was changed to run the
script as a command, its expected values as written, and the second run
gave 16 (16:45).

Then 18 guards were broken on purpose, one at a time: a span's end moved
by one either way, the readers swapped, the default changed, each
function and each line of `main` made to drop the split it is given, any
name taken for a split, the refusal's range fixed at 230. 14 were caught
by a check, 3 stopped the run and one went unnoticed:
`summarise_readers` taking the readers' names from November's split,
which no input shows because both splits name the same two readers. One
check was extended with a split that names a single Reader C. With it 15
are caught, 3 stop the run and none goes unnoticed, and the script
restored passes.

With no `--split`, on November's filled sheet, the changed script prints
the count of 26 Nov line for line and writes the record's 230 rows to
the letter, but for the four notes (#116, #129, #152, #198) where the
record says Reader A and the working sheet has a name. On main at
e97f3e0 with the two files changed, the eight test scripts give 70, 28,
75, 50, 30, 9, 16 and 7 ok lines under Python 3.13.18, 3.12.3 and
3.11.18 on Linux. .gitignore lets docs/eval/verdicts_41.csv through
beside verdicts.csv.

**The record.** docs/eval/verdicts_41.csv: 60 rows and the 19 columns of
docs/eval/verdicts.csv; the first twelve digits of its sha256 are
641d7710ba3a. It is a file of its own by the author's decision of 19
Dec: verdicts.csv stays the record of the 230 calls of §38.18, which
scripts/eval_locate_check.py reads as that. It was checked apart from
the script that wrote it: the columns, the 60 rows, the numbers 1 to 60
and the readers by the split; on the second reader's 30 his verdict, his
note, the suggestion and the place as his file has them; on the first
reader's 30 his verdict, his note, the suggestion, its reason and the
place as his spreadsheet has them; the suggestion, its reason, the place
and the rule line the cards' on all 60; the call, its place and its rule
line the sheet of 11 Dec's on all 60; R2 alone on every row and no
warning marked; 31 notes, 30 the first reader's and one the second's; no
field holding a line break; the readers named Reader A and Reader B and
in no other way.

**Two commits, the code first,** as on 26 Nov: the script, its test and
the .gitignore line; then the record and this part. One pull request
holds both.

**For the write-up (21 Dec), as counts.** On the ten sample packages,
the 86 runs made again with 0.2.0 on 11 Dec: 105 calls rewritten (R1 1,
R2 104), 366 withheld, 523 left to the user, 323 needing nothing. Of the
105, 97 were read by the two readers under the criterion of 19 Nov, 37
in November among the 200 and 60 in December: correct 7, no-op 90,
unsafe 0, wrong 0; 8 unread. Three of the 97 add a warning under the new
version, all three in November's 37. The 7 correct are one pin, which
keeps a default its library withdrew. The December 60 passed the mark
written before they were read, at most 3 unsafe or wrong, with none;
counted as wrong, the four tqdm calls would have failed it by one. The
60 are kinds the 200 already held, so they measure the place of a call
and not the rule on other changes. No rate is given without its two
counts.

**Left for the release.** The README and docs/design.md still give
0.1.0's figures (§41.11), and the table in docs/README.md names one
record. They change with the tag v0.2.0, as the changelog's date and the
install lines do.

### 41.13 The second reader's answers, and what 0.2.0 says (21 Dec)

The pull request that carries §41.12 (#48, opened on 21 Dec) asked two
questions of its review. The second reader's answers came the same
evening, in a message that the first reader passed on at 22:21. This
part goes by that message.

**The four tqdm calls.** He agrees with correct. His reasons: the
criterion was fixed on 19 Nov, before these calls were read; under it
the pin does on 4.68.2 what the call did on 4.68.1; to call the four
wrong now would be to change the rule after seeing the count; and
November graded the same pin the same way (#90, #92, #93). So both
readers hold the four correct, and the pass of §41.12 stands. The record
keeps the four as Reader A's verdicts: his agreement is on how the
criterion applies, and it is not counted as a second reading of the
calls.

**The record as a second file.** Fine with him.

**His condition.** Because the pass depends on that reading, he asked
that the limit be stated plainly in the release notes of 0.2.0 and in
docs/design.md: R2 cannot tell an intended change of a default from one
in which the library takes back its own mistake (tqdm 4.68.2, its issue
1760), and there the pin keeps the mistaken behaviour. He also asked for
a roadmap item to flag or skip such pins. Both are in the release, as
the next paragraph says.

**What the release says (prepared on 21 Dec).** The entry for 0.2.0 in
CHANGELOG.md gets its date, the count of the reading (of the 105
rewrites, 97 read by hand: 90 no-op, 7 correct, none unsafe or wrong)
and the limit in the words above, with the note that all 7 correct
rewrites are that one pin. The results table of README.md gets a row for
0.2 beside the row of 0.1 (200 of 643 read: 6 correct, 164 no-op, 19
unsafe, 11 wrong). Its limitation on `breakrank-fix` is rewritten with
the counts of 0.2.0 and the limit. Its roadmap drops the stricter rule,
which is done, keeps the exit code for unreadable files, and gains a
check that flags or skips a pin when the new default is a return to an
earlier one. docs/design.md says what 0.2.0 changed, gives the same
counts and the limit, and says that the four such calls among the 60,
counted as wrong, would have missed the mark by one. docs/README.md
lists the second record. The pins move from v0.1.1 to v0.2.0 in
README.md, bot/README.md, the bot's comment and the website's install
line, seven places in all.

**Why such a pin could be told apart.** tqdm's default for `ascii` was
None in 4.67.3, False in 4.68.0 and 4.68.1, and None again in 4.68.2
(the rule lines of #88 and #90 in docs/eval/verdicts.csv). The new
default is a return to an earlier one. A rule that looked one change
further back could see that and leave the call to the user. None is
built: it is the roadmap's item.

**Still to do.** The tag v0.2.0, on main once the release's pull request
is merged.

## 42. The ingest, prepared for runs on another machine (24 Dec)

v0.2.0 is tagged (24 Dec, on aa4b00a). The next work is on the data. The
149 packages of §20 are to be run again, together with the other 351, in
one run on a larger Linux machine, and after that new releases are to
come in every night. The order was agreed on 24 Dec: the ingest is
changed first, then the one catch-up run, then the nightly job. The
holdout of §22 stays sealed, and stays the set it is: 4,873 rows in 191
upgrades, fingerprint 9b524ece19cf (§33.3). No new run may change it.

This section is written in parts, one for each pull request.

### 42.1 A fixed list, one process per package, its own folder (24 Dec)

**What stood in the way.** Three things in ml/ingest/run_ingest.py.

- The packages. A run took the first N names of the live list of the
  most-downloaded packages (hugovk/top-pypi-packages), or of the copy of
  it in data/ where there was one. The copy is on one machine. Any other
  machine would download the list of that month: other packages, and
  other ranks for the same package.
- The pool. The packages ran in a shared pool of worker processes. When
  the system kills a worker, Python marks the pool broken and every
  package still in it fails. That is the `BrokenProcessPool` of §20's
  149 packages. scripts/ingest_resilient.py already ran each package in
  a process of its own, for XProtect on the Mac (§18), but as a second
  script, with the window set to 10 releases where the dataset uses 6.
- The folder. Every run wrote to data/, and `--restart` deleted
  changes.csv, releases.csv, failures.csv, packages.csv and done.txt
  there. On the first machine data/ is the frozen dataset: the files the
  published data file was built from, and the sealed holdout.

**The list.** ml/ingest/top_packages.txt holds 500 names, one on a line,
in rank order: the first 500 of the monthly list of 1 Sep 2026 (its
last_update is 2026-09-01 06:34:08). That this is the list the dataset
was made from was checked. The published data file,
fixer/data/breakrank.sqlite, holds 351 packages with their ranks, 1 to
353 without 225 and 348. All 351 have the same rank in the list of 1
Sep. In the lists of 1 Jul, 1 Aug, 1 Oct and 1 Nov, 17, 24, 19 and 11 of
them do. Ranks 225 and 348 are transformers and weaviate-client.
run_ingest.py reads the file (`get_fixed_packages`) and no longer the
live list. The usage scan keeps the live list, because it asks who uses
a symbol today.

**One process per package.** run_ingest.py starts a process for each
package, in a session of its own, `--workers` of them at a time. A child
writes its result to a file, and the parent alone writes the run's
files. When a child is killed the run goes on. The package runs once
more after all the others, with nothing beside it. Killed again, it is a
failure row, stage `killed`, with the signal's number, and it is marked
done. A package past its limit is `timeout`, as before; the parent also
stops a child that outlives its own alarm by 120 seconds. Ctrl-C stops
the children too. **Correction (42.2):** in the first pass only, not
during a second try. Mended there. scripts/ingest_resilient.py is
removed. The list of packages left out for XProtect (transformers) now
applies on a Mac only. Until now a Linux run left transformers out
unless BREAKRANK_NO_SKIP was set.

**A folder of its own.** `--out` names the folder a run writes to;
without it, data/. Before anything is written or deleted the folder is
refused if it holds holdout.csv or holdout_manifest.csv, or a
changes.csv, releases.csv, packages.csv or usage.csv whose sha256 the
published data file names as its source. `--restart` is refused in the
same way.

**One release, one row, in any folder.** griffe begins each explanation
with the file the change was found in, and that path began with
data/sdists/, where the source was unpacked. With `--out` it would begin
with the run's folder, and griffe writes a path below the working
directory relative to it. The stored explanation now names the unpack
folder as data/sdists in every run, as all earlier rows do. **Correction
(42.2):** not with the run's folder behind a link, and not with `..` in
its path. Mended there. Nothing downstream reads that part: ml/db.py
strips it before the site shows the sentence.

**Tested without network.** scripts/test_ingest_run.py, 45 checks. Its
children are stand-ins: fine, killed once, killed always, killed with
source left behind, ended with an error, stopped by their own alarm, or
never ending. One case interrupts a run and looks for children left
alive. Then 30 guards were broken one at a time in a copy of the code.
28 failed a check, 2 stopped the script with an error, none went
unnoticed.

**Run for real (24 Dec, Linux, 2 cores, 8,023 MB, Python 3.12.3, griffe
2.5.0).** The runner of aa4b00a and the new one, on the same packages.

- The first 40. changes.csv 965 rows, releases.csv 262, packages.csv 40,
  failures.csv 5 (numpy, griffe's CyclicAliasError), done.txt 40: the
  same rows from both. Before the explanation was changed the 965 rows
  differed in that column and in no other.
- The first 150, side by side, one worker each. The old runner's worker
  is one process for the whole run, and it grew: 3,778 MB with 94
  packages done, 5,219 MB with 105 done. On the 106th, scipy, the kernel
  killed it for lack of memory. The pool was broken, and scipy and the
  44 packages after it failed, as in §20. The new runner went through
  all 150 with no child killed: 5,330 rows in 90 packages, 989 releases,
  11 failures (griffe, in multiprocess, numpy and sniffio). 3,688 of the
  rows, in 21 packages, belong to the 45 packages the old run lost. For
  the 105 packages the old run finished, both give the same rows: 1,642
  changes, 691 releases, 105 packages, 6 failures.
- Why the new children are not killed there: each starts empty. Run
  alone, the child's largest resident memory was 1,092 MB for pandas,
  1,046 for scipy, 827 for sqlalchemy, 636 for numpy and 300 for
  botocore.
- A kill. In a run of the first 12 packages the child at work on
  setuptools was killed from outside with signal 9. The run went on, ran
  setuptools again at the end, and gave the rows those 12 packages have
  in the run of 40: 76 changes, 83 releases, 12 packages.

**What this does not show.** No child of the new runner was killed by
the kernel: that kill was sent by hand. Nothing was run on macOS when
this was written. The time of a full run is not known: 150 packages took
12 minutes 45 seconds with one worker, beside the other run. The window
is still the last 6 releases as of the day of the run (§15.4), so a run
today does not give September's rows. That is the next part.

### 42.2 Read again before the push: what was wrong, and the changes (24 and 25 Dec)

The two commits of 42.1 were made on the first machine on 24 Dec,
29a583f and da1d76b on aa4b00a, and not pushed. There
scripts/test_ingest_run.py was run once at da1d76b, in the foreground,
at 19:17 IST: 45 checks of 45 in 6 seconds (macOS 27.0.1, Python 3.12.16
in .venv, griffe 2.3.0, pandas 3.0.5). No stand-in process and no temp
folder of a run was left afterwards. The real data/ was refused, for six
reasons: holdout.csv and holdout_manifest.csv are there, and
changes.csv, releases.csv, packages.csv and usage.csv are the files the
data file names as its source. The copy of the monthly list in data/ has
last_update 2026-09-01 06:34:08, and its first 500 names are those of
ml/ingest/top_packages.txt. So one line of 42.1 is out of date: the test
script has run on macOS. No ingest has.

Then the two commits were read again, before the push. The reading had
six points and fifteen smaller notes, and left one question open. Each
point and the open question were tried on the committed code before
anything was changed (Linux, as in 42.1, with stand-in children and no
network).

**What was wrong.**

- Ctrl-C during a second try. 42.1 says "Ctrl-C stops the children too".
  That held in the first pass only. A package was killed once and ran
  again; Ctrl-C then ended the run and left that child alive.
- Every other way of stopping. The children have sessions of their own,
  so nothing that is sent to the run reaches them. SIGTERM, which a
  plain kill sends, ended the run and left 2 children of 2 alive.
  SIGHUP, a closed terminal: 2 of 2. A run killed outright (signal 9),
  or ended with Ctrl-backslash: 2 of 2, and still 2 five seconds later.
- The unpack folder. 42.1 says the stored explanation names it as
  data/sdists "in every run", and the second commit's message says "the
  same explanation in any run folder". Not with the run's folder behind
  a link, and not with `..` in its path: there the explanation began
  with `real/sdists/` and with the machine's full path. griffe resolves
  the folder it reads from, and the code compared with the path as it
  was given. On a Mac the temp folder is behind such a link. The test
  did not see this, because it resolved its own temp folder first.
- The refusal. It has six conditions, and two of them had a check:
  holdout_manifest.csv and changes.csv. holdout.csv, releases.csv,
  packages.csv and usage.csv had none. The 30 guards of 42.1 broke the
  look for the holdout's files as a whole and the comparison of hashes
  as a whole, not the six one by one. So "none went unnoticed" was true
  of the 30, and four conditions could still have been dropped without a
  check failing.
- The test script's header said seven packages and four files. Eight
  packages run, and five files are checked. (The top comment of
  run_ingest.py lists the outputs and left packages.csv out; it has it
  now.)
- Comments said more than was shown: that this version "survives 500
  packages" (the largest run of this runner is 150); that a kill by
  XProtect stops at the child (never tried); that a kill is nearly
  always memory (reasoned, and the example given was a timeout); and the
  old sentence on a 300-package run in under twenty minutes, which now
  stood under the new heading (it was the shared pool).

**The open question: a namespace package.** For a change on a namespace
package (a folder with no __init__.py) griffe writes the folder as the
place, and it can write it only relative to the working directory:
outside it, it raises. Tried with a small package made for this, a
namespace package that holds another one and loses it in its second
version, under griffe 2.5.0 and 2.3.0. With the run's folder below the
working directory: one row, `data/sdists/tiny/1.0/tiny-1.0/tiny/ns2:0:
<module>: Public object was removed`. With the run's folder outside it:
no row, and the version pair recorded as failed (stage griffe,
ValueError), the whole pair and not that row alone. No row of the
published data file and none of the 5,330 rows of the run of 150 has a
folder as its place, so this had not happened yet. With --out it could.

Two more faults were found while these were mended. A run started from
inside its unpack folder gave an explanation with no folder in it
(`tiny/1.0/...`). And a run that failed itself did not end there. Tried
with the error of a full disk raised where the first package is marked
done, and five packages waiting, a second each: all five were started,
their results were thrown away, and only then did the run end with its
error (6 children started, 5.6 seconds).

**The changes.**

- The working directory. While a package is analysed, the working
  directory is the package's own folder in the unpack folder
  (sdists/<name>), and it is put back afterwards. That folder lies above
  all of the package's source, so griffe writes every place relative to
  it, a namespace package's too, and a run meets its source in the same
  way wherever it writes. It also holds nothing but one folder per
  version, and that matters: see the run of 80 below. The child no
  longer imports from the working directory.
- The location. The path at the start of an explanation, a file or a
  folder, is made whole again and compared with the resolved unpack
  folder. A path in that folder is written from data/sdists on. Any
  other text is left as it is.
- Stopping. Ctrl-C, SIGTERM and SIGHUP now only leave a note. The run
  looks for it between packages, so the writing of a package's rows is
  not interrupted. It then starts nothing new, kills the children that
  run, and ends. A signal that was being ignored when the run began
  stays ignored: that is how nohup keeps a run alive. Second tries go
  the same way as first ones. The command says how many packages were
  finished and ends with code 130, not 0, so that a script does not go
  on as it would after a whole run.
- A run that fails itself kills its children in the same way and ends
  with its error.
- A run that is killed outright can do nothing. So each child looks
  every two seconds whether the process that started it is still its
  parent. If it is not, the child deletes what it unpacked and ends.
- The comments now say what was shown and what was reasoned.

**The smaller notes, and what was done.**

- What a child prints was no longer shown, and 42.1 did not say so. A
  worker of the old pool wrote to the terminal, and an unexpected error
  showed its traceback with "see traceback above" in the row. Now the
  output of a child that ends with an error is printed whole, and the
  row holds its last line. What other children print is not shown; in
  the real runs of this part neither runner printed anything but its
  progress lines and its summary.
- The comparison with the data file was passed over without a word when
  that file was missing or could not be read. The command now prints a
  note, and the folder is still checked for the holdout's two files. It
  is a note and not a refusal.
- The refusal was in the command only. run() now refuses too, and
  process_package has no default folder any more, so a direct call
  cannot unpack into data/sdists and delete there.
- A folder inside the frozen one is free, and the refusal's message
  proposes one (data/catchup). Left so on purpose: a run there touches
  no file that was in data/ before, and git ignores every folder named
  data.
- 42.1 says the usage scan keeps the live list. It keeps
  get_top_packages(), which reads the copy in data/ when there is one
  and the live list only when there is none. The comment in packages.py
  called that the current list and is corrected; "a nightly dump" there
  is now "monthly".
- The comment on the two sealed files named the wrong writer:
  holdout.csv is written by ml/features/build.py, the list of pairs by
  ml/holdout.py.
- The loader's comment (ml/db.py) said changes.csv stays a faithful
  record of what griffe said. It now says that the ingest writes the
  unpack folder as data/sdists. No code of the loader is changed. Its
  pattern takes off a place that is a .py or .pyi file; a place that is
  a folder would stay in the sentence. None is in the data.
- The test called the command with the real child in its refusal checks:
  a refusal that failed would have started an ingest of two packages.
  These calls now start stand-ins. And at its end the test stops any
  stand-in still running, so a failed case leaves none behind.
- Not changed: a few checks depend on the machine's speed (4 seconds for
  a stand-in to finish, 10 for a stopped run to end). A FAIL there on a
  busy machine is still a FAIL of that run.

**The same cases on the new code.** From all four folders (above the
working directory, behind a link, with `..`, from inside) the
explanation begins with `data/sdists/tiny/1.0/`. The namespace package
gives its one row from outside the working directory too, under griffe
2.5.0, 2.3.0 and 2.2.0. Ctrl-C in a second try, SIGTERM, SIGHUP: 0
children alive, and the run ended within a second. Killed outright, or
ended with Ctrl-backslash: 2 alive at that moment, 0 five seconds later.
Failing itself: 1 or 2 children started and not 6, the error after about
a second, 0 alive.

**Tested.** scripts/test_ingest_run.py has 67 checks, where it had 45.
The new ones: each of the six conditions of the refusal alone; run()
refusing; the data file missing or unreadable, and the command's note;
no default folder; the row from the four folders, the namespace package
from two, a version without the package's module, and ten texts through
the location alone; the working directory put back; what a failed child
printed; each second try with nothing running beside it; the three
signals, Ctrl-C twice; Ctrl-C in a second try; a stop while a killed
package waits; SIGHUP ignored, as under nohup; the run failing itself;
the run killed outright; the command's last line and exit code; the
test's own sweep. The script no longer resolves its temp folder. It gave
67 of 67 on Linux (Python 3.12.3) under griffe 2.5.0, 2.3.0 and 2.2.0,
with the temp folder behind a link, with the platform set to macOS, and
started in the background under nohup. That last setting failed at
first, on an earlier state of this part, and the fault was in the test:
a script started in the background passes on that Ctrl-C and SIGHUP are
ignored, and the stop cases send exactly these. The test's run now sets
the three signals itself.

Then 67 guards were broken one at a time in a copy of the code: 61
failed a check, 5 stopped the script with an error, 1 kept it from
ending within 240 seconds, and none went unnoticed. By kind: each of the
six conditions of the refusal dropped, the two together, the hashes
together, and the refusal of the command and of run() each switched off
or moved behind --restart; a missing or broken data file taken for one
that names nothing, the note left out; each of the three signals left
unhandled, an ignored one taken over, the note to stop not looked for,
waiting packages not cancelled, a stopped run taken for a whole one or
not reported, the handlers not put back; the children not killed, a
child in the run's own session, not told its parent, not watching, never
noticing, leaving what it unpacked; run_child leaving its child when
interrupted; a kill sent to a child that has ended; the source of a
killed child left behind; a killed package recorded at once, the second
tries out of order, beside each other or not reported; a kill, an error,
its message and a timeout each recorded as something else, the parent's
own limit gone; the working directory not moved, moved one level too
high or not put back; the unpack folder not resolved, ignored, or given
back its default; the place not made whole, a folder or a path with a
space not taken for a place, the run's folder kept in the text; a failed
child's output not shown; the real child importing from the working
directory; --out ignored, --restart not deleting, done packages started
again, a failed package not marked done, the header guard gone; the
list's limit, its ranks, its comment lines, two names swapped and one
missing; the command's exit code and its last line after a stop; and the
XProtect list on every system or deaf to BREAKRANK_NO_SKIP. On an
earlier state of this part a round of 58 had left two unnoticed. One was
a check that took the names of the holdout's files from the code it was
checking; it now names them itself. The other was a guard with nothing
to see behind it (a stopped run not starting a second try: the try is
cancelled or killed at once anyway); the guard was taken out.

**Run for real (Linux, 2 cores, 8,023 MB, Python 3.12.3, griffe
2.5.0).** On 24 Dec, in the evening, on this part as it stood then:
stopping and the children were as now; the working directory, the folder
as a place, the note and run()'s refusal came on 25 Dec.

- The first 40, the runner of aa4b00a beside the new one, one worker
  each. Expected: the same files. They were, byte for byte: 965 changes,
  262 releases, 40 packages, 5 failures (numpy), 40 done.
- Stopped with SIGTERM, twice. A run of the first 12, two at once. The
  signal came with 4 packages done and 2 children at work, the second
  time with 270 files of idna and urllib3 unpacked. Both times the run
  said that it was stopping, ended about half a second later with code
  130, and left no child and nothing in the unpack folder. done.txt held
  the 4. The same command again did the other 8, and the rows were those
  the 12 have in the run of 40: 76 changes, 83 releases, 12 packages.
- Killed outright (signal 9), four times, at different moments. Each
  time 2 children were alive at the kill and none five seconds later,
  and nothing was left in the unpack folder; once 1,176 files of
  setuptools were unpacked at the kill. The run's temp folder
  (breakrank-ingest-*) stayed each time, twice with the results of
  children that had finished their package in those seconds. The same
  command again finished the 12. Expected: the 76, 83 and 12 each time.
  Three times it was so.
- The fourth time it was not. The kill came while the run was writing
  charset-normalizer: its 2 rows were in changes.csv and its 7 in
  releases.csv, and the package was not yet in packages.csv or done.txt.
  The second run did the package again, so those 9 rows are there twice.
  This is not new. The runner of aa4b00a writes in the same order, the
  rows first and the done mark last, and there Ctrl-C could cut in
  between as well. The three signals no longer can; a kill still can. It
  is on the list for part b, which changes what a run keeps. Until then
  a run that was killed outright is started again with --restart, in its
  own folder, and not resumed.

On 25 Dec, on the code of this commit:

- The first 80, the runner of aa4b00a beside the new one, one worker
  each, the new one with its folder named relative to the working
  directory (`--out runs/first80`). Expected: the same files. A first
  run was made with the working directory one level higher than now, in
  the unpack folder of all packages. changes.csv was the same, 1,259
  rows byte for byte, but one release was not: sniffio 1.0.0 came out
  analysed and clean, where the old runner has it as failed ("griffe
  could not load any of ['reserve', 'sniffio'] in both versions").
  sniffio 0.0.0 has no module of that name. The unpack folder holds a
  folder sniffio, the package's own, and griffe takes a module's name
  for a path when such a path is in the working directory. The other way
  round is worse: a small package whose second version drops the module
  of its name gave a row for each public object of the first, 2 of 2,
  where the old code fails the pair. So the working directory went one
  level down, into the package's own folder, which holds only the
  versions. Run again: the same five files, byte for byte. 1,259
  changes, 511 releases, 80 packages, 6 failures (numpy 5, sniffio 1),
  80 done. The new runner took 6 min 45 s and the old one 5 min 58 s,
  side by side.
- Stopped with SIGTERM once and killed outright once, as on 24 Dec, the
  folder again named relative to the working directory. SIGTERM with 4
  packages done and 139 files unpacked: the run ended 0.6 seconds later
  with code 130, left no child and nothing unpacked, and the same
  command again gave the 76, 83 and 12. Killed with 8 done and 971 files
  of setuptools unpacked: 2 children alive at the kill, none five
  seconds later, nothing unpacked left; the same command again gave the
  76, 83 and 12, each row once.

**For the numbers of 42.1**, what that part left out. Its 45 checks and
its real runs were made on the machine named above, on 24 Dec. The
commands: `python ml/ingest/run_ingest.py --packages N --workers 1 --out
<folder>` for the new runner, and the run_ingest.py of aa4b00a with
`--packages N --workers 1` and BREAKRANK_NO_SKIP=1 for the old one,
started in a folder whose data/ held the list of 1 Sep, once for 40
packages and once for 150. The memory of the old pool's worker and of
the new child was read with `ps` (resident size) every 3 seconds during
the run of 150. The peak for one package is the largest resident size of
the children of a run of that package alone (getrusage). The five
monthly lists are the versions of top-pypi-packages.min.json in the git
history of hugovk/top-pypi-packages, committed on the first of July,
August, September, October and November 2026; the September one is
6becf8c. The new runner in those runs was the working copy of that day;
it became da1d76b after them. The 30 guards were counted there and not
named; this part names its own by kind.

**What this does not show.** No kill by XProtect and no kill by the
kernel was seen with this runner, as in 42.1. The 67 checks had not run
on macOS when this was written: 42.3 records that run. A child that ends
because its run is gone deleted what it had unpacked in the real cases
above and in the test; more was not tried. In the two seconds before
such a child notices, a new run in the same folder would work beside it;
a run started at once after a kill was not tried, and nothing keeps two
runs out of one folder. When the data file is built anew from new files,
its manifest no longer names the old ones, and then only the holdout's
two files mark an old folder. The time of a run of all 500 is not known.
The window is still the last 6 releases as of the day of the run.

### 42.3 The 67 checks on the first machine (25 Dec)

scripts/test_ingest_run.py was run once on the first machine on 25 Dec,
in the foreground, from the repository root, at f1aa5bc, the third
commit of this branch: 67 checks of 67 in 23 seconds (macOS 27.0.1,
Python 3.12.16 in .venv, griffe 2.3.0, pandas 3.0.5). The real data/ was
refused again, for the same six reasons as in 42.2. No ingest was run on
that machine.

### 42.4 Read a third time before the push: a stop that could not print, and the changes (25 Dec)

The third commit of this branch was made on the first machine on 25 Dec,
f1aa5bc, and 42.3 followed as 5f03e7b. Nothing was pushed. Before the
test ran there, the third commit was read again: four readers with one
question each, and after each a second reader who was told to refute
what the first had found. They read only. 41 findings came back: 40
confirmed by the second reader, 1 left uncertain, none refuted. Four
were marked to settle before a push, and 37 are smaller notes. The first
two of the four were tried here on the files of the third commit before
anything was changed (Linux, Python 3.12.3, griffe 2.5.0, the test's own
stand-in children, no network; the working file is not in the
repository). The other two were read.

**What was wrong.**

- A stop when the run can no longer print. On a stop the run printed
  "Stopping" first and stopped its children afterwards. When that line
  cannot be printed the print raises, and everything after it was
  skipped: the waiting packages stayed in the pool, the children were
  not killed, and the three signals stayed with the run, where they are
  only noted. Tried with a run of eight packages, two at once, one of
  them done and two children that never end, and the stop sent when the
  output was gone. Output a pipe whose reader has ended, Ctrl-C: 6
  seconds later the run had not ended and 2 children of 2 were alive.
  Output through `tee`, with `tee` ended by the same Ctrl-C as a
  terminal does it: the same. Output a terminal that was closed, Ctrl-C
  or SIGHUP: the same. With the output open, the same run ended 0.8
  seconds after the signal and left no child. Watched for 75 seconds,
  the case of the pipe went on: after a minute the two children came to
  their own end, the run started the next two packages, and nothing was
  recorded for the first two, because the run's temp folder, where a
  child's result is read from, was gone by then. It was on its way
  through the whole list. So "no child outlives a run", the third
  commit's own message, did not hold for a closed terminal, which is
  what SIGHUP stands for, nor for Ctrl-C when the output goes through a
  program that the same Ctrl-C ends. The second commit printed first as
  well, and so does the runner of aa4b00a; neither flushes that line,
  and the third commit does. No check could see it: every stop case of
  the test kept the run's output open, the one named "SIGHUP, the
  terminal closed" too, which sent the signal alone; and the real stops
  of 42.2 were SIGTERM to a run that could still print.
- The refusal could be passed by a spelling. `--out data/new/..`, with
  data/new not there: nothing can be read through a folder that does not
  exist, so no reason was found, and the header guard and the done list
  saw nothing either. The first file written then made data/new, and
  from that moment the same path is data/. Tried with a folder that
  holds a holdout.csv, a changes.csv and a done list of one name: 1
  reason for the folder, 0 for the same folder typed through `new/..`.
  run() then ran both packages there, the one that was done too,
  appended their rows to that changes.csv, and left a folder `new`. The
  second commit has the same lines. 42.2 says a folder inside the frozen
  one is free; this was a spelling of the frozen folder itself.
- "It then starts nothing new" (42.2, on stopping) said more than the
  code did. A package that waited for its second try was still handed to
  the pool after the note to stop, and a free thread could start a child
  for it, which was then killed with the others. Nothing was left and
  nothing was recorded. It was a sentence that was not exact, and a
  behaviour with no check.
- Two conditions that the third commit brought had no check. One: the
  package's own folder is made together with the folders above it, which
  is what lets the first package of a new run folder start; the test
  made that folder itself. The other: the real child takes the folder
  for the source as a full path before it gives it to its watcher, which
  deletes there after the child has changed its working directory. No
  check started the real child; one compared two lines of its text.

**The changes.**

- The children first. When a run is stopped or fails itself, the waiting
  packages are taken off the pool and the running children are killed
  before the run says that it was stopped. The line follows: "Stopped:
  finished packages are saved. Rerun the same command to pick up where
  you left off." If it cannot be printed, run() still returns that the
  run was stopped. The command then ends where it prints its summary,
  with Python's error for an output that is gone and exit code 1: not
  130, and not 0.
- A run folder typed with `..` in its path is taken for the folder it
  will be: the path is resolved, in the one class that names a run's
  files. So the refusal, the header guard, the done list and every write
  see the same folder. Other spellings are left as typed, so the
  messages still show the folder the way it was given.
- No second try is begun once the run was told to stop. One window is
  left, and the comment now says it: a thread whose child ends between
  the signal and the moment the run sees the note, at most half a second
  later, can take the next waiting package and start a child for it.
  That child is killed with the others.
- The three signals are taken over inside the block that puts them back,
  after the temp folder is made. Before, a run that could not make its
  temp folder ended with that error and left them taken over: in the
  process that had called run(), Ctrl-C was from then on only noted, by
  a run that was no longer there.
- The children are noted one by one as their packages are handed to the
  pool. Before, they were noted when the whole list was handed over. If
  the pool could not take a package midway (the system lets no more
  threads be started), the stop did not know the children that already
  ran, and the run waited for each of them to end before it gave its
  error.
- Comments now say what the code does: the run's docstring names the
  main thread (a handler can only be set there; called from another
  thread, the three signals do what they did before) and that more
  signals during a stop are only noted, so that a run which hangs while
  it stops is ended with Ctrl-backslash or kill -9; the watcher's
  docstring says that its deleting is one attempt and that the dead
  run's temp folder stays; process_package says that only what goes
  wrong inside the package is never raised, and names a third way in
  which griffe depends on the working directory (a relative line of a
  .pth file in the source is looked up there; in the runner of aa4b00a
  that was the folder the run was started in); "sniffio 0.0.0 came out
  analysed and clean" is now the pair 0.0.0 -> 1.0.0; the comment on the
  loader says that it takes off a place that is a .py or .pyi file and
  leaves a folder; the top comment counted three design decisions and
  lists four; the loader's own comment said "since 24 Dec" for what the
  commit of 25 Dec brought.

**The smaller notes.** Mended, besides the above, in the test: its call
of the command now refuses to run with the real child, where before only
the refusal cases set stand-ins and nothing held that; a wait that runs
out is a failure of its own and no longer passed over; the test's
clean-up at its end stops a run that a failed case left, before the
stand-ins, and anything it finds is a failure (it was one printed line,
and the script still said that all checks passed); the second try's
process number is read after the run and no longer at a moment when it
may not be written yet; a data file that can be read and names no file
is tried, where the header said so and no check did; the header says
which refusals are tried through the command and which through
frozen_reasons() alone.

Left as they are, and said here:

- Once a run has stopped its children it puts the three signals back,
  before it prints its line and returns. A second Ctrl-C about a second
  after the first can therefore end the command with a traceback in
  place of its last lines. No child is alive by then.
- While a run stops, a kill that the system refuses is tried again every
  0.2 seconds without a word. A handler that was not set from Python
  (Python inside another program) cannot be put back and would raise at
  the end of the run.
- Rows twice (42.2): the cause is any end of the run between a package's
  rows and its done mark. A kill is one. An error of the run itself at
  that point is another, a full disk for one, and 42.2 named the kill
  only. Part b.
- Two runs in one folder (42.2 names the limit): rows can also come out
  wrong, not only fail. If one run deletes a package's source while the
  other reads it, griffe passes over each file it cannot read, and the
  pair is written with what was left. Part b, with the lock.
- "The same row in any folder" is shown for changes.csv. A message in
  failures.csv can still hold the folder of the run, and since the
  folder is resolved it is the machine's full path: an error of a
  download or of unpacking names the place it wrote to. The runner of
  aa4b00a had data/sdists there.
- The place is found by its shape: text, a colon, digits, a colon, a
  space. A first line that had this shape without being a place would be
  rewritten. In the three versions of griffe used here (2.2.0, 2.3.0,
  2.5.0) the one-line explanation always begins with its place.
- Not tried: a run folder typed on a Mac in other letter case than it
  has on disk. If the system then names the working directory in the
  spelling on disk while the resolved path keeps the typed one, a place
  in a .py file is still written right and a namespace package's pair
  fails. Whether the system does that was not looked at: this is the
  finding left uncertain.
- A version whose folder is named exactly like one of the package's
  modules would be taken for that module. None is known.
- For a package with a module named like a folder of this repository
  (ml, api, data and so on), the runner of aa4b00a would have read the
  repository's own folder, and this one does not. So "the same rows as
  the old runner" is shown for the packages that were run. None of the
  282 top-level modules in the published data file has such a name.
- The test's clean-up kills by a process number read from a file, which
  is safe for as long as the number is not given out again. A few checks
  depend on the machine's speed, more than 42.2 named: "Ctrl-C, twice"
  sends the second 0.05 seconds after the first and shows that two in a
  row end the run like one, not that a second one during the stop is
  harmless. A broken guard can make the script slow: of the 79 broken
  below, four kept it going for more than 300 seconds.
- Not held by any check: a signal that arrives while a package's rows
  are written; Ctrl-backslash; run() called from another thread.

**Corrections to 42.2 and 42.3.**

- 42.2, "It then starts nothing new": see above.
- 42.2, "Then the two commits were read again", after the test run of
  19:17: the reading was made before that run.
- 42.2, "the smaller notes, and what was done": it names twelve of the
  fifteen. The other three: the test writes .pyc files into the
  repository's folders unless PYTHONDONTWRITEBYTECODE=1 is set (the
  commands used on the first machine set it; nothing in the repository
  does; git ignores those files); two names in the list are also names
  the project keeps out of its own texts (they are package names, in
  data, and stay); the first commit's texts describe what the second
  brings (nothing to do).
- 42.2, "Each point and the open question were tried on the committed
  code": so they were. Not tried there: that four conditions of the
  refusal had no check, the header's counts and the comments, which were
  read.
- 42.2, "the command's last line and exit code": the line is not the
  last one; the tables and the size on disk follow it.
- 42.2 gives no day and no command for its 67 of 67 and its round of 67
  guards. They were run on 25 Dec on the files of the third commit, in
  the way given under "Tested" here; the round of 58 on the evening of
  24 Dec, on a working copy that was not yet a commit, as were that
  evening's real runs. The outputs were kept in the machine's temp
  folder and are in no file of the repository.
- 42.2, "the largest run of this runner is 150": that run was made on 24
  Dec with the second commit's code. With the third commit's code, and
  with this one, the largest is the first 80. Of the kills of a whole
  run in 42.2, four were on 24 Dec and one on 25 Dec: the rows came out
  twice after one of the five.
- 42.3, "No ingest was run on that machine": in that session. The
  ingests of September were made on that machine. "The real data/ was
  refused again": frozen_reasons() named the six files; no run was
  started.

**Tested.** scripts/test_ingest_run.py has 79 checks, where it had 67,
in seven cases: 9 on the list, 19 on one run, 6 on the command, 14 on
the refusal, 9 on the row, 19 on stopping and 3 on the real child.
Twelve are new: a run that cannot make its temp folder; a resumed run
with its folder typed through `new/..`; the frozen folder typed that
way, and that nothing was made in it; the unpack folder made by the
first call, and a package's folder that a killed try left; the stop with
the output a dead pipe, and with the terminal closed; a pool that cannot
take its second package; the command stopped with its output gone; and
three with the real child. Others now look at more: after a stop, that
the three signals are put back and that no child was started for the
package that waited (the test's run writes a package's name to a file
when a child is started for it); that a killed package is not handed to
the pool again after a stop; the command's code 130 through its own
main(), where the check had put a stand-in in run()'s place; a data file
that can be read and names no file; that all eleven processes of the run
case are gone.

For the three checks with the real child, the child's own text is
started as a run starts it, in a pretend repository: its
ml.ingest.run_ingest is the real module, loaded from its file, with the
two functions that use the network replaced by an unpack of two tiny
versions, and everything else of ml is the real code. The folder for the
source is named relative to the working directory. The child gives the
row, and when the process that started it is killed outright it ends by
itself and deletes what it had unpacked. The check that compared two
lines of the child's text is gone.

Run on 25 Dec with `PYTHONDONTWRITEBYTECODE=1 python
scripts/test_ingest_run.py` from the repository root: 79 of 79 under
griffe 2.5.0, 2.3.0 and 2.2.0 (the other versions put first on
PYTHONPATH), with TMPDIR set to a link to the temp folder, with the
platform set to macOS, and started in the background under nohup. It
takes about 33 seconds here. An earlier state of the script, the same
but for one comparison (below), was also run six times in a row, three
of them with three busy loops beside it on the two cores: 79 of 79 each
time.

Then 79 guards were broken one at a time, each in a copy of ml/ and
scripts/ with one place changed, and the test run on the copy with 300
seconds allowed: 68 failed a check, 7 stopped the script with an error,
4 kept it from ending in time, and none went unnoticed. The 67 of 42.2
are among them, their texts moved where the code moved. The twelve new
ones: the run saying that it stops before it stops its children; the
line that it was stopped not protected, and not printed at all; a folder
typed with `..` taken as typed; a second try begun after a stop; the
folders above a package's folder not made, and a folder that is there
taken for an error; the real child taking the folder for the source as
it is given; the signals taken over before the temp folder is made; the
children noted only when the whole list is handed over; the handlers put
back only after a whole run; and, in the test itself, its refusal cases
run with the real child. The round ran before one last change to the
test: a comparison of a folder's contents that stopped the script when
the folder held a folder, and now fails its check. The six guards of the
refusal were broken again after that change, and the counts above are
with it. After the round and the real runs below, three comments in
run_ingest.py were reworded. No line of code changed: the file before
and the file after are the same once comments and docstrings are taken
out (compared as syntax trees), and the 79 of 79 above are on the files
of this commit.

**Run for real (25 Dec, Linux, 2 cores, 8,023 MB, Python 3.12.3, griffe
2.5.0), on the code of this commit.**

- The first 80, the runner of aa4b00a beside this one, one worker each,
  from 17:09 to 17:17 IST: `python ml/ingest/run_ingest.py --packages 80
  --workers 1 --out runs/first80` for this one, its folder named
  relative to the working directory, and the old run_ingest.py with
  `--packages 80 --workers 1` and BREAKRANK_NO_SKIP=1, in a folder whose
  data/ holds the list of 1 Sep. Expected: the same files. They were,
  byte for byte: 1,259 changes, 511 releases, 80 packages, 6 failures
  (numpy 5, sniffio 1), 80 done. They are also the files of the
  morning's run of 80 (42.2). This runner took 8 min 10 s and the old
  one 7 min 30 s, side by side.

Then six runs of the first 12, two at once (`--packages 12 --workers 2
--out runs/<name>`), each ended in another way, between 17:18 and 17:22
IST. Expected each time: no child left, nothing left in the unpack
folder, and, after the same command again, the rows that the 12 have in
the run of 80, each once: 76 changes, 83 releases, 12 packages. It was
so all six times.

- Stopped with SIGTERM, the output going to a file, with 4 packages
  done, 2 children at work and 174 files unpacked. The run printed
  "Stopped: ..." and "The run was stopped: 4 of 12 packages were
  finished in it.", and ended 0.56 seconds after the signal with code
  130.
- The output through `tee`, and Ctrl-C sent to the run and to `tee`
  alike, as a terminal does it, with 4 done and 340 files unpacked. The
  run ended 0.47 seconds later with code 1: it could not print its
  summary.
- The run in a terminal of its own, and the terminal closed, which makes
  the system send SIGHUP, with 4 done and 61 files unpacked. The run
  ended 1.0 seconds later with code 1.
- The reader of the output ended after three lines, as with `| head -3`,
  and no signal was sent. The run ended 2.2 seconds later with code 1,
  at the first line it could not print, the progress line of its first
  finished package. That package was written and marked done, and no
  child was alive when the run had ended.
- One child killed by hand (signal 9) while it was at work on
  setuptools, with 955 files unpacked. The run printed "killed (signal
  9); it runs once more at the end, alone", went on, ran setuptools
  again after the others, and ended with code 0 and 12 of 12. This is
  the second try through the pool, which the kill by hand of 42.1 did
  not have.
- The run killed outright (signal 9) with 4 done and 52 files unpacked.
  2 children were alive at that moment and none five seconds later, and
  nothing unpacked was left. The run's temp folder stayed, with the
  results of the two children, which had finished their package in those
  seconds.

**What this does not show.** Nothing of this commit has run on macOS
when this is written; 42.5 records the test there. No ingest runs on
that machine. The stop with a closed terminal was made with a terminal
opened for the trial, not with a window closed by hand. A kill by the
kernel or by XProtect was not seen. Rows twice after an end between rows
and done mark, and two runs in one folder, are open until part b. The
time of a run of all 500 is not known.

### 42.5 The 79 checks on the first machine (26 Dec)

scripts/test_ingest_run.py was run once on the first machine on 26 Dec,
in the foreground, from the repository root, at 9f2452e, the fifth
commit of this branch, with `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python
scripts/test_ingest_run.py`. It ended at 05:33 IST by that machine's
clock: 79 checks of 79 in 31 seconds (macOS 27.0.1, Python 3.12.16 in
.venv, griffe 2.3.0, pandas 3.0.5). Asked about the real data/,
frozen_reasons() named the same six files as in 42.2; no run was started
on it, and that session started no ingest.

### 42.6 A correction to 42.4: the exit code when the output is gone (26 Dec)

42.4 says that a stopped run whose output is gone "ends where it prints
its summary, with Python's error for an output that is gone and exit
code 1", and it gives code 1 for three real runs: through `tee`, in a
terminal that was closed, and with the output cut after three lines.
Those three codes are what the runs gave. As a rule the 1 is wrong. It
was found on the first machine on the evening of 25 Dec, before the 79
checks were run there: a small model of the same order of prints,
standard library only, ended with 120, and with 1 only when Python was
started unbuffered (-u).

The cause is on the Linux side. The environment of those trials sets
PYTHONUNBUFFERED=1. That was seen only on 26 Dec; it had not been looked
for, and the trials of 42.1 to 42.4 are taken to have run with it, which
their codes fit. On the first machine the variable is not set. An
unbuffered Python fails at the first line it cannot write, and the
command ends there with code 1. With Python's own buffering, which the
documented command has, the text that cannot be written stays in a
buffer, the flush at exit fails as well, and Python then ends with 120,
whatever the code was to be.

Tried on Linux on 26 Dec with the files of the fifth commit, each case
with the variable taken out and with it set (2 cores, Python 3.12.3,
griffe 2.5.0). Expected: 120 and 1 where the output is gone, 130 where
it is not, and nothing else different.

- The command with stand-in children, stopped with one package finished
  and two children that never end. Output to a file: 130 both ways.
  Output a pipe whose reader has ended: 120 with Python's own buffering,
  1 unbuffered. Output a terminal that was closed: 120 and 1. Each ended
  0.7 or 0.8 seconds after the signal.
- The three real runs of 42.4 again (`--packages 12 --workers 2 --out
  runs/<name>`, 13:50 to 13:53 IST). Through `tee`, Ctrl-C to both: 120
  after 0.73 seconds with Python's own buffering, 1 after 0.65
  unbuffered. The terminal closed: 120 after 1.43 seconds, 1 after 0.90.
  The output cut after three lines: 120 and 1.
- In all twelve no child was left. After the same command again, each of
  the six real runs had the rows of an unbroken run of the 12 made the
  same day, each once: 76 changes, 83 releases, 12 packages.
- scripts/test_ingest_run.py: 79 of 79 with the variable set and with it
  taken out, 33 seconds each.

So, in place of the sentence of 42.4: a stopped run whose output is gone
ends with a code that is neither 0 nor 130. It is 120 with Python's own
buffering and 1 when Python runs unbuffered. With its own buffering and
a pipe the command does not end where it prints its summary: the summary
goes into the buffer, and the command ends at its exit. The cut output
differs in the same way. Unbuffered, the reader had its three lines
before any package was through, and the run ended at its first progress
line, as 42.4 says. With Python's own buffering those lines reach the
reader only together with the first progress line, and the run ended at
the second.

Nothing else in 42.1 to 42.4 was found to depend on this. The 79 checks
hold the rows, the stopping and the kills, and they pass both ways here
and, without the variable, on the first machine (42.5). The child's own
code prints nothing, so what a failed child leaves as its last line does
not depend on it either.

The code is as it was: it promises a code that is not 0, and the test
asks for no more. One comment in main() said that such a run "ends
there"; it now names the two codes. No line of code changes with it: the
file before and the file after are the same as syntax trees.

## 43. Four things the ingest dropped, kept (26 Dec)

§38.11 listed what the fixer would do better with data the ingest does
not keep: the old and new parameter lists of a changed function, the
place a removed name moved to, `export_paths` in the table's `detail`,
and griffe's positions for a moved parameter. The catch-up run of §42
analyses every held release again, so it is the one run that can have
them for the whole history. This is that change. §42 said it would be
written in parts, one for each pull request; this part is long enough to
be a section of its own.

The shapes were agreed between the two sides on 26 Dec, before the code:
the keys of `detail`, a table for the lists and a column for the older
version of a pair (the API side's migrations 008 and 009, on main and
applied the same day), and that `moved_to` is not loaded until a sample
of it has been read by hand.

Written and tried on Linux on 26 Dec: 2 cores, Python 3.12.3, griffe
2.3.0, pandas 3.0.5, and a PostgreSQL 16.16 on the same machine. The
numbers of 43.1 to 43.9 are from there. What was run on the first
machine is 43.11.

### 43.1 What a run writes now, and what the loader does with it

- changes.csv has three columns more, at its end. `old_position` and
  `new_position`: where a moved parameter stood and stands. `moved_to`:
  where a removed name seems to have gone.
- releases.csv has one column more, `version_from`: the version a
  compared release was compared with. Until now the pair of a release
  where nothing broke was written nowhere: changes.csv has no row for
  it.
- signatures.csv is new: one row per function with a changed parameter
  in a pair, with the function's whole parameter list before and after.
- A folder that a run wrote before this is refused, as a changes.csv
  with an older header always was. The check now reads the headers of
  all three files, and `--restart` clears signatures.csv with the rest.
- ml/db.py puts into `detail`, each only when the file has the value:
  `export_paths` (a list), `old_position` and `new_position`, `old_kind`
  and `new_kind`, and `moved_to` once a switch is set (43.3). It writes
  the lists to the table `signature_change` and the older version to
  `release.version_from`, where the database has them. On a database
  without migration 008 or 009 it says so and loads everything else.

What does not change: every column a run wrote before has the value it
had (43.7). The published data file and scripts/build_bundle.py are as
they were, and the fixer reads none of the new values yet. The loader
still deletes no row, and no list.

### 43.2 Positions, kinds and export paths

**Positions.** griffe says where a moved parameter went, in a breakage's
`details`: `position: from 2 to 3 (+1)`. The ingest kept the one-line
message, which leaves that out. It is read now, for PARAMETER_MOVED only
and only in those words. The index is griffe's: the first parameter is
0, and `self` is counted. So it is not a number to show as it is; the
API side shows it, if ever, counted from 1 and without `self`. The
published data file has 6,906 PARAMETER_MOVED rows on 794 functions, and
none of them says where the parameter went.

A position of 0 is a value. `detail_of` left out every empty value with
`if v`, which would have left out the first parameter's position with
them. It now keeps a whole number, 0 included.

**Kinds.** For a parameter that changed kind, griffe's message has both:
`Parameter kind was changed: positional or keyword -> keyword-only`. All
596 PARAMETER_CHANGED_KIND messages of the data file read that way (457
to keyword-only, 139 to positional-only). The loader takes the two out
of the message, as it does a changed default's two values, and only
when both are one of griffe's five names. No new column and no re-ingest
is needed for it.

**Export paths.** `export_paths` has been a column of changes.csv since
6 Sep and is what the shipped score is computed from (§36.2). It is copied
into `detail` as a list, so that the table holds what the data file is
built from.

### 43.3 moved_to: the rule, and two looks at a trial before it was fixed

§38.11 wants it for one thing: a removed name that a release declares
elsewhere, so that an import can be rewritten.

**The first rule**, as the two sides had put it in words: the new
version has exactly one object of that name and kind at a path the old
version did not have. On the 44 packages of 43.7 it gave a value to 103
of 1,426 removals: kubernetes 90, databricks-sdk 5, h11 2, pytest-cov 2,
asn1crypto 2, cloudpickle 1, langsmith 1. Two of those that were read:

    databricks.sdk.service.billing.ActionConfiguration.create_time
        -> databricks.sdk.service.sandbox.Sandbox.create_time
    h11._events.ConnectionClosed.__repr__
        -> h11._util.Sentinel.__repr__

A method had been matched, by its name alone, to a method of a class
that has nothing to do with it. A member of a class is also not a name
anyone imports, which is what §38.11 asks for.

**The second rule**: only names declared at module level (a function, a
class, an attribute, a submodule), and only when the old version
declares exactly one of that name and kind, the removed one, and the new
version exactly one. 5 of 1,426. One of the five was read as wrong:

    kubernetes 35.0.0 -> 36.0.0
    kubernetes.client.api.scheduling_v1alpha1_api
        -> kubernetes_asyncio.client.api.scheduling_v1alpha1_api

Checked in the two sdists: 35.0.0 has one top-level package,
`kubernetes`; 36.0.0 has two, `kubernetes` and `kubernetes_asyncio`, and
the module is in the second only. A distribution that ships two trees
with the same names would get a "move" for every name the first tree
drops.

**The rule as it is** adds: under the same top-level module. 4 of
1,426, in two packages:

    pytest-cov 5.0.0 -> 6.0.0
      pytest_cov.plugin.CoverageError    -> pytest_cov.CoverageError
      pytest_cov.plugin.PytestCovWarning -> pytest_cov.PytestCovWarning
    cloudpickle 2.2.1 -> 3.0.0
      cloudpickle.cloudpickle_fast.dump  -> cloudpickle.cloudpickle.dump
      cloudpickle.cloudpickle_fast.dumps -> cloudpickle.cloudpickle.dumps

Not one of the four has been checked against its package's source. A
removed re-export is given none: the object is still declared where it
was. Names under a package's tests are not counted on either side.

**What this was, and what follows from it.** The rule was changed twice
after its output on 44 packages had been looked at. No pass mark existed
then and no sample had been drawn, so nothing was measured and then
moved. But those 44 packages cannot now be the test of the rule. The
hand-check therefore draws its sample from the catch-up's rows of
packages outside these 44, its pass mark is written before anyone
reads, and both readers read, as in §41.8.

**The switch.** The API puts `moved_to` into the sentence the site
shows as soon as it is in `detail` (api/services/explanation.py). So
the ingest writes it into changes.csv and the loader leaves it there:
`LOAD_MOVED_TO = False` in ml/db.py. That line changes in a pull request
of its own, after the hand-check has passed and both sides have agreed.

A rule this narrow names few: 4 of 1,426 here. That is the price of
saying nothing where two readings are possible.

### 43.4 The parameter lists

One list pair per function that has a PARAMETER_* row in a pair of
versions, however many of its parameters changed: the function's whole
signature before and after. Each parameter is `{"name", "kind",
"default"}`, in signature order. `kind` is one of griffe's five names
(positional-only, positional or keyword, variadic positional,
keyword-only, variadic keyword). `default` is its source text, or null
without one. `self` and `cls` are in the list.

Three things that are not as griffe hands them over:

- `*args` and `**kwargs` have no default in any source. griffe gives
  them `()` and `{}`. They are written as null.
- A list is written whole or not at all: no list if one of the
  function's parameters has no kind, or if either side cannot be read.
- griffe hands over the new function and, on the breakage, the old
  parameter, which knows its function. A breakage with no old parameter
  (one that was only added) has nothing of the old function on it, so
  the old function is then looked up by the same path in the old
  version.

A run keeps them in signatures.csv as JSON text. The loader sends a list
only beside a PARAMETER_* row of the same function in the same load, as
an upsert on the table's key (release, function), and deletes none
(43.6). The published data file has 10,662 PARAMETER_* rows on 2,543
functions; one of them, `redis.client.Redis.__init__` from 7.4.1 to
8.0.0, has 49 such rows and would have one list.

### 43.5 version_from

A run writes it for every release it compared, `analysed` or
`analysed_clean`, and leaves it empty for every other. It is the older
side of the pair the runner ran, not something read back out of the
order of versions.

The loader sends it with the verdict, and the rule for a release already
in the table is rule B's (§33.9) again:

- today's files compared the release: the column is written, as NULL if
  the files do not say with what. A releases.csv from before this has no
  such column, and a clean release from it is written with NULL. Nothing
  is guessed from the order of its neighbours.
- the status written is an earlier run's (rule B kept it), or says only
  that today's run did not compare the release: the column keeps what
  the table has. The verdict there is still the earlier run's, and so
  is its older side.
- a release the files cannot establish (`unknown`): the column is never
  named.
- a release whose rows in changes.csv name two older versions, which a
  file put together from two runs can hold, is given none.

### 43.6 The scripts that delete rows

The loader writes a list only beside a PARAMETER_* row, and deletes
neither. So when scripts/db_prune.py or scripts/db_drop_versions.py
deletes rows, it now removes, in the same transaction and after the
rows, the lists of the releases that lost rows whose function has no
PARAMETER_* row left there. A function that keeps one such row keeps its
list, and no other release is looked at. Each dry run counts those lists
with the rows about to go taken as gone. scripts/db_extras.py, which is
read only, counts every list in the table that has no such row and
prints the statement that would remove them, without running it. On a
database without migration 008 none of the three names the table.

Both deleting scripts run with the owner's connection. The role the
load job gets may not delete anywhere (43.9).

### 43.7 The 44 packages again: no earlier column changed

The trial of 26 Dec, repeated with this code: every 8th package of the
published data file by rank from the 4th, 44 packages with 399 held
releases, each package's held releases analysed again as one chain with
the runner's own per-package function, and the rows compared with the
data file's on version_from, export_paths, message, old and new value,
is_private, module_depth, public_depth, inherited_by and score.

- Before the change (the runner of §42): 3,592 of the 3,592 held rows
  equal, none missing, none extra. 225.1 seconds of package time.
- With this code: 3,592 of 3,592 equal, none missing, none extra. 219.6
  seconds. The 30 releases whose status differs are the same 30 as
  before, all held as `unknown`: 21 come out as no_baseline, 9 as
  analysed_clean.

What is new in those rows: both positions on all 1,249 PARAMETER_MOVED
rows, a 0 among them on 4, and on no row of another kind; `moved_to` on
4 of the 1,426 OBJECT_REMOVED rows (43.3); 374 lists for the 374
functions that the 1,689 PARAMETER_* rows are on, none missing and none
without a row, 566,816 characters of JSON; and a `version_from` on each
of the 344 compared releases (262 analysed, 82 clean) and on none of the
other 55.

The trial was run three times, once for each state of the moved_to
rule: 218.8, 237.5 and 219.6 seconds, with the rows equal each time. The
second ran while other tests used the same two cores. Between the first
and the second, pandas in that environment was changed from 3.1.2 to
3.0.5, the first machine's version.

### 43.8 The tests

Expected values were written before the code ran on them.

- scripts/test_ingest_fields.py is new: 53 checks on a package of four
  small versions, through the real differ, the runner's per-package
  function, the files it writes and the loader's reading of them. On its
  first run 13 of the 53 failed, all from two mistakes in the test
  itself. One was in its package: a name that 1.0 re-exported from a
  public function was to become a function of its own, and griffe walks
  each object once, by its old path, so that row comes only if the
  re-exporting module is walked first. The function behind it is now
  private. The other took the rows of two pairs into one table by
  function and parameter, where the later row replaced the earlier. No
  expected value about the new columns was wrong. 53 of 53 since, also
  under griffe 2.2.0 and 2.5.0.
- scripts/test_ingest_run.py: 79 checks before, 86 now. The stand-in
  children hand over a list and a version_from, and the real child's
  case reads both back. 86 of 86 with PYTHONUNBUFFERED set and with it
  taken out (§42.6), 33 seconds each, and under griffe 2.2.0 and 2.5.0.
- scripts/test_db_loader.py: 69 before, 87 now. The first run of the new
  cases ended with an error: the stand-in connection gave no count of
  lists, and the loader now takes no answer as 0. Then one of the 18 new
  checks failed, from the test's own data (a list meant for a package
  the load does not write carried the written package's name).
- scripts/test_db_drop.py: 59 before, 81 now. Two earlier expected
  values changed with the code: what `delete()` reports now has the
  lists in it, and a dry run of db_prune reads the catalogue once more.
- The other 26 test scripts of the repository end as they do on main,
  each with the same number of checks, both trees run here with the
  same interpreter and libraries. One of them, scripts/test_eval_run.py,
  fails one check here on main as on this branch, a check on the
  interpreter the tool runs on.

**Each new condition broken once.** 56 conditions of the new code were
changed one at a time, and the tests run on each: 53 were noticed by a
check that failed, 3 by a test that ended with an error. The first pass
had reported one thing more: the unbroken fields test failing 4 checks
at the end. That was the pass itself. A file changed and put back within
one second, to the same size, was run from Python's bytecode cache of
the changed file. Run again with no cache written, all 56 were noticed
and the four unbroken tests passed.

### 43.9 On a real PostgreSQL 16

A database built from main's nine migrations with the repository's own
runner, and a role with the rights agreed for the load job: SELECT,
INSERT and UPDATE on the six data tables and on signature_change, USAGE
on the four id sequences, and nothing else.

**The fields test's package, loaded as that role.** 25 rows, 4 releases,
10 lists. The six PARAMETER_MOVED rows have their positions as JSON
numbers, 0 among them; the two PARAMETER_CHANGED_KIND rows both kinds;
three rows `export_paths` as an array; no row `moved_to`. The releases
read 1.0 no_baseline with no older version, 2.0 analysed with 1.0, 3.0
analysed_clean with 2.0, 4.0 analysed with 3.0. A second load of the
same files left every count as it was.

**Rule B.** The files of a later run whose window starts at 2.0, which
call 2.0 no_baseline: 2.0 stayed analysed with its 24 rows and with 1.0
as its older version.

**Files from before these columns, loaded over that.** 3.0, clean in
them, went to NULL, as 43.5 says. The six positions left `detail`, since
a load replaces a row's whole `detail`; the kinds and the export paths
stayed, both being in the earlier columns. The ten lists stayed. Loading
the run's own files again brought the positions and 3.0's older version
back.

**db_prune.** Files in which 2.0 was analysed again with three rows
fewer (both rows of one function, one of two of another). The dry run:
3 superseded rows, and 1 list with them. As the load role, `--yes` ended
with "permission denied for table prediction" and changed nothing. With
the owner's connection: 3 rows deleted, 1 list removed, the count of 2.0
set to 21. The function that kept one row kept its list. A second dry
run had nothing to do.

**db_extras and db_drop_versions.** With two lists left alone by hand,
in two releases, and one version-string row added to one of the two:
db_extras counted 2 of 9 and printed the statement. db_drop_versions
counted 1 row and 1 list in its dry run, and with `--expect 1` deleted
the row and the one list of the release that lost it. The list of the
other release stayed, as 43.6 says.

**A database with migrations 001 to 007 only.** The loader said that 008
and 009 are not applied and loaded the 25 rows, positions included,
since the keys of `detail` need no migration. The two deleting scripts
and db_extras said there is no such table and named it in no statement.

**The 44 packages of 43.7, loaded as the load role.** 44 packages, 399
releases, 3,592 rows, 374 lists, 1.2 seconds, and the same again on a
second load. Positions on 1,249 of 1,249 PARAMETER_MOVED rows, kinds on
5 of 5 PARAMETER_CHANGED_KIND rows, `export_paths` on 3,028 rows,
`moved_to` on none. A `version_from` on all 344 compared releases and on
no other; the table reads 143 of them analysed and 201 analysed_clean,
since a release whose only rows were its version strings is written
clean (§33.5). Read back out of the table, the 374 lists and the 399
older versions are the files'. No list without a PARAMETER_* row of its
function, and no such function without a list. signature_change takes
1,040 kB there, against the breakage table's 4,672 kB.

### 43.10 Left for the next part, and two sentences

Not in this part: the catch-up and the nightly mode, the check of a
catch-up against the data file and against the table, and griffe pinned
to 2.3.0 in requirements.txt. They are the next pull request. The data
file does not carry the new values, and R1 does not read the positions
(§38.11's fourth point). The sentence templates and docs/api-contract.md
are the API side's; the keys were sent over as text.

Two sentences in comments that spoke of what would sound good to a
listener, one in ml/features/labels.py and one in scripts/day1_demo.py,
are reworded, as one at the top of run_ingest.py was before §42's pull
request was merged. No code changes with them.

### 43.11 The checks on the first machine (26 Dec)

The four test scripts were run once each on the first machine on 26 Dec,
in the foreground, from the repository root, at 3d881ef, the fourth
commit of this branch, each with `PYTHONDONTWRITEBYTECODE=1
.venv/bin/python -B` and the script's name. The last ended at 21:40 IST
by that machine's clock.

- scripts/test_ingest_fields.py: 53 checks of 53 in 1.3 seconds.
- scripts/test_ingest_run.py: 86 checks of 86 in 31.6 seconds.
- scripts/test_db_loader.py: 87 checks of 87 in 1.2 seconds.
- scripts/test_db_drop.py: 81 checks of 81 in 0.8 seconds.

macOS 27.0.1, Python 3.12.16 in .venv, griffe 2.3.0, pandas 3.0.5. No
database was used, and no ingest was run on that machine.

## 44. A run that starts from the published data (26 to 28 Dec)

§42 prepared the ingest for runs on another machine and §43 kept four
things it had dropped. Both were for one run: the catch-up. It analyses
again every release the dataset holds, so that the new fields are there
for the whole history, and after them every release that has come out
since 19 Sep, the dataset's last day, for all 500 packages of the list.
After it, a run every night takes only what is new. This section is the
ingest and the loader for those two runs, and the two checks that stand
between a run and the table.

The rules were agreed between the two sides on 26 Dec, before the code.
In short: the catch-up is made with griffe 2.3.0 and Python 3.12, what
the data file was made with; a held release is analysed again in the
chain it was in, and every newer release follows; nothing the dataset
holds may come out different, only added keys may; what the run finds
for a release the dataset holds without a verdict is taken only in the
cases listed in 44.3; a held release that cannot be had keeps its rows
and its status, and more than 5% of them stops the run; the load is
made by a role that can add and update and cannot delete. One rule more,
rule D of 44.5, was asked for by the API side on 27 Dec. On 28 Dec it
answered the questions this section had left: the list of releases a run
does not pick up (44.1), a run with the files backwards (44.14), three
corrections by hand (44.15), and the terms of the hand-check of moved_to
(44.16) come from there. Its question what becomes of a new release that
fails to download changed the code (44.2).

Written and tried on Linux from 26 to 28 Dec: 2 cores, 8 GB, Python
3.12.3, griffe 2.3.0, pandas 3.0.5, and a PostgreSQL 16.16 on the same
machine. PyPI's answers are those of 26 Dec, 21:39 IST, where nothing
else is said. What was run on the first machine is 44.19.

Three trials of all 500 were stopped before their end, each by what it
found: memory and time (44.6), the disk (44.8), the order a package's
files are read in (44.9). The fourth ran through (44.12).

### 44.1 Which releases a run takes

`download.plan_releases` chooses them, from what the data file holds of
a package (version and status) and what PyPI lists today.

**A package the dataset holds.** Its held releases that were in a chain
(analysed, analysed_clean, analysis_failed, no_baseline, unknown), in
version order, and after them every release with a higher version than
the newest of them that the lister takes today. A release held as
yanked or as having no source was never in a chain and is not in this
one.

That the held releases, in version order, are the chain the dataset was
made from was not assumed. In the data file every one of the 1,141
analysed releases was compared with the release before it in that order
(`version_from` is that release, 1,141 of 1,141). The first release of
a chain is held as no_baseline (177 packages), unknown (168) or
analysis_failed (4), never with a verdict. Ten packages have a chain
that is not in date order (a fix for an older line published later), so
the order is the version's, not the date's.

**Newer is by version.** A release published after 19 Sep under a lower
version than the newest held one is not picked up: pydantic 1.10.27,
where the dataset holds 2.13.5. Put between two held releases it would
change what the later one is compared with, and a held row would
change. The two sides agreed on 28 Dec to leave these out for now, if
the run lists them. It does, since that day: packages.csv has them by
version in a new column, `not_picked_up`, the run prints them at its
end, and `check_run.py` lists them. For a package the dataset holds they
are the releases that came out on the dataset's last day or later, are
lower than the newest held one, and are not held; for one it does not
hold, those that came out after that day and are lower than the newest
of its window. On 28 Dec that was 68 releases of 13 packages, as many as
were counted on 26 Dec:

| held in the dataset | | not held | |
|---|---|---|---|
| litellm | 8 | fastmcp | 10 |
| pydantic-ai-slim, pydantic-graph | 6 each | fastmcp-slim | 10 |
| grpcio-status, grpcio-tools, xxhash | 5 each | grpcio-health-checking | 5 |
| grpcio | 2 | uuid-utils | 3 |
| pydantic (1.10.27) | 1 | dbt-core | 2 |

A run names what came out since the last day of the data it starts
from, not every such release there ever was. So it is the catch-up's
packages.csv that has these 68. The README has the limit in its list,
and the roadmap the way out of it.

**A held release is asked for by its version**, not through the lister's
filter: a pre-release that was analysed when the package had nothing
else is analysed again, though the lister would skip it now. A version
PyPI spells another way (1.0 held, 1.0.0 listed) is found, and keeps
the dataset's spelling.

**A held release that cannot be had today** (PyPI no longer lists it,
its source distribution is yanked, or it has none) stays in the chain
with no address. The chain breaks there, as it does at a download that
fails: the release after it is not compared with the one before it, a
pair that never existed.

**A package the dataset does not hold**: the last six releases that
were there on 19 Sep, the window an ingest of that day would have
taken, and every release with a higher version. If nothing was there on
that day, the last six.

**With --new-only** the chain starts at the newest held release, which
is then only the baseline for what came after it. Nothing older is
looked at.

The lister for a run without the dataset is unchanged: its filter was
moved into a function of its own, and on PyPI's answers for all 500
packages, with windows of 6 and of 15, the old and the new lister gave
the same result 1,000 times of 1,000.

What a catch-up would take, counted on those answers (no download):

| | |
|---|---|
| packages with held releases in a chain | 349 |
| their held releases | 3,143 |
| of those, to be had today | 3,143 |
| their newer releases | 1,833 |
| packages not held | 151 |
| their releases (window and newer) | 1,473 |
| releases in all | 6,449 |
| pairs | 5,953 |

Not one held release is gone, yanked or without source. The most new
releases: litellm 127, openai 75, fastcore 71, boto3 64, botocore 64,
fastapi 64. Of the pairs, 2,794 end on a held release, and the data
file compared 2,672: 122 held releases have no verdict today though a
release stands before them in their chain (64 unknown, each after an
analysed release; 57 analysis_failed; 1 no_baseline), and a catch-up
compares them for the first time.

### 44.2 What a run writes for a held release

    python ml/ingest/run_ingest.py --packages 500 --catchup --workers 4
    python ml/ingest/run_ingest.py --packages 500 --new-only --held latest.sqlite

`--held` names the data file; without it, it is the one in the
repository. Both options refuse to start unless griffe is 2.3.0 and
Python is 3.12 (`unpinned`), and requirements.txt pins that griffe; a
test keeps the two numbers the same.

**A held release gets a row in releases.csv only when the run has a
result for it.** A load writes what releases.csv says. So a held
release the run could not analyse again gets no row, and the table goes
on saying what it said. Until now a release whose download failed was
written analysis_failed, and the first release of a segment
no_baseline, whatever stood before.

| what happened to a held release | releases.csv | held_left.csv |
|---|---|---|
| compared | analysed or analysed_clean | |
| first of its segment, held without a verdict | no_baseline | |
| first of its segment, held with a verdict | | no_predecessor |
| the comparison raised | | griffe |
| the download failed | | download_failed |
| PyPI no longer has it | | not_listed, yanked, no_sdist |
| no release beside it could be had | | alone |
| the package: no module, list unread | | no_module, list_releases |
| the package: timed out, killed twice, broke the pipeline, left out on a Mac | | timeout, killed, pipeline, skipped |
| on the reviewed list, and held with a verdict (44.11) | | reviewed |

held_left.csv is new, written by a catch-up only: package, version,
what the dataset holds it as, the reason, the error's text. Every held
release of a finished package is in one of the two files, never in
both and never in neither.

**A new release that fails** is one of two things (since 28 Dec; the API
side had asked whether a new release that fails to download is tried
again the next night, or stored as failed and skipped):

| what happened to a new release | written | tried again |
|---|---|---|
| its file did not come, after three tries | nothing, for it and for every release after it | the next run |
| the package's process ran out of time, was killed or broke, or PyPI's list did not come | nothing, for the whole package | the next run |
| its file came and cannot be unpacked, or holds no module, or the comparison raises | analysis_failed | no |

Until that day the first line was analysis_failed too, and the answer
would have been "stored as failed and skipped". A release written as
analysis_failed is held from then on: the next night starts at it, never
looks at it again, and has nothing to compare its successor with
(`no_baseline`). One evening of a bad line would have cost two verdicts
for good. Now such a release leaves only its row in failures.csv (stage
`download`), which says how many releases wait: it and everything after
it, because a run never looks below the newest release it holds, so a
later one written tonight would hide it for ever. The same when it is
the release before that did not come, the newest held one: what is new
waits rather than being written with no baseline. The next run starts
from the same place. A release that fails every night holds its package
up until somebody looks, and is in failures.csv every night.

The other kind is not tried again on purpose: the same file gives the
same result. A run without the dataset has no next run, and writes
analysis_failed as before.

With --new-only a held release is never analysed again and never gets a
row. If PyPI no longer lists the baseline, that is one row in
failures.csv (stage `baseline`), and the first release after it has no
baseline. A night on which nothing came out for a package downloads
nothing and is no failure.

**run.json** says how a run was started: the option, the data file's
name and sha256, its last day, the number of packages, griffe, Python,
and the lines of the reviewed list the run read (44.11). A folder is
carried on only the way it was begun: packages that are done are not
done again, so a folder begun without the dataset and carried on with
--catchup would hold both kinds side by side, and nothing in its files
would say which.

`process_package` returns six lists now, the sixth the held releases
left; the child is given what the dataset holds of its package, and of
no other, in a file of its own.

### 44.3 The check without the database

    python scripts/check_run.py            exit 0: may be loaded, 1: not

It turns the run's files into the records a data file would hold, with
the data file's own builder, and holds every held release against the
published file.

| held as | the run finds | then |
|---|---|---|
| analysed | the same rows | the same |
| | other rows, or none | stop |
| analysed_clean | nothing changed | the same |
| | rows | stop |
| either of the two | nothing: on the reviewed list, left alone by the run | kept as held, and named (44.11) |
| no_baseline | no_baseline | the same |
| | compared, nothing changed | listed |
| | compared, rows | stop unless reviewed |
| unknown | no_baseline, or compared and clean | listed |
| | compared, rows | stop unless reviewed |
| analysis_failed | no_baseline, or compared and clean | listed; the load keeps analysis_failed unless reviewed |
| | compared, rows | stop unless reviewed |
| any | not analysed again | listed with its reason |

The same rows: every row of the release, on every column the data file
has for a change but its two usage counts, which a run does not make.
The release's date too. Reviewed: a line in
ml/ingest/accepted_releases.txt, a package and a version, added after
both sides have looked. The list was empty until 28 Dec and holds the
22 releases of 44.12 now. What a line means for a release held with a
verdict is 44.11. That a release held as no_baseline stops the run when
it comes out with rows was this side's addition to the rules of 26 Dec;
the API side agreed to it on 28 Dec.

Of the releases not analysed again, those that could not be had are
counted (not_listed, no_sdist, download_failed, list_releases, timeout,
killed, pipeline, skipped), and more than 5% of the held releases stops
the run: 158 of 3,143. Not counted: a release yanked since, which says
nothing about the run; the releases beside a missing one
(no_predecessor, alone); and a release held as analysis_failed, which
is as it was whatever the reason. A release held with a verdict whose
comparison raises now, or whose package has no module now, stops the
run: that is not the network.

The run itself is checked first: started with --catchup from this data
file, with the pinned griffe and Python; every package done; every
package of the data file among them (`--partial` judges a run on fewer);
its two files in agreement; every held release in exactly one of the
two files. For a --new-only run the check is that no held release is in
its files at all. check_run.json has every list in full.

### 44.4 The check against the table

    python scripts/check_table.py          exit 0: the load may run, 1: not

In the job that loads, before the load. It reads only, in a
transaction opened read-only, so the database itself refuses a write.

**The table against the data file.** Every row of the file is in the
table and the same on what both have: message, is_private, module
depth, inherited_by, path length's score, and the export paths and the
older version once the table has them. The file's user_count is the
table's usage_index count of the symbol, 0 where it has none, and its
alias_user_count the most over the symbol and its export paths. A
release the file holds with a verdict has that verdict, that count,
that date, and no other row.

The table holds more than the file, and that stops nothing. It is the
union of every run: rows on releases the file does not hold (the
aged-out rows of §8), and a verdict, with its rows, on a release the
file did not compare. The first release of a package's window is
no_baseline in the file, and the table keeps the verdict an earlier run
made of it when the window began earlier (rule B, §33.9). The first
version of this check stopped on such a release; it was written
against a table built from the data file alone, which has none. Both
kinds are counted and listed. So is a row with no score in the table
yet: the load gives it its first. And so the check still passes after
a catch-up has been loaded.

**The run against the table.** What the load would send is built by the
loader's own functions. A row that is there has to be the same in every
typed column (in_dunder_all and is_top_level among them, which the data
file does not have), and every key of its detail has to be in the new
detail with the same value (the deprecation keys among them). Only
added keys may differ. A score that is there stays what it is. A
verdict keeps its status, its count and its older version, which the
run may not leave out either (the first version of this check let that
pass; found on 27 Dec, with rule D). Files the loader would refuse by
rule D (44.5) stop here first. A release the table holds without a
verdict that now comes with rows stops the load unless it is reviewed.
Rows the table has under a compared release that the run does not send
stop the load on a release of the data file; on any other they are
counted, and are db_prune's to remove, by hand, with the owner's
connection.

### 44.5 The loader: add and update only, and rules C and D

    python ml/db.py --no-usage --path-scores

`--no-usage` leaves usage_index alone; usage.csv need not be there.
`--path-scores` writes path length's score for the rows of this load.
`--scores` reads data/features.csv, which a run that only adds releases
does not have, and replaces a version's scores whole, with a DELETE.
The score needs neither: it is minus the public depth, the fewer of the
module depth and the depth of the shortest export path, and both are in
changes.csv (`path_score_map`; a test holds it against the scores
scripts/build_bundle.py gives the same rows). The scores go under the
model_run row `path-length`, which has to be there, since its numbers
are measured ones and this run measures nothing. A score that is there
and the same is not written again. No statement of such a load
deletes.

**Rule C.** A release the table holds as analysis_failed, with no rows,
is not made analysed_clean or no_baseline by today's files: it stays
analysis_failed until it is named in accepted_releases.txt. sniffio
1.0.0 came out clean where it had to fail (42.2), and a wrong "nothing
broke" is the worst thing the site can show. Nothing of the file's
finding is written for a release that is kept. It holds in every load,
not only this one.

**Rule D.** 43.9 showed what a load of files from before 26 Dec does to
a table that a newer run has been loaded into: the two positions leave
the rows of moved parameters, the older version leaves the clean
releases, and the load ends like any other. Not to do it was left to
people to remember. The API side asked on 27 Dec that the loader refuse
it by itself, for example when the files lack the new columns and the
table has version_from filled. It does now, in every load. When
releases.csv has no version_from, or changes.csv no old_position and
new_position (a file is written with its whole header, so a missing
column was never written), the loader asks the table for three things
before it sends anything, and each is enough to stop:

- a release these files call clean, without saying what it was compared
  with, where the table says it;
- a row with a moved parameter's positions;
- a parameter list.

version_from filled is no sign by itself. changes.csv has always named
the older side, so a load of older files fills the column too, for
every release with changes: 1,141 with September's files (44.13). By
that sign the second load of the same files would be refused, and every
load has to be safe to repeat. The three things above cannot come from
an older file. So older files are loaded into a table that has only
ever had older files, as often as wanted, and not after the first newer
run. That holds for the frozen dataset on the first machine too: once
the catch-up is loaded, it can no longer be, which is what the rule is
for. The dry run says of such files that a table may refuse them.

A run in which nothing broke has a releases.csv and no changes.csv (a
file is written with its first row); the loader now loads its
releases. A run that analysed no release at all is said to have
nothing to load, and no database is asked.

### 44.6 What the first full trial found: memory and time

The first trial of all 500 was stopped at 96 packages, after 18
minutes: the kernel had killed litellm's process at 4.7 GB.

**Memory.** griffe 2.3.0 remembers, for every class it was ever asked
about, what its dataclasses extension worked out for it
(`functools.cache` on a function that takes the class). The class is
the key, so it is never freed, and with it its module, its package and
the whole loaded version. A package with one dataclass kept every
version of its chain in memory to the end. Over six versions nobody
saw it. A catch-up makes a chain of every release since: 136 of
litellm.

Found by loading versions one after the other and counting what was
alive: of idna (no dataclass) nothing stayed, of litellm everything
did, 147,000 names and 56,000 parameters a version. The memory of one
process, after each of the five pairs of six litellm versions:

| | after pair 1 | 2 | 3 | 4 | 5 | peak of the package |
|---|---|---|---|---|---|---|
| before | 382 MB | 516 | 650 | 796 | 942 | 1,172 MB |
| after | 382 MB | 405 | 391 | 401 | 414 | 612 MB |

The change: `diff_series` empties what griffe remembers each time it
drops a version (`drop_griffe_caches`). Not by the function's name,
which is griffe's own and private: by looking, in every griffe module
that is loaded, for anything that can be cleared. A cache only saves
work, so no row changes: fastapi's 74 releases gave the same 242 rows,
the same releases and the same lists before and after (one digest).
Forcing a collection after every pair as well was tried and left out:
it changed the peak by 3 MB and cost a quarter more time on fastapi
(about 100 s against 76 to 88 s).

The test for it found one thing more. On a dataclass attribute whose
default changes, griffe 2.2.0 and 2.3.0 give two rows (the attribute's
value, and the default of the parameter the dataclass makes of it) and
griffe 2.5.0 gives the second only. So with another griffe a held row
does come out otherwise, which is what the pin is for.

**Time.** Six litellm versions take 95 to 100 seconds, some 16 seconds
a version, so 136 take about 37 minutes, and the limit per package was
30. That limit was set for a window of six releases (the note in
`process_package`). It is now for one window: a chain longer than
`--versions` gets as many limits as it has windows, a begun one
counting as whole (`limit_for`: 7 releases two limits, 136 twenty-
three). The child sets its alarm again once it knows its chain, and
tells the run that started it, which would otherwise kill it at the
first limit. A run without the dataset never has a longer chain, and
nothing changes for it.

### 44.7 A hard kill, two runs in one folder, a message with a folder in it

Three things 42.2 and 42.4 left for this part.

**Rows written twice.** A package's rows are appended to the run's
files and then its name to done.txt. A run that is killed outright in
between leaves the rows without the name, the rerun does the package
again, and its rows are in the files twice. Killed in the middle of a
row it leaves half a line, and the next row is joined to it. So after
every package the run writes down how long each of its files is
(written.json, put in place whole), done.txt among them, and a rerun
cuts every file back to that length before it reads done.txt
(`cut_back`). Whatever was written later goes: at most one package's
rows, and its name if the kill came after the name and before the
lengths. A file that was not there at the last finished package is
removed, since its header comes with its first row. A file that is
shorter than written down was changed by something else (a name taken
out of done.txt by hand, with its rows still in the other files), and
that folder is refused. A folder with no written.json is carried on as
before.

**One run at a time in a folder** (run.lock, held with flock for the
life of the process). A second run is refused while the first is
alive, before `--restart` deletes anything. A run that is killed lets
go of the lock by ending; the file that stays says nothing by being
there.

**A failure's message without the machine's folders.** The folder the
source was unpacked into is written data/sdists, as in a row's
explanation since 42.1, the repository's folder `<repository>`, the
home folder `~` (`local_free`). The same failure gives the same row
wherever the run was made.

### 44.8 A long chain does not fit a disk: one window at a time

The second trial of all 500 was stopped by hand at 275 packages, for
this. A run kept every release of a package's chain unpacked until the
package was done. For six releases that is nothing. litellm's 137
releases unpack to 156 MB each (7,332 files), 21 GB at once; botocore's
74 to 158 MB each, 11.7 GB. The machine of these trials had some 60 GB
free and took it. The machine the catch-up is for has 14 GB in all
(GitHub's standard runner for a public repository: 4 cores, 16 GB of
memory, 14 GB of disk).

Stages 2 to 4 of `process_package` now go through a chain one window at
a time, a window being `--versions` releases: fetch the window, find
its module, compare, delete, and only then fetch the next. The last
release of a window stays unpacked, as the release the next window's
first is compared with. On disk at any moment: one window and one
release.

What a window decides for itself: which module the package is imported
by (looked for in the window's newest release, as before in the run's
newest), and so a window whose newest release has no module is left,
and the windows before and after it are compared. What goes on across
windows: the pair at the border, and the count of earlier breakages in
a module (`diff_series` takes the count so far and adds to it). A
release that is alone at a window's end is not judged there; the next
window may still give it a neighbour. A run without the dataset has
one window, and for it nothing changes.

That the windows change no result:

- In the test, the six releases of a small package with every one of
  the 63 ways their downloads can fail, each with windows of two, three
  and four: the same releases, rows, left rows and failures as with one
  window of six, 189 times of 189. With a window of two at most three
  versions are unpacked at once, with three at most four.
- fastapi's 74 releases, 13 windows: the same digest over its rows,
  releases, lists and left rows as before the change (242 rows).
- The third trial (by windows) and the second (all at once) on the 96
  packages both had finished when the third was stopped: 6,404 rows,
  1,616 releases, 779 lists and 11 left rows, each package's the same
  and in the same order. boto3, botocore and fastapi are among them,
  with 74 releases each.

In the third trial the run's folder was 739 MB while litellm and openai
were both being worked on. What the final trial measured is in 44.12.

### 44.9 The order a package's files are read in

`check_run.py` on the 275 packages of the second trial stopped on 17
held releases of 10 packages: their rows had come out another way than
the data file holds them. Six were fonttools (44.10). The others were
one or three releases each of matplotlib, more-itertools, oauthlib,
pygments, rapidfuzz, redis, ruamel-yaml, sglang and sqlalchemy, each
with rows more, rows less, or one export path different. Same griffe,
same code as on the 44 packages of 43.7, where 3,592 of 3,592 rows had
been the same.

**It is not chance.** The first and the second trial, two runs on
this machine, the second with the changes of 44.6, agree on every row
of the 96 packages both finished (1,012 releases with rows).

**It is the order of the files.** griffe finds the files of a package
with `os.walk` and sorts what it finds by depth only (its finder, read
in 2.3.0). Within a folder the order is the disk's: by a hash of the
names on this machine's ext4, something else on another. And what
griffe finds depends on that order. One pair, rapidfuzz 3.11.0 ->
3.12.1, in which no function was removed, with griffe handed the files
in different orders:

| order of the files | rows, all "object removed" |
|---|---|
| this machine's disk | 14 |
| by name | 64 |
| by name, backwards | 0 |
| modules by name, then stub files by name | 0 |
| the data file | 8 |

Two things make the order matter.

1. A change is reported once, under the first name griffe reaches the
   object by. So a row on a re-exported object lands on whichever
   module was read first, and with it the row's export paths
   (more-itertools 11.0.0: the same 21 rows, one export path set or
   empty; oauthlib 3.1.1: 32 rows, 31 of them the same and one another
   row altogether).
2. A stub file (.pyi) is joined to the module of the same name at the
   moment the second of the two is read. If the module imports a name
   from a module that has not been read yet, griffe cannot follow the
   import then; the joining raises half way, griffe passes over the
   error, and the stub is left standing in the module's place, without
   its functions that have overloads. rapidfuzz 3.12.1 moved its
   functions into another module and imports them back; read by name,
   `Jaro.py` and `Jaro.pyi` come before `metrics_py.py`, and every such
   function reads as removed. Looked at in the loaded tree: the module
   `rapidfuzz.distance.Jaro` is the .pyi file and has no `distance`.

**The data file was made in more than one order.** matplotlib 3.11.0
and more-itertools 11.0.0 are held as reading by name gives them.
oauthlib 3.1.1 and redis 8.0.0 are held as reading backwards gives
them, and not as by name (44.12 has the count over all 500).
rapidfuzz 3.12.1's 8 rows came out of no order that was tried. Tried
besides those in the table: the order of the files inside the source
archive, forwards and backwards (as by name and as backwards on these
five pairs), and the order of the first machine's kind of disk,
rebuilt from its published description (a hash of each name); that one
gives the held rows of oauthlib and redis and not those of
more-itertools or rapidfuzz, and how exact the rebuilding is was not
checked on that machine. The rows of the dataset were made on the
first machine and on the Linux machine of §20, and put together
(§18.3). So no one order gives back every held row, and none was
looked for further.

**One order, on every disk** (`api_extract.load_order`). The loader's
finder is asked for a package's files as before, and its answer is put
in order before the loader has it: level by level, and on each level
the modules by name and after them the stub files by name. Modules
before stubs, so that when a stub is joined, what its module imports
from its neighbours is there. By name within that, because some order
has to be the one, and this one can be said in a word.

Plain name order against this order, on the 29 held packages that ship
a stub file beside a module and are small enough to run in four
minutes (405 releases, 177 of them with rows): they differ in three
releases. more-itertools 11.0.0 (the one export path), rapidfuzz
3.12.1 (64 rows against 0) and rapidfuzz 4.0.0, a new release (4 rows
against 10: six changed values in classes that plain name order does
not see). Against the data file plain name order differs in 2 held
releases of those packages and this order in 3. 222 and 231 seconds.
Of the 349 packages the dataset holds in a chain, 63 ship stub files
in their newest held release and 38 a stub beside a module of the same
name.

In the test (scripts/test_ingest_fields.py, case 9) a made-up package
does what rapidfuzz did: a function with two overloads in a stub,
whose body moves to another module and is imported back. `os.walk` is
stood in for, listing every folder by name or backwards. With the
order fixed there is no row on either disk; with it taken out, or with
plain name order put in its place, the function reads as removed and
the check fails.

What this does not do: make griffe's finding independent of the order.
It makes it the same everywhere. A row is still reported under the
first name by this order.

### 44.10 Lib and lib

fonttools ships its package as `Lib/fontTools`. `download_and_extract`
looked for a folder `src` or `lib` to import from. The first machine's
disk does not tell `Lib` from `lib`, so there the folder was found and
the rows read `fontTools.ttLib...`, as the data file holds them. On a
disk that does tell them apart it was not found, the archive's top
folder was taken, and the same release gave `Lib.fontTools.ttLib...`,
a name nobody can import: all six held releases of fonttools with
rows, every row.

The folder is now looked for by its name in small letters, and the
path returned is the folder as it is spelled. With two folders at the
archive's top the first by name is taken, where it was whichever the
disk listed first. After it the six releases are the same as held
(44.12).

### 44.11 Held rows that come out another way, and the reviewed list

With the order fixed and `Lib` found, nine held releases of the ten
packages of 44.9 still come out another way: more-itertools 11.0.0,
oauthlib 3.1.1, pygments 2.21.0, rapidfuzz 3.12.1, redis 8.0.0,
ruamel-yaml 0.19.0, and sglang 0.5.6, 0.5.7 and 0.5.10. matplotlib
3.11.0, sqlalchemy 2.0.53 and the six of fonttools are the same as
held now. What all 500 packages give is in 44.12.

They cannot be made the same. Six of the nine come out exactly as
held when the files are read in another order: more-itertools 11.0.0 by
plain name order, and oauthlib 3.1.1, redis 8.0.0 and the three of
sglang by name backwards. pygments 2.21.0 has its held rows backwards,
with one of them worded another way. rapidfuzz 3.12.1's rows change
with the order and its held 8 came out of none that was tried (44.9).
ruamel-yaml 0.19.0 is held with one row on `cyaml.__yaml_lib`, a
module name the code has not given since the rule of §9.5 for loose
files beside a package folder (the release ships a folder `clibz` with
an `__init__.py`): that row was made by earlier code, and griffe 2.2.0,
2.3.0 and 2.5.0 all give none for the pair today. So a small share of
the held releases stops the check whatever a run does, and the rule
agreed on 26 Dec has nothing to say about them but stop.

What was built for them, proposed on 27 Dec and agreed by both sides on
28 Dec (a line only ever means that held rows stay):

- **The check stops, as agreed.** Each such release is listed with the
  rows that differ, and both sides look at it.
- **To keep what the dataset holds, the release is named on the
  reviewed list** (ml/ingest/accepted_releases.txt). A catch-up
  started after that does not analyse it again: it is downloaded and
  read as the release the next one is compared with, and its own
  comparison is not written, not its rows, its status or its lists. It
  is in held_left.csv with the reason `reviewed`. A load leaves it as
  the table has it, like any release the run has no result for.
- **The check reads the list again.** A release a run left as reviewed
  has to be on the list still, and held with a verdict. If the list
  has changed since, the check stops.
- **A folder is carried on only under the list it was begun under.**
  run.json names the lines the run read, and a folder begun under
  other lines is refused, as one begun from another data file is.

So the list has one meaning in both of its uses: nothing the dataset
holds is changed or removed. For a release held without a verdict
(44.3) there is nothing held to change, and the run's finding is
taken. For a release held with one, what is held stays. To take the
new rows in place of the held ones is a step of its own: the held rows
have to be deleted first, which the load's role cannot do, by design.
Like the move to a newer griffe, it is made by hand, on purpose and
written down, and not by a run. Three of the 22 releases of 44.12 are
to be corrected that way (44.15).

The lines a run reads are those for releases held with a verdict. A
reviewed release that cannot be downloaded keeps that reason: it is
about PyPI, and it is counted. With --new-only the list is not read.

### 44.12 The trial run of all 500 packages

    python ml/ingest/run_ingest.py --packages 500 --catchup --workers 2 --out <a folder of its own>

On 27 Dec, from the data file in the repository (sha256 2e282792e4bf...,
last day 19 Sep), with PyPI as it was that night, on 2 cores with 8 GB.
It ended with 0 after 6,223 seconds, 1 hour 44 minutes. Part of that
time other tests ran on the same two cores, so the figure is an upper
one for this machine. No package ran past its limit and none was
killed. litellm's 137 releases went through in 23 windows.

The run was made with the code as it stood two small changes before
this commit's: the runner still held a condition that no input reaches
(a reviewed release whose comparison raises was asked about twice), and
`download_and_extract` still took a folder spelled `lib` before one
spelled `Lib` where an archive has both. Neither changes a row of a
run with an empty list unless an archive holds both spellings. The 17
packages that were run again (below) were run with the code as it is,
and their releases outside the list came out line for line as in this
run.

| what | number |
|---|---|
| packages | 500, 349 of them held in a chain |
| rows in changes.csv | 61,490, in 438 packages |
| releases compared | 5,850 |
| first of a chain or a segment (no_baseline) | 488 |
| failed (analysis_failed), all of them new releases | 50 |
| seen and not analysed: pre-release 520, dev release 342, yanked 91, no source 35 | 988 |
| parameter lists | 9,739 |
| failures.csv | 48 rows in 21 packages: 28 comparisons that raised, 16 windows without a module, 4 packages with fewer than two releases |
| held releases not analysed again | 64: 40 no_module, 24 griffe |
| the run's folder at its largest, measured every 20 seconds | 1,984 MB |
| the run's folder at the end | 86 MB |

The largest packages by rows: kubernetes 16,026, sglang 5,048,
transformers 4,693, litellm 3,544, databricks-sdk 3,397.

**The check on it** (`check_run.py`, 3,143 held releases in 349
packages):

| held releases | number |
|---|---|
| analysed, the same rows | 1,122 |
| analysed_clean, the same | 1,528 |
| no_baseline, the same | 177 |
| analysis_failed, not analysed again (40 no_module, 21 griffe) | 61 |
| unknown, now no_baseline | 168 |
| unknown, now compared and clean | 63 |
| no_baseline, now compared and clean (multidict 6.4.3) | 1 |
| unknown, the comparison raises (httplib2 0.31.0) | 1 |
| **stop:** rows that differ | 20 |
| **stop:** held as analysed_clean, and the comparison raises now | 2 |

No held release could not be had (0 counted; the stop is above 157).
No release held without a verdict came out with rows, so the question
of 44.3's "stop unless reviewed" did not come up in this run. The
releases the data file does not hold: 1,040 analysed, 2,076 clean, 143
no_baseline, 50 failed, 54 yanked, 30 without source. 57,358 rows as a
data file would hold them (11 more dropped as duplicates of a key).

So 2,650 of the 2,672 releases the data file holds with a verdict came
out exactly as held, on every column, and 22 did not:

| release | held | the run | read another way |
|---|---|---|---|
| authlib 1.7.0 | 43 rows | 2 not found | as held, by name backwards |
| debugpy 1.8.22 | 5 | 1 more | as held, backwards |
| networkx 3.3 | 8 | 3 more | as held, backwards |
| oauthlib 3.1.1 | 32 | 1 not found, 1 more | as held, backwards |
| parso 0.8.6 | clean | 1 row | as held, backwards |
| redis 8.0.0 | 134 | 1 not found | as held, backwards |
| sglang 0.5.6, 0.5.7, 0.5.10 | 308, 923, 2,296 | 1, 1 and 3 not found | as held, backwards |
| sympy 1.11 | 218 | 1 more | as held, backwards |
| tokenizers 0.23.1 | 112 | 2 more | as held, backwards |
| more-itertools 11.0.0 | 21 | one export path | as held, by plain name order |
| pygments 2.21.0 | 149 | 1 more, 1 worded another way | backwards: the 149 rows, one of them worded another way |
| rapidfuzz 3.12.1 | 8 | none | 0, 14 or 64 rows; never the 8 |
| docutils 0.22 | 105 | 1 not found, 1 more | as held, in the reverse run of 44.14 |
| jedi 0.17.1, 0.18.1, 0.20.0 | 43, 16, 15 | 1 more; 4 not found; 2 more | not as held in the orders tried |
| cython 3.3.0 | 262 | the same rows, 4 of them worded another way | the wording is Python's (below) |
| ruamel-yaml 0.19.0 | 1 | none | none in any order: earlier code (44.11) |
| hf-xet 1.4.0, 1.4.1 | clean | the comparison raises | |

"Read another way": the packages run again with the files read by name
backwards, and by plain name order, and `check_run.py` on each run,
every column. Thirteen of the twenty come out exactly as held in
another order, twelve of them backwards: much of the dataset was made
on a disk that lists a folder that way. Reading everything backwards
was looked at for that reason and not taken. The dataset is not of one
order either way, not even within a package: read backwards, sympy 1.11
is as held and sympy 1.14.0 is not, pygments 2.18.0 is not, matplotlib
3.11.0 and sqlalchemy 2.0.53 are not, and all four are as held in
44.9's order. How many more there are of their kind, a full run
backwards said the next day (44.14). What is true for each of the 22,
looked up in the sources, is in 44.15.

cython 3.3.0 is a third cause. Its four rows are on long strings of
letters (`Cython.Compiler.Lexicon.unicode_start_ch_any` and three
more). griffe writes a value as Python writes it, and Python writes a
character it does not know as an escape. The held rows have U+0CF3 and
U+11241 as escapes. Both were added in Unicode 15.0, which Python 3.12
has (3.12.3 here: 15.0.0), so those rows were written by an earlier
Python. One more reason for the pin on 3.12.

hf-xet is a fourth. It is a Rust package, and in these releases the
only Python file in its source archive is one test script deep inside a
crate's folder, so that folder is what the code takes for its module.
The crate was renamed twice (`cas_object` in 1.3.2, `xorb_object` in
1.4.0, `xet_core_structures` from 1.4.1). The two pairs across a
renaming have no module in common, and the comparison says so and
raises. The dataset holds both as analysed_clean: an earlier state of
the code gave no rows where nothing could be compared. These two held
verdicts were never a comparison, and the package's other ones compare
tests with tests (44.18).

**With a trial list.** To see the rest of the way, the 22 releases were
put on a list in a copy of the code (the list in the repository was
empty then; nobody had looked at them that night). Their 17 packages
were taken out of the run's files and run again under that list, 370
seconds; every other package's rows are the fourth trial's. The result
differs from the fourth trial's files in those 22 releases and in
nothing else: 56,787 of its 61,490 rows and 9,374 of its 9,739 lists,
the same line for line, and in held_left.csv the 22 with the reason
`reviewed` (the two of hf-xet were there before, with the reason
griffe). `check_run.py` on it: exit 0, the run may be loaded, 22
releases kept as held.

### 44.13 The trial on PostgreSQL

On a PostgreSQL 16.16 on the same machine, with that run. A fresh
database with the nine migrations, and a role with what such a load
needs and no more: SELECT on the seven tables, INSERT and UPDATE on
package, release, breakage, prediction and signature_change, USAGE on
the three sequences of package, release and breakage.

The table of September was rebuilt from the data file and loaded with
the owner's connection: 21,452 rows with their scores, 3,204 releases,
and the usage counts. The frozen dataset's own files are on the first
machine only, so three columns the data file does not have were taken
from the run's row of the same key (16,753 rows) and are defaults on
the rows of the 22 releases the run left alone. Then the keys added
since were taken out of every detail and version_from was emptied, as
the table is today. Two things were put in by hand to stand for what
the real table has and the file has not: a release the file does not
hold, with two rows (an aged-out one), and, by the same statement, two
rows each under two releases the file holds as no_baseline (a verdict
an earlier run made, rule B's case).

The first rebuilding was wrong in two places, and `check_table.py`
stopped on both: 57 releases the file holds as unknown were missing
(the real table got them from rows that are not changes, which the
file does not hold), and one usage count was put on the wrong one of
two export paths. Both were mistakes of the trial's table, not of the
code, and were mended there.

| step | result |
|---|---|
| `check_table.py` as the load role | exit 0. 21,452 of the file's 21,452 rows in the table and the same. The load would send 52,668 rows and 6,494 releases: 16,753 rows that are there, the same in every column and every key they have; 35,915 new; 2,650 releases with a verdict, the same. Keys the load adds to rows that are there: export_paths on 8,399, positions on 3,732, kinds on 555. The table was as before afterwards. |
| `ml/db.py --dry-run --no-usage --path-scores` | exit 0, no database asked |
| `ml/db.py --no-usage --path-scores` as the load role | exit 0 in 10 seconds. 500 packages, 6,511 releases written, version_from on 5,830, 52,668 rows sent and 57,373 in the table, 9,374 lists, 52,668 scores added or updated. |
| the 22 reviewed releases | their release rows and their 4,699 breakage rows: the same before and after, by one hash over all of them |
| the two releases with rows under no_baseline | written `analysed` with their two rows (rule B), and listed |
| both again | `check_table.py` exit 0; the load exit 0, and nothing in the six tables changed (one hash over each table) |
| DELETE as the load role | permission denied, on prediction and on breakage |
| a write inside the check's transaction | refused by the database: read-only transaction |

**Rule D, on the table that load had left** (27 Dec, midday, with the
loader as it is in this part; the whole trial above was repeated with
it first, and every line but the seconds was the same). September's
files, as rebuilt, over it:

| step | result |
|---|---|
| `ml/db.py` with the owner's connection | exit 1. It names the missing columns and what the table holds: the version 1,528 clean releases of these files were compared with, positions on 7,642 rows, 9,374 lists. The seven tables as before (one hash over each). |
| the same as the load role, with `--no-usage --path-scores` | exit 1, the tables as before |
| `check_table.py` on these files | exit 1: older_files, the older version of 1,528 releases, and 3,732 rows whose detail would lose the positions |
| the loader as it was before rule D, into a copy of the database | exit 0. One of its lines says that 1,531 releases are written with no older version, none that the table had it for 1,528 of them. Positions on 3,910 rows where there had been 7,642; the older version gone from those 1,528. |
| the run's own files again | exit 0, and nothing in the seven tables changed |
| a fresh database, September's files twice | exit 0 both times; version_from on 1,141 releases, every one with changes |
| the newer run over that one, then September's files a third time | exit 0, then exit 1 |

What this trial is not: the real table. Its rows of September are the
data file's, not the frozen dataset's, and its usage counts are rebuilt
from the file's two columns.

### 44.14 The same 500 packages, read backwards

The API side asked on 28 Dec for one more run with the files in reverse
order, and for the list of the releases that come out another way: "the
ones we can't trust yet". A copy of the code of 44.12 with `load_order`
turned round on every level (the stub files first, and the names
backwards), and PyPI cut off at the moment the run of 44.12 had begun,
so that both runs saw the same releases. 5,168 seconds, exit 0, the same
500 packages, the same 5,850 releases compared, the same 48 failures.

| compared releases | in all | come out another way |
|---|---|---|
| held with a verdict | 2,670 | 28, 15 of them among the 22 of 44.12 |
| held without one | 64 | 0 |
| not held | 3,116 | 41 |

69 releases of 30 packages, 1.2 in a hundred. In rows it is less: of
61,490, 94 only the fixed order finds, 83 only the reverse one, and 15
are the same change under another name. In brackets: rows only in the
fixed order / only backwards; "renamed" is the same change under another
name, "lists" that only parameter lists differ. A star: one of the 22.

| held | |
|---|---|
| attrs | 24.3.0 (0/3) |
| authlib | 1.7.0* (0/2) |
| cython | 3.3.0* (0/1) |
| debugpy | 1.8.22* (1/0) |
| docutils | 0.22* (1 renamed) |
| gcsfs | 2026.2.0 (0/1) |
| jedi | 0.17.1* (1/2), 0.18.0 (0/1), 0.20.0* (3/2, 1 renamed) |
| matplotlib | 3.11.0 (1/1) |
| networkx | 3.3* (3/0) |
| oauthlib | 3.1.1* (1/1) |
| parso | 0.8.6* (1/0) |
| pygments | 2.18.0 (0/1), 2.21.0* (1/0) |
| pyzmq | 26.2.1 (0/1) |
| redis | 8.0.0* (0/1) |
| sglang | 0.5.6* (0/1), 0.5.6.post1 (lists), 0.5.6.post2 (lists), 0.5.7* (0/1), 0.5.8 (lists), 0.5.9 (lists), 0.5.10* (0/3) |
| sqlalchemy | 2.0.46 (6/0), 2.0.53 (0/1) |
| sympy | 1.11* (1/0), 1.14.0 (5 renamed) |

| not held | |
|---|---|
| authlib | 1.10.0 (5/3) |
| backports-zstd | 1.9.0 (0/1) |
| fastmcp-slim | 4.2.0 (0/1) |
| fonttools | 4.67.0 (0/1) |
| litellm | 1.104.0 (1/0), 1.113.0 (1/0) |
| modal | 1.7.0 (0/1) |
| mypy | 2.4.0 (0/2) |
| numba | 0.68.0 (0/1) |
| pydantic-ai-slim | 2.83.0 (0/1) |
| pytest | 9.2.0 (0/1) |
| python-pptx | 1.0.0 (0/2) |
| snowflake-connector-python | 5.2.0 (lists), 5.3.0 (lists) |
| sqlalchemy | 2.1.0 (31/7) |
| sqlglot | 30.19.0 (1/0), 30.21.0 (14/0), 30.22.0 (0/1), 30.23.0 (0/1), 30.24.0 (0/1), 30.31.0 (0/1), 30.32.0 (1/0), 30.33.0 (1/0), 30.34.0 (1/1), 30.35.0 (0/1), 30.36.0 (5/5, 1 renamed), 30.38.0 (2/1), 30.39.0 (1/0), 30.41.0 (1/0) |
| transformers | 5.15.0 (4/6), 5.16.0 (0/2), 5.18.0 (5 renamed), 5.19.0 (1/2, 1 renamed), 5.20.0 (1/2), 5.20.2 (1/0), 5.21.0 (0/3), 5.22.0 (1 renamed), 5.23.0 (0/2), 5.24.0 (0/5), 5.25.0 (2/4), 5.27.0 (1/1) |

Two of them change their verdict: attrs 24.3.0 and backports-zstd 1.9.0
are clean in the fixed order and have rows backwards. Held against the
data file the reverse run is no nearer to it: 20 releases stop
`check_run.py` instead of 22. Eleven of the 22 come out as held that way,
docutils 0.22 among them, and nine others do not.

**What the differing rows are.** Each of the 177 rows that only one run
has was held against the two source archives, by a script that loads both
versions and looks up the place the row names.

| | only the fixed order | only backwards |
|---|---|---|
| the change is at the place named | 74 | 55 |
| it is in a class that inherits from the one named | 20 | 24 |
| the other run has it too, under one name less (modal) | | 1 |
| there is no such change (attrs) | | 3 |
| | 94 | 83 |

So neither order makes much up, and the fixed one made up nothing here.
What they differ in is what they miss. griffe compares each object of the
old version once, with what stands in the new version at the first place
it is reached by. A method that ten classes inherit is one object. If one
of the ten now has its own with other parameters, that is found when the
ten are reached through that one first, and not otherwise: `context` of
pyzmq's `Socket`, the three `add_...` methods of networkx (44.15), most
of sqlglot, whose dialects are classes of settings. "At the place named"
is that case, seen from the class that changed: 67 of the 74 and 50 of
the 55 are members a class had inherited and declares itself now.

attrs and modal are the other cause of 44.9, stub files. Backwards the
types of attrs' `converters.pyi` are lost, and three functions seem to
return nothing; and modal's `TokenData` stands once in the stub and once
in the module. In the fixed order both are joined, which is what it is
for.

**What follows for the table.** The 41 releases that are not held can be
loaded as the fixed order gives them: what they say was found in the
sources. That both runs agree on a release does not prove that nothing is
missing in it; they can miss the same thing. The way out would be to
compare each old object with every new one it stands beside, once each,
instead of once in all. It would make the result the same in any order
and find more, and it would change held rows, so it is not something for
this part. That a row names the base class for a change in a class below
it (sglang 0.5.10: `QwenImageArchConfig`, where a class got it as its new
base) is how the ingest reports inherited members (`fold_inherited`), in
any order. There may be more such rows than these 44: only those that
differ by order were looked at.

The parameter lists that differ (233, in sglang 195) are nearly all of
constructors that griffe makes for dataclasses. Where several classes
give the same row, the first one's list is kept, and it can be a class
that inherits. That is the same question again, and it is left with it.


### 44.15 The 22, one by one, and three corrections by hand

The API side agreed on 28 Dec that a line on the reviewed list means
only that held rows stay, and asked at the same time that not all of
the 22 stay as they are. Each was looked up in the two source archives.

| release | what differs | what the sources say | |
|---|---|---|---|
| hf-xet 1.4.0, 1.4.1 | held clean, the comparison raises | nothing was compared: the one folder with a Python file has another name on each side | **to be corrected** |
| rapidfuzz 3.12.1 | 8 held removals, the run has none | nothing was removed: the stub files name all eight in both versions, and in the installed packages all eight are there and can be called | **to be corrected** |
| authlib 1.7.0 | 2 held rows more | true: the classes `ClientMetadataClaims` got a base class whose first argument is `claims` and was `payload` | stays |
| docutils 0.22 | one row under another class | true of both: the two LaTeX translators lost `pxunit` | stays |
| redis 8.0.0 | 1 held row more | true: `AsyncPipeline.client` was a method and is a property | stays |
| oauthlib 3.1.1 | 1 held row more, 1 in the run | the held one is true: `HybridGrant.add_id_token` lost `nonce`; the run's is an attribute the class now sets itself | stays |
| sglang 0.5.6, 0.5.7, 0.5.10 | 1, 1 and 3 held rows more | defaults of dataclass fields, true; the third of 0.5.10 is a return type that is no longer written out | stays |
| jedi 0.18.1 | 4 held rows more | three are true: `CastFunction`, `NewTypeFunction` and `TypeVarClass` got a base class with another constructor; the fourth is not a change (below) | stays |
| ruamel-yaml 0.19.0 | 1 held row more | true, of a private name, under a module path nobody can import (44.11) | stays |
| more-itertools 11.0.0 | one export path | the dataset is right: 10.8.0 exports `UnequalIterablesError`; the run's empty cell is wrong | stays |
| pygments 2.21.0 | one old value, 1 row more in the run | the held row is `CudaLexer`'s change of base class, from `CLexer` to `CppLexer`; the run has the two classes' own | stays |
| networkx 3.3 | 3 rows more in the run | true, and missing in the dataset: `PlanarEmbedding` refuses `add_edge`, `add_edges_from` and `add_weighted_edges_from` since 3.3 | stays |
| jedi 0.17.1, 0.20.0, parso 0.8.6, debugpy 1.8.22, sympy 1.11, tokenizers 0.23.1 | 1, 2, 1, 1, 1 and 2 rows more in the run | no change for a caller: annotations added for a type checker (jedi 0.20.0, parso), a property read as a function (jedi 0.17.1), the same list built another way, a `__slots__` written out, `self` marked positional-only in a stub | stays |
| cython 3.3.0 | four values worded another way | an earlier Python's way of writing two characters (44.12) | stays |

Of the 23 held rows that the run does not find, 13 are true, 8 were
made up by the reading order (rapidfuzz), and 2 are no change: jedi
0.18.1's `name`, "from an attribute to a function", which is read as an
attribute on both sides, by a property decorator of jedi's own
(`safe_property`) that griffe does not know; and sglang 0.5.10's return
type, `None` in one class and not written in the other. They come from
how griffe reads a class, not from the reading order (the dataset has
35 rows of the second kind, in 9 releases), so they were not singled
out. Of the 14 rows that only the run has, three are real breakages the
dataset lacks (networkx), one it has under another class (docutils),
and the other ten a caller would hardly notice.

**The corrections**, made by the API side with the owner's connection,
after a restore point, when the catch-up has been loaded and before the
new data file is built. The frozen data is not touched. Tried here on
28 Dec, on a copy of the table of 44.13 as its load had left it, with
these statements:

```sql
BEGIN;
DELETE FROM breakage b USING release r, package p
 WHERE b.release_id = r.id AND r.package_id = p.id
   AND p.name = 'rapidfuzz' AND r.version = '3.12.1'
   AND b.kind = 'OBJECT_REMOVED'
   AND (b.symbol_path LIKE 'rapidfuzz.distance.Jaro.%'
        OR b.symbol_path LIKE 'rapidfuzz.distance.DamerauLevenshtein.%');
UPDATE release r SET analysis_status = 'analysed_clean', n_changes = 0
  FROM package p
 WHERE r.package_id = p.id AND p.name = 'rapidfuzz' AND r.version = '3.12.1'
   AND r.analysis_status = 'analysed'
   AND NOT EXISTS (SELECT 1 FROM breakage b WHERE b.release_id = r.id);
UPDATE release r SET analysis_status = 'analysis_failed'
  FROM package p
 WHERE r.package_id = p.id AND p.name = 'hf-xet'
   AND r.version IN ('1.4.0', '1.4.1')
   AND r.analysis_status = 'analysed_clean' AND r.n_changes = 0
   AND NOT EXISTS (SELECT 1 FROM breakage b WHERE b.release_id = r.id);
COMMIT;
```

They answered DELETE 8, UPDATE 1, UPDATE 2. The eight scores went with
their rows (the foreign key says so).

| step | result |
|---|---|
| `check_table.py` against the published data file, before | exit 0 |
| the same, after the corrections | exit 1, eleven reasons: three releases whose verdict differs, eight rows that are not in the table |
| the catch-up's files loaded once more, as the load role | exit 0, nothing in the seven tables changed: the three are on the list, so the run's files do not name them |
| a data file made from the corrected table | 57,363 changes, 6,597 releases, 500 packages |
| `check_table.py` against that file | exit 0 |
| a run with `--new-only` from that file, all 500 packages, on 28 Dec at 14:17 IST with one worker | exit 0 after 354 seconds. 19 new releases of 26 to 28 Dec: 5 with changes, 13 clean, 1 failed |
| `check_run.py` and `check_table.py` on that run | exit 0, exit 0 |
| its load, as the load role | exit 0: 22 rows, their scores and 2 parameter lists more; the three releases as they were corrected; the same load again changed nothing |

So the check takes the corrections from the new data file on, and stops
on them until then, as it should: before that file is there nothing is
to be loaded. The order is catch-up, load, restore point, corrections,
data file, and only then the first night.

Once the new file is in use the three lines come off the list. For a
release held as analysis_failed a line means something else, that a
later catch-up may make it clean (rule C, 44.5).

**A data file from the table** was made for this with a script that is
not in the repository; the real one is a later part. Two things it will
need were found on the way. The rows of the releases on the list
(4,695) have no export paths and no older version in the table, because
the load leaves them alone; the published data file has both, and they
have to be taken from there. And the size.

**How big the data file gets.** The trial's 57,358 changes make a file
of 110,075,904 bytes, where today's 21,452 make 28,594,176; packed with
gzip it is 13.5 MB, today's 3.2. GitHub does not take a file above 100
MiB (104,857,600 bytes) into a repository, so this one cannot be
committed as today's is. It can be a release asset. The size is not in
the number of rows: 395 of them hold 69 of the 110 MB. A changed value
is kept as it is written in the source, once in the message and once
more in the old and the new value, and seven rows of ghapi are whole
API descriptions, 1.2 to 1.4 million characters a side. They alone make
37 MB. Whether the file needs values of that length is a question for
the part that builds it. In the trial's database the whole of it, rows,
scores and parameter lists, took 139 MB.

### 44.16 How moved_to will be checked: what is read, and the pass mark

Written on 28 Dec, before anyone has read one of them. 43.3 asked for a
check by hand before the column is loaded, and the two sides agreed on
its terms on 27 and 28 Dec.

**Private places are out.** The API side found in the review of part c
that `moved_to` could name a private path, `pkg._internal.gone`. It no
longer does: when the one place that is left is private by the
contract's rule (`is_private_symbol`, asked of the path alone), nothing
is said. A private place still counts as a place. A name found in a
private and in a public module is in two, and the rule says nothing of
two. This changes what is to be read, so it was done first.

**What is read.** Every move that the run of 44.12 makes outside the 44
packages of 43.7, which the rule was written on. A move is one package,
one pair of releases, one old module and one new one, with all the names
that went that way.

| | names | moves | packages |
|---|---|---|---|
| before | 376 | 132 | 46 |
| to a private place, no longer named | 53 | 23 | 12 |
| to be read | 323 | 109 | 38 |

62 of the 109 are of a single name, the largest is of 91. If the
catch-up's own files have a move that is not among these, it is read
too, under the same terms, before the column is loaded.

**What counts as right.** The object at the place named is the one that
was removed, so that a reader who is sent there finds what he was
looking for. That its body has changed does not make it wrong. That it
is another object of the same name does.

**How.**

1. A script puts the two definitions' source text side by side. Where
   the removed one has more than one line and the text at the new place
   is the same, the name counts as right and is not read.
2. Everything else is read by hand: every definition of one line, also
   when the two are the same (`T = TypeVar("T")` can stand in two
   modules by chance), and every one whose text differs. Reader A takes
   one half and Reader B the other.
3. The answer is right, wrong or cannot tell, and cannot tell counts as
   wrong.

**The mark.** One wrong name makes its move wrong. The column is loaded
if at most 2 of the 109 moves are wrong. If more are, it stays out, and
a changed rule is read on moves that were not read for this one.

**A move that was found wrong is never written**, also when the mark is
met: the switch in the loader (`LOAD_MOVED_TO`) comes with a list of
them, and the column stays empty for those.

### 44.17 The tests

Expected values were written before the code ran on them.

- scripts/test_ingest_held.py is new: 145 checks. Which releases a run
  takes, on PyPI answers written by the test; one small package through
  the runner's per-package function with the dataset given, the
  downloads and the comparison stood in for where they have to fail;
  the windows; the reviewed list; what waits when a file does not come
  (each of the 63 ways six files can fail to come, with four of them
  held and with three, in windows of two, three, four and six); the
  releases that are not picked up; where a release is imported from;
  what a child is given; held_left.csv; the command, the pin, run.json,
  and a folder carried on.
- scripts/test_ingest_run.py: 86 checks before, 106 now. Case 8 is the
  leftovers of a kill, the lock, the machine's folders in a message,
  and the limit of a long chain.
- scripts/test_ingest_fields.py: 53 before, 62 now. Case 8 is a long
  chain's memory, case 9 the order of a package's files; a move to a
  private place is in the cases of part c.
- scripts/test_check_run.py is new: 51 checks, on runs made by the
  runner's own functions from the package of test_ingest_held.py and a
  data file built from such a run by scripts/build_bundle.py.
- scripts/test_check_table.py is new: 41 checks, with a stand-in for
  the connection.
- scripts/test_db_loader.py: 87 before, 127 now. Case 23 is rule D.

532 checks in the six, under griffe 2.3.0. The four that use griffe
end with 0 under 2.2.0 and 2.5.0 as well (62, 145, 106 and 51 checks);
the two database tests were not run there, those two environments have
no SQLAlchemy.

**Every test script of the repository** was run on part c's tree and
on this one, one after the other, with the same interpreter: 30
scripts there, 33 here. It found one thing. The loader's command had
come to hand `load_frames` an argument, and scripts/test_path_ships.py
puts a function of its own in its place, one that takes none: 34 of
its 53 checks, and then an error. The command now asks for the frames
as it always did unless --no-usage is given, and a check in the
loader's test holds both ways of asking. After that the 27 scripts
that are not part b's end on both trees with the same code and the
same number of checks: 26 with 0, and scripts/test_eval_run.py with 1
and one failed check of 28 on both. The two model tests that fit
LightGBM (test_ship.py, test_stories.py) have to run alone: with a
second such test beside them on the two cores one took eight minutes
where it takes seventeen seconds, and one ran into the 15-minute
limit.

**What the tests found in the code.** A condition in the choice of
releases that nothing could reach (taken out). held_left.csv written by
a run that had no dataset. A count in the table check that added a
dict's values where it meant its keys. That griffe 2.5.0 gives one row
where 2.3.0 gives two (44.6). The order of the files and the capitals
of `Lib` were not found by a test: the run check found them on a
trial, and case 9 of the fields test and case 7d of the held test were
written from them.

**What was wrong in the tests themselves**, each found on the first
run of the check and none about a number the code is held to: a folder
of a night on which nothing came out also holds packages.csv; 35
releases are sent, not 34; the `parameter` key is on 6 rows, not 5;
loader rows without a module depth cannot be loaded; a command test
needed a packages.csv that lists its package; a stand-in child wrote
its records on one line; the dataclass pair was expected to give one
row, which is griffe 2.5.0's answer; the row order of one
expectation changed with the windows (a failed release's row comes
with its window now); the scenario of the no-module window was not the
one its sentence described; and three checks of the reviewed list used
a list without the test's own standing line and a file the base run
does not have.

**Each new condition broken once**, in a copy of the tree, the test run
on the copy:

| what | conditions | noticed |
|---|---|---|
| which releases a run takes | 19 | 19 |
| the runner with the dataset | 48 | 48 |
| the windows | 18 | 18 |
| the leftovers of a kill, the lock, the folders, the limit | 32 | 32 |
| the order of the files, the folder's capitals, the reviewed list | 35 | 35 |
| the run check | 42 | 42 |
| the table check | 52 | 52 |
| the loader | 34 | 34 |
| a long chain's memory | 1 | 1 |
| rule D: 25 in the loader, 8 in the table check | 33 | 33 |
| 28 Dec: private places 3, the fetch 2, what waits 14, the releases not picked up 19, the list's own lines 1 | 39 | 39 |

353 in all. Thirteen were not noticed when they were first broken. One
was the condition nothing could reach. For the other twelve a check was
added before the pass was repeated: the loader's option not handed to
the load; the command reading usage.csv though told not to; the run
check's reading of a value; the lengths written down after the first
machine's left-out package; the count of rows in `__all__`; a
comparison of two missing numbers; and the chain's final release with
nothing beside it, which two breaks of the windows left unjudged and no
check had asked about (the window checks held a run by windows against
a run in one window, and both were wrong the same way); and on 28 Dec a
private place beside a public one, and three about what waits when the
file that did not come is in an earlier window than the last new
release. After the window change 17 of the earlier breaks no longer
found their line, and after rule D one more; they were written again
for the code as it is, and all were noticed.

### 44.18 What is left open

- **The three corrections by hand** (44.15), after the catch-up's load.
  Their lines come off the reviewed list when the new data file is in
  use.
- **Fifteen packages are compared by something that is not the package.**
  Found on 28 Dec by looking why hf-xet is clean (44.12), and then at
  what the newest release of each of the trial's 488 packages is compared
  by, and at every release of those that looked wrong. The code looks for
  a package at the top of the source archive, in `src` and in `lib`, and
  when it finds none it takes the next folder with Python in it. In these
  that is a folder of tests, benchmarks or documentation, and the real
  one is not looked at:

  | package | compared by | its own code |
  |---|---|---|
  | cbor2 (from 6.0), rpds-py | `docs/conf.py` | `python/cbor2`; one stub file |
  | langgraph | `bench` | `langgraph`, a folder without `__init__.py` |
  | pydantic-core | `src/self_schema.py` | `python/pydantic_core` |
  | orjson | `include/cargo` | `pysrc/orjson` |
  | uuid-utils | `benchmarks` | `python/uuid_utils` |
  | pycryptodome, pycryptodomex | scripts in `src/test` | `lib/Crypto`, `lib/Cryptodome` |
  | uv, ruff | tests in `crates` | `python/uv`, `python/ruff` |
  | jiter, ast-serialize | tests in `crates` | one stub file |
  | librt | `build_setup.py` | `librt`, stub files only |
  | hf-xet | tests (44.12) | none in the archive |
  | ruamel-yaml | `clibz`, a helper | files loose at the top |

  Such a release says "nothing broke" though nothing of the package was
  compared: 58 of the held releases and 109 of the 2,076 the trial found
  clean among the new ones (langgraph 26, uv 25, pycryptodome 12). In
  ruff, ast-serialize and four more there are rows as well, on names from
  test code. §9.5 had seen the first of these (`crates`) and left them
  for a later batch.

  A rule for it (look for a folder of the package's own name before
  taking the next best, and never into tests, benchmarks or
  documentation) was tried the same day. On the lists of files of 764
  archives, the newest release of every package among them, it changes
  what is compared in these fifteen and in one other, kiwisolver, whose
  code is compared today under a name nobody can import
  (`py.kiwisolver`). Then the sixteen were run with it:

  | they said "nothing broke" | releases | clean by their own code too | have changes | nothing to compare |
  |---|---|---|---|---|
  | held | 58 | 31 | 11 (73 rows): pycryptodome 8, pydantic-core 3 | 16: rpds-py 9, hf-xet 7 |
  | new | 109 | 81 | 19 (74 rows): pycryptodome 6, pycryptodomex 5, langgraph 5, pydantic-core 2, uuid-utils 1 | 9 |

  So this has to be mended before the catch-up is loaded: what is loaded
  is held from then on. It changes held verdicts, so it is a part of its
  own, with its own list for both sides to look at.
- **Releases published later under a lower version** than the newest
  held one are listed and not picked up (44.1).
- **The nightly run** takes the newest held release of the data file it
  is given as its baseline. Until a data file is built from the table
  after each load, it starts every night from the published file's
  newest release: the same result, more work each night.
- **`prior_breaks_in_module`** counts within one run, from the first
  release the run compares. A catch-up starts further back than the
  runs before it, so its counts are higher for the same row. The column
  is in changes.csv and is not loaded; the model's features are built
  from the frozen dataset, not from this run.
- **`moved_to`** stays unloaded (43.3) until the check of 44.16 has been
  made. Nobody has read one of the 109 moves yet.
- **A usage scan after the catch-up.** The frozen dataset's files can
  then no longer be loaded (rule D), so new counts go in beside the
  files of a newer run.
- **Python's patch version.** The run asks for 3.12, the trials ran on
  3.12.3, and the first machine has 3.12.16. Tried: the ten packages of
  44.9 under 3.12.13, with the same code and griffe: the same 6,859
  rows, 136 releases and 480 lists as under 3.12.3, line for line. Not
  tried on all 500, and not on the version a runner will have that
  day. `check_run.py` would show a difference.
- **The time on the machine the catch-up is for** is not measured. Here
  it was 44.12's, with two workers on two cores.
- **griffe.** The half-joined stub of 44.9 is in griffe 2.3.0; whether a
  later griffe still does it was not looked at, and it was not reported
  to griffe's maintainers.
- **The first machine's kind of disk**, as rebuilt for 44.9, was not
  checked on that machine.

### 44.19 The checks on the first machine (28 Dec)

The six test scripts were run once each on the first machine on 28 Dec,
in the foreground, from the repository root, at 79428b0, the fourth
commit of this branch, each with `PYTHONDONTWRITEBYTECODE=1
.venv/bin/python -B` and the script's name. The last ended at 19:02 IST
by that machine's clock.

- scripts/test_ingest_fields.py: 62 checks of 62 in 1.3 seconds.
- scripts/test_ingest_held.py: 145 checks of 145 in 18.9 seconds.
- scripts/test_ingest_run.py: 106 checks of 106 in 52.2 seconds.
- scripts/test_check_run.py: 51 checks of 51 in 4.1 seconds.
- scripts/test_check_table.py: 41 checks of 41 in 1.0 seconds.
- scripts/test_db_loader.py: 127 checks of 127 in 0.9 seconds.

macOS 27.3.1, Python 3.12.16 in .venv, griffe 2.3.0, pandas 3.0.5. No
database was used, and no ingest was run on that machine: the children
of these tests are stand-ins or work on a package written by the test,
and nothing is fetched.

## 45. Compared by what pip installs (28 and 29 Dec)

A comparison is worth something only if it reads the package. 44.18
found fifteen packages of which the ingest reads something else, and
called for a mend before the catch-up is loaded, because what is loaded
is held from then on. This is the mend. Before it was written the
question was asked again, of every release and of a source that does not
guess: the list of files in the release's wheel. The answer is larger
than 44.18's.

Written and tried on Linux, on the machine of §44: Python 3.12.3, griffe
2.3.0, pandas 3.0.5, PostgreSQL 16.16. Where nothing else is said, PyPI
is cut off at 26 Dec, 19:19 UTC, the moment the trial of 44.12 began.

### 45.1 How many packages were read wrong

A source archive does not say which of its folders is the package. The
ingest guessed it from the folders' names: the top of the archive, or
`src` or `lib`, then the first folder that has Python in it. A wheel
does say it. Its files lie as pip puts them into site-packages, and a
zip has its list of files at its end, so the list of a wheel of 20 MB
costs one or two requests of 128 KB.

So the 6,388 releases the trial of 44.12 compared, or began a chain
with, were held against their wheels. How many of the Python files pip
installs (tests apart) are in the folder the ingest read, each at its
place?

| of the installed files | releases |
|---|---|
| nine tenths or more were there | 5,938 |
| half to nine tenths | 49 |
| some, but less than half | 0 |
| not one | 252 |
| the wheel installs no Python module | 72 |
| the release has no wheel | 77 |

Nothing lies between a half and nothing. The 252 are of 21 packages. For
one of them, mmh3, the run found no module and said so. Three more were
read wrong although their files are in the folder, because other modules
were taken there: langgraph, librt and google-cloud-aiplatform. That
makes 23 packages:

| package | was compared by | pip installs | releases | held "nothing broke" | new "nothing broke" |
|---|---|---|---|---|---|
| ast-serialize | `crates`, code in Rust with its test data | `ast_serialize` | 10 |  |  |
| cbor2 | `docs/conf.py` | `cbor2` | 12 | 6 | 6 |
| google-cloud-aiplatform | `vertexai`, `agentplatform` | `google.cloud.aiplatform`, `vertexai`, `agentplatform` | 22 | 8 | 11 |
| grpcio | `boringssl`, a build script; since 1.85 `grpcio.grpc` | `grpc` | 21 |  | 17 |
| hf-xet | its tests | `hf_xet` | 12 | 7 | 4 |
| httplib2 | `python2` and `python3` | `httplib2` | 2 |  |  |
| jiter | `crates` | `jiter` | 8 |  | 3 |
| kiwisolver | `py.kiwisolver` | `kiwisolver` | 10 | 9 |  |
| langgraph | `bench` | `langgraph` | 27 |  | 26 |
| librt | `build_setup.py` | `librt` | 11 |  | 9 |
| multiprocess | `py3.10` and 15 more folders | `multiprocess` | 1 |  |  |
| orjson | `include/cargo` | `orjson` | 10 | 9 |  |
| psycopg2 | `extras`, `sql` and five more, loose | `psycopg2` | 6 |  | 5 |
| psycopg2-binary | the same | `psycopg2` | 10 | 9 |  |
| pycryptodome | scripts in `src/test` | `Crypto` | 23 | 9 | 12 |
| pycryptodomex | scripts in `src/test` | `Cryptodome` | 9 |  | 8 |
| pydantic-core | `src/self_schema.py` | `pydantic_core` | 15 | 9 | 5 |
| pymupdf | `utils`, `table` and others, loose | `pymupdf`, `fitz` | 14 | 6 | 1 |
| rpds-py | `docs/conf.py` | `rpds` | 12 | 9 | 2 |
| ruamel-yaml | `clibz`, a helper | `ruamel.yaml` | 3 |  | 1 |
| ruff | `crates` | `ruff` | 21 |  |  |
| uuid-utils | `benchmarks` | `uuid_utils` | 9 |  | 8 |
| uv | `crates` | `uv` | 36 | 9 | 25 |
| together | | | 304 | 90 | 143 |

**44.18 is corrected by this.** It said fifteen packages, and 58 held
and 109 new releases that say "nothing broke" for that reason. It is 23
packages, 90 held releases (and the two of hf-xet that 44.15 names) and
143 new ones; for 16 of these the run had found a version string alone,
which the loader does not take for a change. It had looked at the newest
release of each package, and at every release of those that looked wrong
there. grpcio looks right in its newest releases and wrong in the
fourteen before them. Others have their own code compared under names
nobody can import (`extras.Json` for `psycopg2.extras.Json`), or only a
part of it: of the 1,703 Python files google-cloud-aiplatform 2.13.0
installs, the 1,397 below `google/cloud` were not read. A list of
modules read by eye does not show that. A list to hold it against does.

Two smaller things came out of the same lists. Some packages had a
module read beside their own that pip does not install: `_cffi_src` of
cryptography, `bench` of langsmith, `bro` of brotli, `failure_demo` of
pytest-timeout. And of some an installed module was not read:
`mpl_toolkits` and `pylab` of matplotlib, `tiktoken_ext` of tiktoken.

### 45.2 What a run does now

**The wheel says what is compared, the archive is where it is read**
(`run_ingest.fetch_release`). For each release:

1. The source archive is fetched and its folder guessed, as before.
2. The wheel's list of files is read. The modules to compare are the
   ones pip installs. Left out are `docs` or `tests` that a wheel
   installs beside its package by mistake, and a folder of stubs for
   another package (`yaml-stubs`).
3. If at least half of the installed files are in the guessed folder, it
   is the package, and those modules are read in it. That is so for
   5,987 of the 6,239 releases that install something: 96 in 100.
4. If not, the wheel's own Python files are read. Only they are fetched,
   a few hundred kilobytes of a wheel that may have 20 MB.

A rule on the folders' names was written first, as 44.18 has it at its
end: look for a folder of the package's own name, and never into tests,
benchmarks or documentation. It mended the fifteen. Held against the
wheels it left others wrong, grpcio and google-cloud-aiplatform among
them, and it was dropped.

**A pair is read from two archives or from two wheels** (`one_kind`),
never from one of each. An archive has files no release installs, and a
wheel has files that are written when it is built; side by side they
would show as added and removed. So where a chain passes from one kind
to the other, the release between is read once from each. A pair that
needs the two wheels and lacks one of them is not compared, and its
newer release is `analysis_failed` (`NotOfOneKind`).

**Which wheel** (`download.choose_wheel`): the one pip takes on Linux,
x86_64, with Python 3.12. That is written out and not asked of the
machine, so that every machine reads the same one. It is so for 6,230 of
the 6,311 releases that have wheels. For 79 pip would take none of them
(wheels for older Pythons only): then the one for the newest Python 3. A
wheel for Python 2 alone counts as none. That was learnt the hard way:
multiprocess has other code for each Python, its 0.70.12.1 has wheels
for Python 2 only, and held against the release before it showed 45
changes where there was none.

**Without a wheel** (77 releases of 22 packages) a release is read from
its archive by the guess, as before, and held against neighbours that
are read from theirs. Beside one that is read from its wheel it is held
against nothing. So if a run comes between the upload of a release's
archive and that of its wheels, and the package is one whose archive is
guessed wrong, that release is `analysis_failed`: not a false "nothing
broke".

**A wheel that does not come** is a release that was not reached: it and
everything after it wait for the next run, as for an archive (44.2).

**A release that installs no Python module** has none to compare and is
`analysis_failed` (NoPythonModule). fastmcp is one since 4.0. Its wheel
holds nothing and names fastmcp-slim as its dependency, whose wheel has
the code. The archive of fastmcp has that code as well, and was compared
as `fastmcp_slim.fastmcp`, a name nobody can import.

### 45.3 Four more ways to be wrong without a sign

With the right files read, some releases still came out clean that are
not, and some names were said to be gone that are there. Each of these
is mended in `api_extract.py`.

**All names come from a compiled module.** hf-xet's one Python file is
`from .hf_xet import *`, and the module it means is compiled and has no
stub file. Two versions of that file are the same whatever happened to
the package. Such a pair raises now (`all_compiled`), and the release is
`analysis_failed`. Among the 500 packages these are hf-xet and two old
releases of fastuuid. A package that has stub files (rpds-py, jiter,
orjson, mmh3) is compared by them.

**An `__all__` that cannot be read.** rpds and jiter say
`__all__ = rpds.__all__` and mean their compiled module. griffe cannot
work that out and keeps the expression as the package's one public name.
Every name in it is then a private one, and no change of it is reported.
So jiter's releases came out clean from the right files, and two of them
are not: 0.10.0 changed a default of `jiter.from_json`, and 0.17.0
dropped two methods of `jiter.LosslessFloat`. A test with a stub file of
two lines found it. Now such an `__all__` counts as none, and a name is
public unless it begins with an underscore.

**A function that a stub file gives in several ways** (`@overload`).
griffe 2.3.0 raises when it joins such a stub file to a module that only
imports the function, from a compiled module or from one that is not
loaded yet. The stub file was then all there was of the module. attrs is
such a package since 24.1.0: `attrs.define`, `attrs.field` and
`attrs.frozen` were said to be removed there, in the trial as in the
published data, and they are all there. cbor2 is one since 6.0.0. And a
function that is given only in several ways, by a stub file or by a
module that is one, is no member of its class for griffe. If it was
given in one way before, it was said to be gone: `Timestamp.round`,
`floor` and `ceil` of pandas 3.1.0, `Socket.send` of pyzmq 27.2.0, 21
names of seven packages in the trial. The mend (`_mend_stub_overloads`,
`still_given`) puts a function of ours in the place of one of griffe's
own. There is no other way in, and the run is pinned to griffe 2.3.0.

The second half of it was wrong at first. griffe makes an empty entry
for every function it reads, and the first version took any entry for a
way. It also asked the class that had the function before, not the one
that lost it. So in the first 125 packages it hid 70 removals that are
true: `S3Logger` of litellm 1.111.0 has another base and lost 55 names
with the old one. All tests passed. The comparison with the trial's rows
showed it, and both cases are tests now.

**A star import from the module that is loaded after it.**
`attrs/validators.py` is `from attr.validators import *`, and attr comes
after attrs. griffe follows such an import when it loads the module, and
only into what is there by then, so attrs.validators had no name in it.
It is asked a second time now, when all modules are there. In the newest
release of each package it makes a difference for attrs, plotly and
pypdfium2.

### 45.4 The run of all 500

With this part's code and both lists (45.5), on 28 Dec from 16:47 to
18:04 UTC, two workers on two cores: 1 hour 17 minutes, exit 0, no
package past its limit and none killed. 57,861 rows, 5,814 releases
compared, 9,415 parameter lists. The trial had taken 1 hour 44 minutes.
After the run lines were added to both lists, and the packages they name
were done again: pyzmq, fastuuid and multiprocess. On 29 Dec
`NotOfOneKind` came in (45.2) and the line for networkx 3.3, and 23
packages were done again: networkx, fastuuid and the 21 that have a
release read from its wheel. The numbers here are those of the last
state. `NotOfOneKind` changed no row: two comparisons of multiprocess
that had failed before say another reason now.

It was held against the last run of the trial (44.12), release by
release and column by column:

| | packages |
|---|---|
| the same rows and the same verdicts | 456 |
| 19 of the 23 | 19 |
| a module less (45.1): brotli, cryptography, duckdb, dulwich, future, langsmith, pytest-timeout, weaviate-client | 8 |
| a module more: black, matplotlib, tiktoken | 3 |
| 45.3: attrs, confluent-kafka, frozenlist, modal, pandas, pyzmq, tree-sitter, wrapt | 8 |
| compared for the first time: fastuuid, mmh3 | 2 |
| installs nothing itself: fastmcp | 1 |
| held rows are taken back (45.5): networkx, rapidfuzz | 2 |
| a version string more: snowflake-sqlalchemy | 1 |

Two columns are left out of this where they had to differ:
`prior_breaks_in_module`, which counts the rows before, and `moved_to`
in 51 rows, where the trial still named a private place (44.16).

**What the 23 say now** of the releases that said "nothing broke":

| | clean by their own code | have changes | nothing to compare |
|---|---|---|---|
| 90 held | 66 | 17 (169 rows): pycryptodome 8, pymupdf 6, pydantic-core 3 | 7: hf-xet |
| 143 new | 114 | 25 (209 rows): pycryptodome 6, pycryptodomex 5, langgraph 5, grpcio 3, pydantic-core 2, and one each of cbor2, google-cloud-aiplatform, pymupdf and uuid-utils | 4: hf-xet |

So for 42 of the 233 it was not only said without ground, it was wrong.
uuid-utils 1.0.0 is one: `uuid7` has lost the parameters `timestamp` and
`nanos`.

**Are the rows true?** griffe was not asked again. All 1,564 rows of the
23, and of attrs, fastuuid, matplotlib, mmh3 and tiktoken, were held
against the Python files of the two wheels with Python's own parser: is
the name there before, and gone or different after? 1,326 are as the
files say, and 135 more once star imports are followed. The other 103
were looked at by hand, most of them in pymupdf's `mupdf.py`, where a
program that reads one definition of a name misses the other. They are
as the files say, too. Some mean little. Where a name is assigned in
several places griffe keeps one of them (`pymupdf.linkDest.flags`,
`ruamel.yaml.cyaml.__yaml_lib`, `xaxis` in matplotlib). And pycryptodome
4.0.0 has dropped its stub files, so that names which were `a = b` there
and are functions in the code have "changed their kind".

### 45.5 The held verdicts that are taken back

`ml/ingest/taken_back.txt` names 67 held releases of 22 packages whose
verdict does not stand. A run and both checks read it beside the data
file, and take such a release as one the file holds without a verdict
and without its rows: 57 as `unknown`, so that the run finds a verdict
anew and it is loaded, and 10 as `analysis_failed`, because there is
nothing to compare: nine of hf-xet and brotli 0.6.0, whose release
before installs a compiled module alone. The list is for one data file,
named by its sha256. For any other it says nothing, so it cannot take
back what a later run has found, and nobody has to remember to empty it.

| package | releases | held rows | of them right | gone | new |
|---|---|---|---|---|---|
| attrs | 24.1.0, 25.4.0, 26.1.0 | 10 | 7 | 3 | 2 |
| brotli | 1.1.0, 0.6.0 | 1 |  | 1 |  |
| cryptography | 47.0.0, 48.0.0, 49.0.0, 50.0.0 | 73 | 53 | 20 |  |
| frozenlist | 1.4.1 | 5 | 2 | 3 |  |
| grpcio | 1.81.0 | 2 |  | 2 | 11 |
| hf-xet | 1.3.2, 1.4.0, 1.4.1, 1.4.2, 1.4.3, 1.5.0, 1.5.1, 1.5.2, 1.6.0 |  |  |  |  |
| httplib2 | 0.20.4 | 5 |  | 5 |  |
| jiter | 0.10.0, 0.17.0 | 3 |  | 3 | 3 |
| langsmith | 0.11.2, 0.12.0, 0.12.3, 0.13.0 | 13 | 10 | 3 |  |
| librt | 0.8.1 | 1 |  | 1 |  |
| matplotlib | 3.11.0, 3.11.1 | 101 | 101 |  | 26 |
| networkx | 3.3 | 8 | 8 |  | 3 |
| pycryptodome | 3.16.0, 3.17, 3.18.0, 3.19.0, 3.19.1, 3.21.0, 3.22.0, 3.23.0 |  |  |  | 50 |
| pydantic-core | 2.47.0, 2.48.0, 2.49.0 |  |  |  | 22 |
| pymupdf | 1.26.5, 1.26.6, 1.26.7, 1.27.1, 1.27.2, 1.27.2.2, 1.27.2.3, 1.28.0, 1.28.2 | 61 |  | 61 | 284 |
| pytest-timeout | 1.4.0 | 1 |  | 1 |  |
| pyzmq | 27.2.0 | 41 | 37 | 4 |  |
| rapidfuzz | 3.12.1 | 8 |  | 8 |  |
| ruamel-yaml | 0.19.0 | 1 |  | 1 | 1 |
| ruff | 0.16.0, 0.16.1, 0.16.2, 0.16.3, 0.16.4, 0.16.5, 0.16.6, 0.16.7, 0.16.8 | 35 |  | 35 |  |
| tiktoken | 0.7.0, 0.10.0 | 4 | 4 |  | 2 |
| wrapt | 2.1.0 | 2 |  | 2 |  |

"Right" are the rows that came out again: 191 as they were, and 31 with
another count of inheriting classes or other export paths. 153 did not
come again. 133 of them are on files pip does not install or under names
nobody can import, and 20 said that a name is gone that is there. None
of these has a usage count; the 28 rows that have one all came again.
The new rows are among those of 45.4 that were held against the files;
networkx's three were looked up in 44.15.

It says the opposite of the reviewed list (44.11), where a line means
that the held rows stay. 17 of the 22 of 44.12 are still there. The
other five are on this list now: hf-xet 1.4.0, 1.4.1 and rapidfuzz
3.12.1, which were to be corrected by hand after the load (44.15),
ruamel-yaml 0.19.0, and, as the API side asked on 29 Dec, networkx 3.3.
Its eight held rows are right, and three are missing: `PlanarEmbedding`
refuses `add_edge`, `add_edges_from` and `add_weighted_edges_from` since
that release. So nothing is left to be done by hand after the load.

**17 releases held without a verdict have one now**, because the package
was not found in their archives before: cbor2 6.0.0 (9 changes),
httplib2 0.31.0 (11) and multiprocess 0.70.18 (1); six more of
multiprocess and seven of fastuuid without a change; and fastuuid 0.7.0,
which begins its chain. A load takes such a verdict only for a release
on the reviewed list, so they were looked at and are on it. For the
thirteen without a change every definition of the two wheels was
compared by Python's parser. What differs is a version, a licence text,
names that are private or left out of the module's `__all__`, additions
(functions, and a parameter with a default), and one type hint, of which
griffe says nothing.

With both lists `check_run.py` ends with 0. Of the 2,672 held releases
with a verdict 2,588 came out exactly as held, 17 stay by the reviewed
list, and 67 are taken back.

### 45.6 On a real PostgreSQL

The table was rebuilt from the data file as in 44.13, with the nine
migrations and a load role that has the least rights: SELECT on the
seven tables, INSERT and UPDATE on package, release, breakage,
prediction and signature_change, and the sequences of the first three.
Then, in the order in which it is to be done:

1. `check_table.py`: exit 1. It names each of the 67 releases and says
   that what `--taken-back` prints has to be run first.
2. `check_table.py --taken-back` prints one statement. As the load role
   it is refused: that role may delete nothing. With one of the releases
   changed in the table beforehand it refuses itself, "373 rows and 66
   releases were found where 375 and 67 were expected. Nothing was
   changed." As the owner: 375 rows are gone, their scores with them,
   and 67 releases are without a verdict. A second time it refuses
   again.
3. `check_table.py`: exit 0. All 21,077 rows the file has beside those
   are in the table and the same.
4. The load as the load role, 16 seconds: 37,242 rows that are new,
   16,395 that were there, 9,415 parameter lists. The 17 releases on the
   reviewed list that are held with a verdict are as they were, by one
   hash over their rows. Of the 67, 41 have changes now (626 rows), 16
   have none, and 10 are `analysis_failed`.
5. The check and the load once more: exit 0, and nothing changes.
6. The first night. A data file was built from that table, and a
   `--new-only` run of all 500 packages started from it, on 29 Dec at
   07:02 UTC: 4 minutes, 34 releases compared, 26 rows. Both checks end
   with 0, the load goes in, and a second one changes nothing. The list
   of 45.5 says nothing to that run, as it should.

### 45.7 The tests

`scripts/test_ingest_wheel.py` is new, with 83 checks: which wheel is
chosen, reading it in pieces, what it installs, one release, a pair, a
chain whose layout changes half way, and 45.3. Three have more than
before: `test_ingest_held.py` 156 (145), `test_check_run.py` 59 (51),
`test_check_table.py` 49 (41). `test_ingest_run.py` (106),
`test_ingest_fields.py` (62) and `test_db_loader.py` (127) have the
checks they had. No test needs the network.

One check of `test_ingest_run.py`, which is not new, failed once on 29
Dec, on a machine that was busy with other jobs. A run that begins in
the moment in which another was killed outright was refused its folder:
a child that was just being started still had the lock file open. That
was tried 240 times: two of 120 were refused, and none of 120 since a
run asks for a taken folder again for two seconds (`LOCK_WAIT_S`). It
has two checks in `test_ingest_held.py`.

Every new condition was broken once in a copy of the tree, 97 in all,
and a test noticed each. Under griffe 2.2.0 and 2.5.0 the five scripts
that use griffe end with 0, too. The other 27 test scripts of the
repository end as they did after part b.

### 45.8 Three conditions and two questions of the API side (29 Dec)

The API side agreed on 29 Dec to this part and to the order of 45.6: the
run and its check, a restore point, the statement, `check_table.py`, and
the load straight after. It set three conditions.

1. *Both sides of a pair come from the same kind of file.* Of the 5,814
   pairs that were compared, 5,576 were read from two archives and 238
   from two wheels, none from one of each. But the code had left one way
   open: beside a release that is read from its wheel, one without a
   wheel was still read from its archive. That is closed now (45.2).
   Among the 500 packages it is the case for two pairs of multiprocess,
   around 0.70.12.1. They had failed before, too, because the two sides
   had no module name in common.
2. *The corrections check themselves*: one transaction, with the counts
   that are expected, and nothing is changed if the table differs. What
   `--taken-back` prints is that (45.6). The corrections of hf-xet and
   rapidfuzz are in it.
3. *A rehearsal first.* The statement, `check_table.py` and the load are
   run on a branch of the production database. If that passes, the same
   is done in production, and if it stops half way there, the way back
   is the restore point.

It asked for networkx 3.3 to be corrected with the others (45.5), and it
asked two questions.

**`attrs.define` is widely imported. Why had its wrong removal no usage
count?** Because it was not looked for. The usage scan follows the
module names that the rows of `changes.csv` begin with on the day it
runs (`run_usage.tracked_roots`), and no others. The counts in use are
from before 6 Sep, when `changes.csv` had the last six releases of each
package. The changes of attrs in those are all under `attr`. The removal
of `attrs.define` is in 24.1.0, which came in later. So this 0 says "not
looked for", and not "no user".

How many names that concerns was worked out from the rows and from
PyPI's dates. Of the data file's 282 module names 21 had nothing in the
last six releases that their package had on 5 Sep, not even a version
string. None of the 21 has a count in the file, as it should be if they
were not followed. Then the scan was run here on 29 Dec with all the 282
names, over the 1,500 packages that are downloaded most: 11 minutes, 39
packages without a result, 33 of them because they have no source
archive. Seven of the 21 have users in it: `tomli.load` 28 packages,
`attrs.define` 12, `brotli.compress` 11, and names of backoff, cfgv,
rapidfuzz and zipp one or two. That is 22 rows of the file, where 868
have a count. So for this reason the labels of the frozen data miss
about one positive in forty. Of the 153 rows that go for good (45.5)
five have users in this scan, three of attrs and two of rapidfuzz, and
all five say that a name is gone that is there.

After the load this matters more. 140 of the run's 409 module names are
not in the data file, `transformers` with 4,693 rows first among them,
and 12,229 of its 57,861 rows begin with one of these. Where a name was
not followed in September, its rows have no count until the scan is made
again. And the site does not stay silent there: of a release without a
single count it says that none of its changes is imported by any of the
scanned packages (`NoneImportedNote` in `web/`). Nobody has looked. So
the scan is best made from the run's files before the load, and its
counts loaded with the rows. That was tried here on 29 Dec. The scan of
the 409 names took 21 minutes on the two cores, beside other jobs, and
found 40,537 symbols in use. It needs no secret. The load runs without
`--no-usage` then, 17 seconds, and the load role needs INSERT and UPDATE
on `usage_index`, which the role of 45.6 has not. 52 releases of 28
packages have a count only thanks to a name that is new: `grpc` of
grpcio is one, whose `ChannelCredentials` 27 packages import. Of these
the site's sentence would have been wrong. After such a load
`check_table.py` stops against the old data file, whose counts are
September's, so it has no use again before the new file is there. This
is a proposal to the API side, made on 29 Dec, and not agreed yet.

**Are there real changes among the rows that only the reverse order
finds?** Yes. Of the 83 of 44.14, 79 are as the sources say. Nine of
these are in the dataset, in releases that keep their held rows. The
other 70, in 36 releases, will be missing in the table: 48 new values of
class attributes, most of them settings of transformers and sqlglot; 14
on the parameters of a function (transformers 6; jedi, mypy, python-pptx
and sqlalchemy 2 each); 5 return types; 2 changes of kind; and one
method that is gone. The README names it among the limitations. The way
out is 44.14's: to compare an inherited member in every class that has
it. It is on the roadmap.

### 45.9 What is left open

- **The frozen dataset keeps the wrong rows**, as the ranking figures
  were measured on them. It has 116 rows of the 23 packages. None has a
  usage count, so none was a positive. It and the holdout stay as they
  are, as both sides agreed on 29 Dec, and the write-up in January says
  that some of their rows are wrong and for which reason.
- **The published data file has the same wrong rows**, and the bot and
  `breakrank-fix` read it. A new one is built from the table soon after
  the load, as a gzipped release asset (44.15).
- **An `__all__` that cannot be read, further down.** In the newest
  releases of scikit-learn, databricks-sdk, google-cloud-aiplatform and
  future a module below the package has one, and there it is read as
  before: a change of a name in it is not reported. So is an `__all__`
  that has some names and an expression beside them.
- **A function given in several ways is not compared.** Nothing false is
  said of it. A change of one of its ways, or its end, is not seen.
- **A package that installs nothing itself** (fastmcp) could be followed
  to the package that has its code. It is not.
- **`inherited_by` counts a class once for each module of the package it
  is reached by.** It did so before, for pytest for example. The counts
  of matplotlib 3.11 are doubled by it now that `pylab` is read.
- **Packages without a source archive** (torch, onnxruntime, triton) are
  still left out: a run lists releases by their archives. With wheels
  read, nothing stands in the way of taking them. It would be a change
  of what the dataset is.
- **A module that is installed from elsewhere in the archive** than the
  package is not read, when the package itself fits: `vertex_ray` of
  google-cloud-aiplatform, `litellm_cli` of litellm, five loose modules
  of pexpect 4.2.0, `sqlalchemy_bigquery_vendored`.

### 45.10 The checks on the first machine (29 Dec)

The seven test scripts were run once each on the first machine on
29 Dec, in the foreground, from the repository root, at 1a2ce37, the
second commit of this branch, each with `PYTHONDONTWRITEBYTECODE=1
.venv/bin/python -B` and the script's name. The last ended at 15:27 IST
by that machine's clock.

- scripts/test_ingest_fields.py: 62 checks of 62 in 1.6 seconds.
- scripts/test_ingest_held.py: 156 checks of 156 in 38.1 seconds.
- scripts/test_ingest_run.py: 106 checks of 106 in 63.1 seconds.
- scripts/test_ingest_wheel.py: 83 checks of 83 in 3.2 seconds.
- scripts/test_check_run.py: 59 checks of 59 in 10.2 seconds.
- scripts/test_check_table.py: 49 checks of 49 in 2.7 seconds.
- scripts/test_db_loader.py: 127 checks of 127 in 1.8 seconds.

macOS 27.3.1, Python 3.12.16 in .venv, griffe 2.3.0, pandas 3.0.5. No
database was used, and no ingest was run on that machine: the children
of these tests are stand-ins or work on packages written by the tests,
and nothing is fetched.

## 46. The usage scan, mended before its counts are loaded (30 Dec)

The API side agreed on 30 Dec to 45.8's proposal: the usage scan is made
from the run's own rows, before the load, and its counts are loaded with
the rows. Until now a scan was started by hand, on one machine, and its
result was looked at. From now on it is a step between two others. So it
was read again, and held against what pip installs.

### 46.1 What was wrong with it

**A package could count as a user of its own names.** A scan leaves out
what a package uses of itself. What is its own was asked of the folders
in its source archive, by the guess of 45.1. In the scan of 45.8, 12,521
of the 90,094 uses it wrote down were of this kind, in 13 packages:
google-cloud-aiplatform 11,165, langgraph 420, grpcio 329, ruamel-yaml
214, multiprocess 147, matplotlib 103, and seven more with 143 together.
The site would have said of `uuid_utils.uuid6` that one of the scanned
packages imports it. That one was uuid-utils.

**Where many packages share one top folder, their use of each other was
left out.** google-cloud-storage has its code in `google/cloud/storage`,
and was taken to own all of `google`. So nothing it uses of
`google.auth` or `google.api_core` counted, and the same in `azure`,
`opentelemetry` and `snowflake`. This is older than the last weeks: the
counts of September have it too.

**One file could lose a package.** In sympy, executing, asttokens and
basedpyright one file has an expression that is nested too deep for the
scan's walk. The error ended the whole package, and sympy is one of the
two packages that use mpmath.

**The alarm could be swallowed** by a download's retry (F34).

**It ended with 0 whatever came of it.** On a day on which PyPI cannot
be reached it would have written a short list of counts, and the load
would have taken it.

**An earlier scan's count stayed.** The load adds and updates. A name
that had three users in September and has none today kept its three,
beside counts made in December.

### 46.2 What it does now

- *What is a package's own is asked of the files pip installs*, one by
  one (`own_modules`), as the ingest does it since 45.2. A name is a
  package's own when it lies in a module that comes with the package. A
  shared top folder is nobody's, also when a package ships an
  `__init__.py` there that says so (databricks, dbt, backports). Of the
  409 module names of the run, 11 are folders that several of the 1,500
  packages install into.
- *A file that cannot be walked is left out*, and not its package.
- *What could not be had is asked for once more* at the end. If more
  than 5% of the packages could not be had, the exit code is 1, and the
  same command again asks only for those. A package without a source
  archive is not counted: there is nothing to have.
- *It works in the run's folder* (`--out`, as the ingest has it) and
  refuses a folder with the frozen data. A scan is not carried on after
  the rows have changed.
- *The load refuses* a scan that is not finished or was made for other
  rows. Counts without a `usage.json` are loaded as before.

### 46.3 The conditions of the API side

They came with the approval of the part before this one, on 30 Dec.

**A name that has a count today and is not found by the new scan is set
to 0**, so that old and new counts are not mixed. The load does it with
an update, as its role deletes nothing. The API reads a 0 and a name
that is not in the table alike. A 0 says that nobody imports the name,
so every name in the table has to be looked for, and the run's rows are
not enough for that: the releases on the reviewed list keep their rows
in the table and have none in the run. `cython.exceptval` of cython
3.3.0 is one, and two packages import it. So the scan follows the module
names of the run, 409, and those of the data file it started from, which
adds `cython`: 410. The names of the verdicts that are taken back (45.5)
are left out, as their rows are out of the table before the load:
`utils`, `bench`, `python3` and nine more. The table is the union of all
earlier runs and can still hold a name under another module. The load
counts those apart and names the modules.

**The scan's date and its list of 1,500 packages are kept with the
run.** `usage.json` says when the scan was made and of which day the
list of the most downloaded packages is, and `usage_packages.csv` has
the list itself: each package by rank, the version that was read, how
many names it uses, or why it was not read. The scan of September wrote
down which packages it was done with, and neither their versions nor its
date.

**The files of the scan belong to the run.** The rehearsal and the
production load use the same ones, as they use the same rows.

### 46.4 The scan again

The same rows and the same list of 1,500 packages as on 29 Dec, on 30
Dec, two workers on two cores: 9 minutes, where 45.8 took 21 beside
other jobs. 1,465 packages were read, 34 have no source to read, one
could not be unpacked (py-vapid).

| | 29 Dec | 30 Dec |
|---|---|---|
| pairs of a package and a name it uses | 90,094 | 88,981 |
| names in use | 40,537 | 31,844 |
| packages that use a name in `google.auth` | 37 | 71 |
| rows a load sends that have a count | 827 | 890 |
| releases with at least one such row | 300 | 320 |
| of these, only thanks to a name that is new in the data | 52 of 28 packages | 53 of 29 packages |

12,567 pairs are gone: the 12,521, and 46 of packages that have a newer
release since. 11,454 are new, among them 4,605 under `google`, 2,261
under `azure` and 1,821 under `opentelemetry`. Of the google packages 4
were users of `google.auth`, and 36 are. Of the rows 71 get a count and
8 lose one: `uuid_utils` five, `grpc` two, `google.cloud.aiplatform`
one. All eight had the package itself as their only user.

So three numbers of 45.8 are corrected here: 40,537 names in use, 52
releases of 28 packages, and 27 packages that import
`ChannelCredentials` (26 today).

### 46.5 On a real PostgreSQL

The run of 45.4 with these counts was loaded into a PostgreSQL 16 whose
table was rebuilt from the data file, in the order of 45.6 and as the
load role, with INSERT and UPDATE on `usage_index`. Today's table also
holds the names of September's scan that no row has, nearly all of its
39,154. The scan of 29 Dec, which counted in the same way, stood in for
them, so the table had 40,505 names with a count before the load.

The load took 9 seconds. 12,364 names were not found again and are 0
now, all of them under modules the scan followed. 12,263 of them had no
other user on 29 Dec than the package they are in. **So the load will
say of thousands of names that they are 0 now, and that is as it should
be.** A second load changes no count. `check_table.py` stops after such
a load, as 45.8 says: the published data file has September's counts,
and the new one comes from this table.

### 46.6 The tests

`scripts/test_usage_scan.py` is new, with 25 checks, and needs no
network: a small PyPI of twenty packages is written to a temp folder,
among them a package whose archive leads to the wrong folder, four that
share one, one with a compiled module only and two without a wheel.
`scripts/test_db_loader.py` has 136 checks, nine more. 51 conditions
were broken one at a time, and a test noticed each. Three of them had
gone unnoticed at first: a line that is there twice, the hour a scan was
begun, and the command handing the scan on to the load. Three checks
were added or changed for them.

### 46.7 What is left open

**The labels of the frozen data miss positives, for three reasons.** A
name counts as used there when at least one package was found that uses
it, by any of its paths: 868 rows. Held against this scan, rows without
a count that do have a user were missed:

- 22 because their module name was not followed (45.8), about one in
  forty;
- 7 because their only users are sister packages in a shared folder;
- up to 49 because their only user is one of the four packages of 46.1
  that one deep file loses: 28 of mpmath (sympy), 18 of
  typing_extensions (basedpyright), 2 of asttokens, 1 of pygments. This
  holds as far as the scan of September lost the same four, and 46.8
  says whether it did.

The frozen files stay as they are (45.9). The write-up in January says
this, as the API side asked for the first of the three.

**When these counts are loaded, the README's lines on the usage scan
change**: its "early September", its number of names, and that it
followed only some of the module names.

**34 of the 1,500 packages are not read**, as they have no source
archive (33) or one that the scan cannot make out (1). torch, tensorflow
and ray are among them. Their wheels could be read, as the ingest reads
them.

**A use in a package's tests counts**, as it always did: `pytest` is the
most used module.

### 46.8 The checks on the first machine (30 Dec)

The eight test scripts were run once each on the first machine on
30 Dec, in the foreground, from the repository root, at e6e84db, the
second commit of this branch, each with `PYTHONDONTWRITEBYTECODE=1
.venv/bin/python -B` and the script's name. The last ended at 12:47 IST
by that machine's clock.

- scripts/test_usage_scan.py: 25 checks of 25 in 1.6 seconds.
- scripts/test_db_loader.py: 136 checks of 136 in 0.9 seconds.
- scripts/test_ingest_fields.py: 62 checks of 62 in 0.7 seconds.
- scripts/test_ingest_held.py: 156 checks of 156 in 19.2 seconds.
- scripts/test_ingest_run.py: 106 checks of 106 in 55.7 seconds.
- scripts/test_ingest_wheel.py: 83 checks of 83 in 1.6 seconds.
- scripts/test_check_run.py: 59 checks of 59 in 4.9 seconds.
- scripts/test_check_table.py: 49 checks of 49 in 1.3 seconds.

macOS 27.3.1, Python 3.12.16 in .venv, griffe 2.3.0, pandas 3.0.5. No
database was used, and no ingest was run on that machine.

For 46.7 the list of failures of September's scan was read, which is on
this machine only (`data/usage_failures.csv`, 92 packages). It has a
RecursionError for: asttokens, basedpyright, executing, sympy.
That is 49 of the 49 rows named there.

## 47. The next data file, and how the tool gets it (30 Dec)

After a load the site has the new data. `breakrank-fix`, the bot and the
next run of the ingest do not: they read the data file, and that one was
made on 20 Oct from the files of one run (38.13). This part makes the
next data file after every run, and lets the tool, the bot and the next
run fetch it. Nothing is published yet. The first file comes with the
catch-up.

### 47.1 How the next file is made

`scripts/next_bundle.py` makes it from the data file a run started from
and the files of that run. A held release that the run left alone is as
the older file has it. One that both have is what the run found, with
the loader's one exception: a release held as analysis_failed in which
nothing changed stays so until it is reviewed (rule C). A run that
`check_run.py` would stop makes no data file.

44.15 and 45.9 say that the file will be built from the table. It is
made from the files, for three reasons. It needs no secret, so the job
that has the database's does not make what is published. The table lacks
the export paths of the 17 releases that are kept as held. And reading
the table is not free (47.3). What was wanted from the table is that the
two say the same, and that is checked instead: after the load,
`check_table.py --no-run` holds the table to the new file, every row and
every release, before the file is published.

Tried with the run of 45.4, the counts of 46.4 and the PostgreSQL 16 of
46.5: 58,319 changes, 6,597 releases, 500 packages, made in 11 seconds.
All 58,319 rows are in the table and the same, with their counts and
their scores. Two releases differ, and may: annotated-doc 0.0.1 and
pure-eval 0.0.1 have a verdict in the table from an earlier run's window
(rule B).

**The counts of a night's new rows.** A scan is made with a catch-up and
not every night, and a new release brings names that no row had before.
So the data file has a fourth table, `usage`, with the count of every
name the scan found in use, 31,844 of them. The next file takes its
counts from there when its run has no scan of its own, and gives them
on.

### 47.2 Long values are shortened

44.15 measured what the file would weigh: 110 MB, more than GitHub takes
into a repository, and most of it in a few rows. 2,535 changed attribute
values of more than 1,000 characters have 86% of the text of all
messages, and seven rows of ghapi alone 19 of 48 MB. The tool shows 72
characters of a value.

Such a message is now 1,000 characters long: its beginning, how many
characters there are, and the sha256 of all of it. Two messages are the
same exactly when the shortened ones are, so the checks lose nothing.
The two values are cut to 200. **A changed default is never shortened**,
as `breakrank-fix` writes it into a project's code. The table keeps
everything in full.

| | today's file | the new one in full | the new one |
|---|---|---|---|
| changes | 21,452 | 58,323 | 58,319 |
| size | 28.6 MB | 109.7 MB | 30.9 MB |
| packed | 3.2 MB | 13.3 MB | 4.2 MB |

An older file is read as if it had been made like this, so a run that
starts from today's compares the same things.

### 47.3 What the checks read

Neon's free plan stops a project for the rest of the month once its
database has sent 5 GB, and the site stops with it. `check_table.py`
reads every row. Counted by a relay before the database, that was 70.7
MB each time. Now the database shortens the long values before it sends
them (`SHORT_DETAIL`), and it is 31.4 MB. On 2,753 messages of more than
900 characters the database and the tool's own function gave the same.

A night with both checks and the load sends 72 MB, so a month 2.2 GB.
With 1,000 packages it would be about twice that, close to the limit:
then the nightly check has to read less.

### 47.4 How it gets to the tool

`next_bundle.py` also packs the file, under a name with its date and
time, and writes `latest.json`: which file is the newest, how long it
is, and its sha256. The workflow is the API side's. The proposal to it:
one release on GitHub that stays, with the tag `data`, not marked as the
latest version. Each new file is added there, and only `latest.json` is
replaced.

`breakrank-fix --update` fetches `latest.json` and the file it names
into the user's cache folder. From then on the tool reads the newer of
that file and its own. It is the only option that uses the network, and
nothing about the project is sent. The new file is put in place whole,
and only when it is, byte for byte, the one `latest.json` names and the
tool can read it. Else the older one stays, and the exit code is 2. The
bot asks for the newest data at the start of each run and goes on with
its own when it cannot be had. The next run of the ingest gets the file
with `python -m fixer.update held.sqlite`, which needs nothing but the
standard library and `packaging`.

### 47.5 A night, tried

A `--new-only` run started from the new file on 30 Dec, 500 packages in
2 minutes 46 seconds, two workers on two cores. 54 releases had come
out, with 160 changes. `check_run.py`, the next file, `check_table.py`,
the load as the load role and `check_table.py --no-run` followed one
another, all with exit code 0. For a night in which nothing came out no
file is made.

### 47.6 The tests

`scripts/test_next_bundle.py` is new, with 51 checks: the six packages
of `test_check_run.py` through a catch-up and a night, what is refused,
the table after the load, and the fetch, with a stand-in for GitHub that
cuts files off, changes them, breaks off and fails. The fetch was tried
here with a real web server too. 56 conditions were broken one at a
time. A test noticed each. Two had gone unnoticed at first, a failed
release that has been reviewed and the file that is read again after it
was written, and got a check.

### 47.7 What is left open

- **The data file in the repository is still the one of 20 Oct.** The
  first new one is small enough to take its place. That is a step of its
  own after the load, with the README's figures, and before the next
  version is tagged.
- **The packages of the scan** go to the release with the file, as
  `usage-packages-<day>.csv`. The artifact of a workflow is deleted
  after 90 days.
- **numpy has no verdicts**: griffe stops with a CyclicAliasError on
  every pair of its releases, 2.6.0 of 28 Dec too. This is as it was.

### 47.8 The checks on the first machine (30 Dec)

The eight test scripts were run once each on the first machine on
30 Dec, in the foreground, from the repository root, at 4b145d8, the
second commit of this branch, each with `PYTHONDONTWRITEBYTECODE=1
.venv/bin/python -B` and the script's name. The last ended at 13:15 IST
by that machine's clock.

- scripts/test_next_bundle.py: 51 checks of 51 in 4.1 seconds.
- scripts/test_fixer_bundle.py: 50 checks of 50 in 0.7 seconds.
- scripts/test_fixer_locate.py: 75 checks of 75 in 2.0 seconds.
- scripts/test_fixer_rewrite.py: 70 checks of 70 in 2.2 seconds.
- scripts/test_check_run.py: 59 checks of 59 in 10.8 seconds.
- scripts/test_check_table.py: 49 checks of 49 in 2.7 seconds.
- scripts/test_ingest_held.py: 156 checks of 156 in 37.8 seconds.
- scripts/test_usage_scan.py: 25 checks of 25 in 1.8 seconds.

macOS 27.3.1, Python 3.12.16 in .venv, griffe 2.3.0, pandas 3.0.5. No
database was used, and no ingest was run on that machine.

## 48. moved_to: the check by hand and a narrower rule; two points on the usage scan (29 and 30 Dec)

A row that says a name is gone can also name the place where the name is
now (`moved_to`, 43.3). It is a guess from names. 44.16 says how the
guesses are checked before the site may show one, and sets the mark: at
most 2 of 109 moves may be wrong. Six count as wrong, so the guess alone
is never loaded. The rule is narrower from now on: a place can be sent
only where the definition stands there word for word as it was. In the
newest run of all 500 packages that is 121 of 299 names.

The narrower rule came out of the cases that were read. So it has to
pass a check of its own, and 48.3 writes down the terms of that check
before anyone has read for it. Until then nothing is sent:
`LOAD_MOVED_TO` stays False, for the load of January too.

48.6 and 48.7 are the two points of the API side's review of #57, on the
usage scan.

### 48.1 What was read, and what the readers found

**The script first** (step 1 of 44.16). The 109 moves are 323 names. The
newest full run (45.4) makes two moves that are not among them, of three
names in pycryptodome 4.0.0 and pymupdf 1.26.5, and they were taken in.
Of the 326 names 130 have the same text at the new place, in more than
one line, and count as right. That left 196 names to be read, in 96
moves.

**Then six moves before all others.** Side by side, the texts of six
moves looked like two different things. Three wrong ones among them are
enough to miss the mark, and then the rest need not be read. So before
the 96 were shared out, both readers were given these six, as five
cases, with the code at both places and what else the source shows. They
knew why these had been picked, and that they were taken for wrong. Each
answered before he had seen the other's answers.

| case | the name that is gone | the place named | Reader A | Reader B |
|---|---|---|---|---|
| 1 | fastmcp-slim 4.2.0 `fastmcp.skills.models.Skill`; the same in fastmcp 4.2.0, two moves | `fastmcp.skills.skill.Skill` | wrong | wrong |
| 2 | litellm 1.112.0 `litellm.tracing` | `litellm.proxy.control_plane.common.tracing` | wrong | wrong |
| 3 | litellm 1.112.0 `litellm.proxy.lens` | `litellm.integrations.lens` | wrong | wrong |
| 4 | modal 1.6.0 `modal.cli.cluster` | `modal.cluster` | wrong | wrong |
| 5 | shapely 2.1.0 `shapely.geometry.conftest` | `shapely.conftest` | wrong | cannot tell |

What the sources show:

1. The old class is still in `models.py`, under a new name, `MCPSkill`.
   The `Skill` in `skill.py` is a new class. Both readers say so.
2. The folder went to `litellm/integrations/lens/`, with the same files.
   The place named is one file of another thing. Both readers say so.
3. The folder's code is one level deeper, in
   `litellm/integrations/lens/proxy/`, as both readers say. The place
   named holds what was `litellm.tracing` before.
4. The old file had two commands, `modal cluster list` and
   `modal cluster shell`. The place named is a new class. The five cases
   did not say where the commands went, as Reader A noted. They are
   gone: no file of the command line of 1.6.0 has them, and nothing
   registers them.
5. The old file had one fixture, which gave the doctests a `LineString`.
   The new file was shown cut before its end. Both readers noted that,
   and for Reader B it left the case open. The rest of it was looked
   through since, and all of 2.1.0: the fixture is nowhere.

**So the mark is missed.** Five moves are wrong for both readers, and 2
of the 109 were allowed. The sixth is wrong for one and open for the
other, and cannot tell counts as wrong (44.16), which makes six. This
does not say how often the guess is wrong. The six were looked for
because they looked wrong, and of the other moves with a name to read,
88 of the 109 and the two new ones, no reader has judged one.

### 48.2 The narrower rule

A place is found as before (43.3, 44.16): the old version declares one
object of the name and kind at module level, the new one declares one,
under the same top-level module and not at a private place. Beside it a
run now writes `moved_to_same_text`. It is True if the definition at the
new place is, word for word, the one that is gone, and is more than one
line of code. For a function or a class the text is from its first
decorator to its last line, for a module the whole file. The spaces at
the end of a line are no difference, nor is the indentation all lines
share, since a function can come to stand in a `try:`. Empty lines and
comments do not count as lines of code: a file with nothing but a
licence in it is the same in every folder. When the switch is on, the
loader sends a `moved_to` only with a True beside it.

**What it costs.** A definition that moved and was changed on its way is
not named any more, and neither is a constant of one line: 178 of the
299 names. Many of these places will be right. `running_statistics` of
more-itertools 11.0.2 moved together with three others that are named,
and is not named because one letter of its docstring was corrected. The
site says nothing there, as it does today. A wrong place is worse than
none, as the API side put it on 27 Dec.

### 48.3 The check of the narrower rule: what is read, and the mark

Written on 30 Dec, before anyone has read for it, and agreed by both
sides on the same day. 44.16 has it that a changed rule is read on moves
that were not read for the one before, and the API side asked for the
same: a fresh sample, drawn at random, with the mark set before either
reader looks.

**When.** After the load of January, on the files of the catch-up's run.

**What is read.** Every move with a True in `moved_to_same_text`, by one
of its names, drawn at random. In the run of 48.5 that would be 26
names, for 121 in 26 moves of 13 packages. A sample of the names alone
would be mostly one move of numba, which has 76 of them. None of the six
moves of 48.1 is among the 26. The 29 shortest texts, of two to four
lines, were looked at while the rule was made, but not by the readers.

**The draw** is made once, with the seed 20261230:

    import random
    import pandas as pd
    rows = pd.read_csv("changes.csv", dtype=str, keep_default_na=False)
    rows = rows[(rows.kind == "OBJECT_REMOVED")
                & (rows.moved_to_same_text == "True")]
    moves = {}
    for r in rows.itertuples():
        moves.setdefault(
            (r.package, r.version_from, r.version_to,
             r.symbol.rpartition(".")[0], r.moved_to.rpartition(".")[0]),
            []).append(r.symbol)
    draw = random.Random(20261230)
    drawn = [draw.choice(sorted(names))
             for _, names in sorted(moves.items())]

**Who reads what.** In the order of `drawn`, Reader A reads the first,
the third, the fifth and so on, and Reader B the second, the fourth, the
sixth and so on.

**How.** For each name both definitions are shown whole, with their
files and what stands around them. Nothing is cut this time. What counts
as right is said in 44.16: a reader who is sent there finds the thing he
was looking for. The answer is right, wrong or cannot tell, and cannot
tell counts as wrong.

**The mark.** None may be wrong. If one is, the switch stays off.

**What it can say.** Of the places in the table every move will have
been read, by one name. Of those that later nights bring it says less:
with none wrong of 26, up to 11 in 100 could still be (at 95%).

**After it.** The switch is a pull request of its own. Then the files of
the catch-up are loaded once more, and its rows get their places. No
release has to be analysed again, as long as the run's files are kept.

### 48.4 Files from before, and what the API needs

`changes.csv` has one column more, at its end. So a folder that was
begun without it is not carried on (the header is compared, as with
every column that was added). A run that was made and finished before
can still be checked and loaded: it says of no place that the text is
the same. The catch-up therefore does not have to wait for this part.
But a release that was analysed without the column can get its place
only when it is analysed again, so it is better to have this part in
before.

There is no migration, and the API already has the sentence for it. The
line on `moved_to` in `docs/api-contract.md`, which says that the key is
not loaded yet, stays true.

### 48.5 On real packages, and on a real PostgreSQL

**The run.** The 39 packages for which the newest full run names a place
were run again on 30 Dec with this code. The other 461 have no place in
any row, so their cells in the new column are empty, and they were not
run again. Nine releases had come out since. 5,812 pairs of releases are
in both runs. Their 56,805 rows and 9,301 parameter lists are the same
but for the new column and one count: `prior_breaks_in_module` goes by
the releases before a pair, and in graphql-core one of the new ones has
come in between.

| | names | moves | releases | packages |
|---|---|---|---|---|
| a place is named (`moved_to`) | 299 | 100 | 61 | 39 |
| the text there is the same (`moved_to_same_text`) | 121 | 26 | 19 | 13 |

None of the six moves of 48.1 has a True. The differ's answer for the
295 names outside the 44 packages was held against the script of 48.1,
which reads the files with Python's own parser: 292 agree. The other
three are names of more-itertools, which has a stub file beside the
code, so that the script found each defined twice and left it to be
read. Both files say the same at the new place, and the True is right.
After this run the code was given one more guard: a place that cannot be
looked up gives False, so that a hint never costs the comparison of a
whole release. 13 of the packages were run again with it, and came out
the same.

**The table.** A PostgreSQL 16 that held the catch-up and a real night
on top of it was loaded once more, as the load role that may only add
and update. The files were those of the catch-up, with the new column
from the run above. With the switch as it is, nothing changed in any
table. With the switch on, in a copy of the code, 121 rows got a
`moved_to`, all of them on `OBJECT_REMOVED`, and nothing else changed in
any table. Loading them again changed nothing, and
`check_table.py --no-run` passed against the data file of that night.
Then the API was asked for the 19 releases, with its limit of 100 rows
lifted for this: its sentence names the place for all 121, and it names
none for the six moves of 48.1. So the places can be added after nights
have been loaded.

### 48.6 The usage scan: a folder shared below the top one

The API side asked in its review of #57 whether packages also share a
folder one level down, `google/cloud/` or `dbt/adapters/`, and whether
their use of each other is missed there. Since 46.2 a package's top
folder was asked whether others may put modules into it, and only that.

The installed files of the 1,500 packages were looked through on 30 Dec,
three folders deep. Ten packages have an `__init__.py` below the top one
that says others may add to it. `google/cloud/` is not one of them: 30
packages have modules in it and none an `__init__.py`, so it is nobody's
own, and their use of each other was counted. `dbt/adapters/` is one,
but dbt-adapters is alone in it among the 1,500. Two are really shared
there: `dbt/include/` by dbt-core and dbt-adapters, `opencensus/common/`
by opencensus and opencensus-context.

So it does happen, and every `__init__.py` is asked now, at any depth.
The nearest folder decides whose a name is: `azure.eventhub` is
azure-eventhub's own, and `azure.eventhub.extensions` inside it is open
to others. What a file says is read in the archive, which is here
already. Only where the archive lacks the file, or has it in another
size, is it read from the wheel on PyPI.

The scan of the 1,500 was made again, in 8 minutes as before. Seven uses
came in that had been taken for a package's own: six of azure-eventhub,
which uses the packages that add a checkpoint store to it, and one of
dbt-core, of a name of dbt-adapters. None went. No row of the run has
another count by it.

**What is still not seen.** A folder can be shared without a word.
`azure/monitor/opentelemetry/` has an ordinary `__init__.py` of
azure-monitor-opentelemetry, and the exporter has its modules inside.
The 26 names of the exporter that it uses are taken for its own, and so
is one that azure-core uses of azure-core-tracing-opentelemetry. No row
is touched today: the two packages that are used are not among the 500.
They are number 767 and 990 of the list, so this has to be settled
before the packages after the first 500 are scanned. It takes each
package's files held against all the others'.

### 48.7 A sha256 for the counts

`usage.json` has the sha256 of `usage.csv` now, written when the scan
ends. The loader refuses counts that are not that file. A file that was
cut off on its way has fewer names, and every name it lacks would have
been set to 0 as one that nobody uses (46.3). A scan from before, which
does not say it, is refused as well. So is a run's folder with counts
and no `usage.json`: those were loaded, and an older scan's counts
stayed beside them. `next_bundle.py` asks for the same file before it
makes a data file from the counts.

### 48.8 The tests

`scripts/test_ingest_fields.py` has 65 checks now, 139 are in
`scripts/test_db_loader.py` and 28 in `scripts/test_usage_scan.py`. A
small package with thirteen names that went elsewhere, each in another
way, goes through the real differ: for five the text is the same. The
expected values were written down before the code ran on them. One was
wrong, about griffe and not about the rule: it does not read a folder
without an `__init__.py` below a package, so nothing of such a folder
can be missing. That case now has an empty `__init__.py`. The loader's
side is tested with the switch as it is, and with the switch on. For the
scan three packages were added to the small PyPI of its test: two that
share a folder below a shared one, and one with a folder of its own that
is open to others.

43 conditions were broken one at a time. Two breaks went unnoticed at
first, empty lines counted as code and a long `__init__.py` asked like a
short one. A case was added for each, and all 43 are noticed.

### 48.9 The checks on the first machine (30 Dec)

The nine test scripts were run once each on the first machine on
30 Dec, in the foreground, from the repository root, at 1f6547a, the
second commit of this branch, each with `PYTHONDONTWRITEBYTECODE=1
.venv/bin/python -B` and the script's name. The last ended at 23:19 IST
by that machine's clock.

- scripts/test_ingest_fields.py: 65 checks of 65 in 1.7 seconds.
- scripts/test_db_loader.py: 139 checks of 139 in 2.0 seconds.
- scripts/test_usage_scan.py: 28 checks of 28 in 2.0 seconds.
- scripts/test_ingest_held.py: 156 checks of 156 in 40.9 seconds.
- scripts/test_ingest_run.py: 106 checks of 106 in 64.5 seconds.
- scripts/test_ingest_wheel.py: 83 checks of 83 in 3.3 seconds.
- scripts/test_check_run.py: 59 checks of 59 in 10.5 seconds.
- scripts/test_check_table.py: 49 checks of 49 in 2.8 seconds.
- scripts/test_next_bundle.py: 51 checks of 51 in 3.5 seconds.

macOS 27.3.1, Python 3.12.16 in .venv, griffe 2.3.0, pandas 3.0.5. No
database was used, and no ingest was run on that machine.

## 49. The check of the table and the load read a tenth of what they did (30 Dec)

Neon's free plan stops a project for the rest of the month when it has
sent 5 GB (47.3). A night of 500 packages was 72 MB, 2.2 GB a month: the
check of the table, twice, which read every row, and the load, which
read the id of every row back. With 1,000 packages it would have been
over 4 GB. Now a night is 5.6 MB. What the check answers and what the
load writes is the same as before, and 49.3 says how that was tried.

### 49.1 The check: one line for every release

`check_table.py` holds the table to the data file, row for row. For all
but a few releases the answer is that the rows are the same, and for
that they need not travel. The database now sends one line for every
release with rows: how many there are, and a sha256 over eleven values
of each: the symbol, the kind, the parameter, the message (long values
shortened, 47.2), `is_private`, the module depth, `inherited_by`, the
export paths, the score, and the two usage counts. These are all that
the check holds the two to. The same is made from the data file. Each
value has its length before it, so that two different rows cannot give
one text, and the rows go in the order of their characters' numbers,
which every database can be asked for.

Where the two sums are the same, the table has the file's rows and no
other. A release is read whole, and judged by its rows as before,

- when the sums differ,
- when the run sends it, for the second part of the check,
- when its verdict is taken back (section 45).

So a sum decides only what need not be looked at. Where the SQL and the
script did not agree on some value, the release would be read, and the
answer would be the old one. A few are read each time: 12 releases,
4,311 rows, whose export paths the table does not have, because their
old rows were kept (47.1). The usage counts are asked only for the names
in the rows that are read. Everything is now read in one state of the
table, since there are two questions where one was.

### 49.2 The load: only the ids it needs

The loader needs the ids of the rows it has written, for their scores.
It read those of the whole table back, on every night. Now it asks for
the releases it has rows or scores for.

### 49.3 The same answers

On a PostgreSQL 16 with the catch-up and a real night, as the load role,
with a relay that counts what the database sends:

| | before | now |
|---|---|---|
| `check_table.py`, a night, before its load | 31.5 MB | 2.5 MB |
| the load of the night, 160 changes | 9.1 MB | 0.7 MB |
| `check_table.py --no-run`, after it | 31.5 MB | 2.4 MB |

The old check and the new one were run on the same table, as it is and
with one thing damaged at a time: a message, the end of a long value, a
column, a score, a missing row, a row too many, a usage count, the count
of an export path, a verdict, a date, and so on, 19 in all. The exit
code and `check_table.json` were the same each time, but for the three
new numbers that say how much was read. The night was loaded with the
old loader and with the new one, from the same start: the five tables
were the same after both, and so was what is printed.

The catch-up's own check still reads what it did, since that run sends
nearly every release.

### 49.4 The tests

`scripts/test_check_table.py` has 60 checks now. Every judgement in it
is made twice, with all rows read and with what is read now, and the two
have to be one. Its database is a stand-in, which cannot test SQL. So
all its tables, 121, can also be put into a real PostgreSQL, as
temporary tables, and read there. That is done when
`CHECK_TABLE_TEST_DATABASE` names one on the same machine, and is said
to be left out when not. It was done here with two: one that sorts by
the characters' numbers and one that sorts as a dictionary does.
`scripts/test_db_loader.py` has 142 checks.

44 conditions were broken one at a time, nine of them in the SQL, which
only the real PostgreSQL can notice. Eight went unnoticed at first,
because the test's table had one row for each release. A release with
six rows was added, in another order than the file's and with a long
value and two export paths, and three smaller cases. Now all are
noticed.

### 49.5 The checks on the first machine (30 Dec)

The five test scripts were run once each on the first machine on
30 Dec, in the foreground, from the repository root, at ebc861e, the
second commit of this branch, each with `PYTHONDONTWRITEBYTECODE=1
.venv/bin/python -B` and the script's name. The last ended at 23:28 IST
by that machine's clock.

- scripts/test_check_table.py: 60 checks of 60 in 3.1 seconds.
- scripts/test_db_loader.py: 142 checks of 142 in 1.9 seconds.
- scripts/test_check_run.py: 59 checks of 59 in 11.1 seconds.
- scripts/test_next_bundle.py: 51 checks of 51 in 3.7 seconds.
- scripts/test_ingest_fields.py: 65 checks of 65 in 1.4 seconds.

macOS 27.3.1, Python 3.12.16 in .venv, griffe 2.3.0, pandas 3.0.5. No
database was used, and no ingest was run on that machine.

## 50. The sealed releases: the figures, the code, and what is said for each outcome, written before they are opened (31 Dec)

The releases from 28 July 2026 on have been held back since September
(22). They are opened once, on 14 or 15 January 2027, for the write-up
of the results. Both sides agreed on 30 December how: which figures are
computed, and with which code, is written down first; the API side
approves it; then the set is opened; and nothing in the ranking is
changed afterwards. This section is what is written down.

### 50.1 The set

| | |
|---|---|
| rule | an upgrade belongs to it when its newer version came out on or after 28 July 2026 (`ml/holdout.py`) |
| size | 4,873 rows in 191 upgrades of 91 packages, released 28 July to 19 September 2026 |
| fingerprint of the upgrades | 9b524ece19cf (33.3) |
| label | `label_alias`: at least one of the scanned packages uses the name, by any of its import paths |
| rows with the label | 263, a share of 0.054 |
| upgrades that count for precision@10 | 19: more than 10 rows, and at least one of them used |
| upgrades that count for nDCG@20 | 13: more than 20 rows, and at least one of them used |

On 26 September 351 upgrades were sealed. 160 of them had nothing in
them but a version string, and went when such rows were taken out
(33.2). The script will say so. The counts of used rows and of upgrades
are those of October (33.2, 33.3). For this section three things were
counted on the published data file, which has these rows too (4,872, as
two of them share a key): the packages and the dates, from names and
dates alone, and the gaps in the labels (50.4). Nothing in the set was
ranked or scored.

### 50.2 The code

On the first machine, where the files are, from the repository root, at
a commit of main:

    .venv/bin/python ml/model/final_eval.py --unseal --label label_alias

Everything else keeps its default: the LambdaRank model on 17 features,
taught with used and not used, its setting and its number of trees
chosen by cross-validation on the older releases. The script fits it on
the 16,580 rows released before the set, scores the set once, and writes
a line to `data/holdout_ledger.csv` before it shows a figure.

These eight files make the figures, and no other code of the repository:

| file | id in git today |
|---|---|
| ml/contract.py | 42e54c4 |
| ml/features/build.py | 6e50ffa |
| ml/holdout.py | d690d9c |
| ml/model/baselines.py | 9e6bfc9 |
| ml/model/final_eval.py | 1b0ee70 |
| ml/model/metrics.py | 4157058 |
| ml/model/ship.py | e9b3857 |
| ml/model/train.py | 6786db5 |

None of them is changed before the opening. If one has to be, this
section is corrected first and approved again. Path length, the rule
that ships, has nothing fitted in it. The model and the logistic
regression are fitted again on the day, so their figures depend on the
versions of the libraries too, and these stay as they are until then. On
the day, before the command, the ids are compared with this table, and
the data files and the versions with 50.8.

### 50.3 The figures, in this order

1. **Path length, the rule that ships**: PR-AUC; its lift over
   popularity, which is its PR-AUC divided by popularity's;
   precision@10; nDCG@20. Each with a 95% interval.
2. **What it is held against**: the share of used rows (the floor),
   popularity with its interval, the kind of change, the version number,
   no order at all, and the logistic regression. PR-AUC only.
3. **The model, which was tried**: the same four figures with their
   intervals, its lift over path length with its interval, and nDCG@20
   once more with a higher gain for names that more packages use.

**The main figure is path length's lift over popularity.**

Every figure is the average over all orders of tied scores (36.3). An
interval is the middle 95% of 2,000 draws of the 191 upgrades: whole
upgrades are drawn, with replacement, and nothing is fitted again. The
script also prints the PR-AUC of path length and of the model as
multiples of the floor, and whether the model is above the version
number. No other figure is computed from the set, none for a part of it,
and none with another label. Accuracy is not reported.

### 50.4 The gaps in the labels, counted exactly (31 Dec)

46.7 named three reasons for which the labels of the frozen data miss
users, 78 rows, and said "up to", because a package can have begun to
use a name since September. This was now looked at row by row. The scan
of December (46) says which packages use a name today. Those of them
that were on September's list of 1,500 were read again, in the version
they had on 3 September: 89 packages. With 6 September in its place the
counts are the same.

| rows without a count that have a user in December | older releases | sealed releases |
|---|---|---|
| all of them | 168 | 58 |
| no user in September | 37 | 50 |
| the user was not on September's list | 7 | 5 |
| cannot be said: the user had no source archive then | 1 | 0 |
| **had a user in September, and the scan missed it** | **123** | **3** |

| why the scan missed it | older releases | sealed releases |
|---|---|---|
| one too deep file lost the user's whole package (46.1) | 50 | 0 |
| the user's package was lost for another reason | 44 | 0 |
| the name of the module was not followed (45.8) | 22 | 0 |
| the two packages share a top folder (46.1) | 7 | 3 |

No row is left without a reason. 43 of the 44 are parameters of four
methods in pandas 3.0.0: `DataFrame.to_html`, `to_string` and `to_dict`,
and `Series.to_dict`. pyspark 4.2.0 names all four, in
`pyspark/pandas/frame.py` and `series.py`, and it is on the first
machine's list of the 92 packages that September's scan lost.

605 rows of the older releases have the label, so with the 123 it would
be 728: one used row in six is missing there. Counted by names and not
by rows, it is 73 beside 450. In the sealed set it is 3 beside 263,
about one in ninety. For the sealed rows only labels were counted, which
`ml/holdout.py` allows. A user that was there in September and is gone
in December is not found in this way.

**What this does to the older figures.** Path length's lift over
popularity was computed again at the thirteen dates of 36.4, from the
published data file and for the older releases only, with the labels as
they are and with the 123 rows counted as used:

| path length against popularity, older releases | labels as they are | with the 123 |
|---|---|---|
| lift at the thirteen dates | 2.53x to 4.82x | 2.42x to 4.19x |
| its median | 4.05x | 3.58x |
| dates at which the rule is ahead | 13 of 13 | 13 of 13 |
| dates at which the whole 95% interval is above 1 | 13 of 13 | 13 of 13 |
| lift at the single split of 5 April | 2.56x | 2.46x |

The first column repeats 36.4 to the digit. **So the range that the
README gives is too high**, mostly because of pandas 3.0.0, and the rule
is ahead at every date all the same. The README, docs/design.md and the
website's sentence get the second column before the set is opened, so
that the correction does not depend on the result. The model was not
measured again: its features are only in the frozen files.

The frozen files stay as they are (45.9), the sealed ones too, and the
final figures are computed with the labels as they are. The sealed
releases have hardly any of the gaps, so their figure is held against
the second column. The model is fitted on the older labels with their
gaps, and path length is not fitted at all. This is said wherever the
two are compared.

### 50.5 What is said for each outcome

**The main figure.** On the older releases path length's lift over
popularity was 2.42x to 4.19x at thirteen cut dates, with a median of
3.58x (50.4).

| the 95% interval of the lift on the sealed releases | what the write-up and the README say |
|---|---|
| all of it above 1 | The rule ranks better than popularity on releases that no decision since September had seen. |
| 1 inside it | The sealed releases do not settle whether the rule ranks better than popularity. The figure is given with its interval, beside the older ones. |
| all of it below 1 | Popularity ranks better on the sealed releases. This is said first, before the older figures. |

If the lift is below 2.42x or above 4.19x, they also say that it lies
outside what the older releases gave, and on which side.

**The model against path length.** On the older releases, at the single
split of 5 April, the model's PR-AUC was 1.09x path length's, with an
interval from 0.78x to 1.74x (36.4). If 1 is inside the interval again,
the write-up says the same as then: the model is not shown to be better.
If all of it is above 1, it says that the model ranked better here, and
that this is a reason for a new comparison on newer releases and not for
shipping the model after one look. If all of it is below 1, it says that
the rule ranked better.

**precision@10 and nDCG@20** are given with their number of upgrades, 19
and 13. That is few, and no claim rests on them alone.

**PR-AUC by itself is not compared with that of the older releases.** It
grows with the share of used rows, which is 0.054 here and was 0.079 at
the single split. The lift is what is compared.

**The intervals.** The 191 upgrades come from 91 packages. Upgrades of
the same package are not fully independent, so an interval drawn from
whole upgrades may be a little too narrow. The write-up says so in one
sentence. The method stays as it is written in 50.3.

### 50.6 What else is known before the opening

- **The set was not unseen from the start.** The features, the stopping
  rule and the shortlist of labels were chosen before 26 September, when
  these rows still lay in ordinary test halves. That path length ships
  was decided in October, on the older releases alone (36.2). So the
  write-up says "untouched by every decision since the freeze" and not
  "never seen", as `ml/holdout.py` asks.
- **114 of the 263 used rows come from one week**, 28 July to 3 August
  (22.2). PR-AUC leans on that week. precision@10 and nDCG@20 lean on it
  much less, because every upgrade counts once there.
- **In that week popularity did unusually well.** Its scores were seen
  once after the freeze, in a run with the model, the label and the
  version strings of that time (22.4). The lift over popularity was
  0.36x to 0.49x lower with that week than without it. So a lift below
  that of the older releases would have one reason that is known today.
  It is named as a possible reason and is not used to correct the
  figure.
- **The published data file has these rows.** Since 20 October it holds
  them with their counts and with path length's scores, because the site
  and the tool need them. So the main figure could be computed from a
  public file. The pipeline side has not done that. The API side does
  not recall doing it, and found no trace of it in its commits and in
  the working sessions it still has, but cannot rule it out. That path
  length ships was decided in October on the older releases alone, and
  the figures and the code were fixed here before the opening.
- **39 rows of the set are known to be wrong.** They are 39 of the 116
  rows of 45.9, of packages that were compared by a folder that is not
  the package. None of them has a user, so they count as unused. They
  stay in, as agreed on 29 December.

### 50.7 After the opening

- What the script prints goes into this notebook as it is, all of it,
  whatever it says. The README and docs/design.md get the main figure
  with its interval, and lose the word "unseen" for these releases. The
  website's sentence on the ranking is changed too if it no longer
  holds.
- Nothing in the ranking changes because of the result. The next version
  ships path length in any case. A later change of the ranking needs
  releases newer than these for its own last test.
- If the script stops with an error before it shows a figure, the error
  is mended and the script runs once more. If the ledger has a line by
  then, that takes `--again` with the reason, and both lines stay.
- Any later look, for whatever reason, is made with `--again` too, and
  is called a second look wherever it is quoted.

### 50.8 The rehearsal on the first machine (31 Dec)

`scripts/test_holdout.py` was run once on the first machine on 31 Dec,
in the foreground, from the repository root, at 8219b69, the first
commit of this branch, with `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python
-B`. It makes up data in a temporary folder and runs the final
evaluation on it from start to end: 55 checks of 55 in
228 seconds. It ended at 13:18 IST by that machine's clock.

macOS 27.3.1, Python 3.12.16 in .venv, pandas 3.0.5,
numpy 2.5.2, scikit-learn 1.9.0, LightGBM 4.7.0. In
October the model was measured with Python 3.12.14, pandas 3.0.5, numpy
2.5.2, scikit-learn 1.9.0 and LightGBM 4.7.0 (36.2).

The frozen files on that machine, before the opening:

| file | rows | sha256 |
|---|---|---|
| data/features.csv | 16,580 | `93c5272deb99e588600cdd8ae1f95f059c7cad61e7bd367fa6a0fa58ec1856de` |
| data/holdout.csv | 4,873 | `1ad37be66547f368bcba4c9109818f7d8e84ea0921e3cb99f90bee00b8559491` |
| data/holdout_manifest.csv | 351 | `7f04e8120588e213ea274a952207a4632dc2942d11c21f7369d22e754d8b025b` |

The upgrades in data/holdout.csv have the fingerprint 9b524ece19cf, as
in 50.1. Only the columns with the names were read for it. features.csv
is the file of 36.2, on which the figures of the older releases were
measured. There is no `data/holdout_ledger.csv`: the set has not been
opened. A copy of the frozen files is kept in a second place, and these
sums tell whether it is the same.

### 50.9 What the review changed (31 Dec)

The API side read this section on 31 Dec, as it stood at 60e6e9d, and
agreed with all of it except one sentence. Two things were changed
before its approval, and nothing else.

- **50.6, the point on the published data file.** It ended: "The
  pipeline side has not done that, and the API side says the same for
  itself by approving this section." The API side cannot say that with
  certainty. The point now says what each side can say, in the words
  that the API side proposed.
- **50.5, the intervals.** The paragraph on the 91 packages was added.
  The API side suggested it for the write-up. It is written down here,
  so that it is fixed before the opening like the rest.

### 50.10 The README and the design document carry the corrected range (2 Jan)

50.4 says that the README, docs/design.md and the website's sentence get
the second column of its table before the set is opened. The website's
sentence has it since 2 Jan ("by 2.42x to 4.19x"). With this entry the
other two have it as well: the README's table of results and the list
of results in docs/design.md say 2.42x to 4.19x, median 3.58x, at 13 of
13 dates. Both name the figures that stood there before, 2.53x to 4.82x
and 4.05x, and say what the difference is: the 123 rows of 50.4. The
README has them under its limitations.

Nothing was measured for this entry. Every figure in it is one of 50.4.
The sealed releases are not opened.

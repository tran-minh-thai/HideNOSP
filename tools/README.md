# tools/

Supporting tools, not part of the algorithm.

| File | Purpose |
|---|---|
| `run.py` | **Runs a scenario stamped with the code version.** Use it for every run whose numbers go into the paper |
| `fetch_datasets.py` | Downloads the public datasets and verifies them against `datasets/provenance.tsv` |
| `build_datasets.py` | Converts the event logs and the protein files to the SPMF input format |
| `check_results.py` | Re-checks the rules of the three result directories on the files actually on disk |
| `closure_rule.py` | The closure rule of S-plus a result file was written under (its `# closure` header line; no line: the earlier subsequence rule), and the selection of the files of one rule. Every tool that reads SC3, SC3LOST, SC3CERT, SC3OPT or SC6 files reads one rule only (`--closure`, default `necessary`, preregistration section 21); `--self-test` |
| `preregistered_analysis.py` | **Analysis of H2, H2-R, H3 and H4** exactly as `config/preregistration.md` locks them |
| `preregistered_analysis_test.py` | Pins the statistics to hand-computed values. Run it before trusting any table |
| `check_english.py` | Language check of the repository files; exit code 1 on a violation |
| `check_english_test.py` | Injects each kind of violation into a temporary repository and requires `check_english.py` to catch it |
| `compare_invariant.py` | Compare machine-invariant result files exactly: one pair, or (`--machine=<host> [--ref=<branch>]`) every file of one machine against the committed file of the same cell made on another host |
| `compare_invariant_test.py` | Builds files with one known property each and requires `compare_invariant.py` to report it (18 checks) |
| `sc3_commands.py` | **Generates the missing SC3 commands** from the two locked group tables (main group), skipping cells that already have a result file; `--self-test` injects faults into the cell-matching rule |
| `campaign.py` | Runs every batch of the paper on one measuring machine cell by cell, resumes after a stop, commits and pushes each cell; lock generations (`--generation=2` for the batches of preregistration section 19, `--generation=3` for the `g3-` batches of section 21); `--self-test` |
| `seq_minimum.py` | The five-pattern cells of SC4Z again for CUT-HIDE with the per-sequence minimum (preregistration section 35): `plan` lists the cells, `run` runs those without a file (`--machine`, `--workers`), `check` compares the new rows with the official files instance by instance (earlier rule reproduced, never more masks than it, at most the masks of every other method where every sequence is proven); `timed` compares the timed files of the same cells (generation 13, preregistration section 36) with the count files, method and set by set, in masks and Lost; `limits plan|run|report` runs the cells with fewer than 99.9 % of their sequences proven at 20,000 and 2,000,000 nodes and reports the three limits side by side; `--self-test` |
| `lower_bound_table.py` | Joins the SC3LB bounds to the SC3 rows of one machine (`--machine`, `--bound-machine`, `--dir`) and reports \|R\| against the bound per scope and size |
| `reduced_optimum_table.py` | SC3OPT: bound, optimum, refinement and greedy on small instances, for one machine (`--machine`) |
| `pareto_table.py` | The exact Pareto fronts (descriptive batch, not reported in the paper), each paired with the method-batch file of its cell and machine (`--machine`) |
| `lost_optimum_table.py` | SC3LOST (preregistration section 19.2): each method against the exact Lost optimum on small instances, with implementation checks |
| `compare_sc3lost_selector.py` | SC3LOST rows of a run before and a run after the empty-band selector of CUT-HIDE (preregistration section 19.2): every row equal except the refused CUT-HIDE rows, which must now reach the minimum mask count and the optimum Lost |
| `cert_table.py` | SC3CERT (preregistration section 20.2): certified lower bound on the optimum Lost, on the full data (joined with SC3) and on the small instances (joined with SC3LOST), with implementation checks; `--small-machine=NAME` takes the small rows from a rerun with `--parts=small` |
| `compare_sc3cert_selector.py` | small-instance rows of SC3CERT before and after the empty-band selector of CUT-HIDE (same correction): every row equal except the refused rows, which must now have Lost = B = 0 on an instance SC3LOST refused for the same reason |
| `timing_table.py` | Running times of batch g10-steps (SC6STEPS; preregistration sections 24.5, 28 and 34): median time per method, mining time of F_sigma(D) on its own line, share of each step of CUT-HIDE, peak heap; checks \|R\| and Lost against SC3 |
| `dataset_sensitivity.py` | Sensitivity analysis fixed after the main comparison: H2, H2-R, H4b and H4b-R with the dataset as the unit (median Lost_rel difference per dataset over equal-count instances, one-sided exact sign test against DELTA_L, Holm over each family); prints the smallest attainable p-value; `--self-test` |
| `levels_table.py` | Descriptive levels of Lost_rel (box statistics), distortion rate and SupDist at the solution each method returns, on the instances of the pairs tables where CUT-HIDE, the four baselines and the two stopping rivals all have a row; by scope and number of sensitive patterns; `--self-test` |
| `threshold_sensitivity.py` | Verdicts of the main comparison when one threshold moves over the grid of preregistration section 43 (repetition groups, mask ratios, margins), from the stored files only; checks first that the values in use rebuild the locked groups and tables; writes `results-invariant/threshold-sensitivity/`; `--self-test` |
| `paper_numbers.py` | Every number and table row the manuscript quotes (`--closure`, default `necessary`), read back by running the table tools on the result files, plus the counts no tool prints; writes `results-invariant/paper_numbers.json` and `results/paper_numbers_timing.json`, each value with its source; exit 1 on any unread line or disagreement; `--self-test` |

`check_results.py` checks the same rule that `hidenosp.io.ResultSink` enforces when it opens a file,
but on disk: a file moved or edited by hand, or produced by an old version of the code, is still
caught.

```bash
python tools/check_results.py
```

It exits with code 1 when there is a problem, so it can be used as a pre-commit hook.

## Why every run goes through `run.py`

`RunId` reads the environment variable `HIDENOSP_REVISION` and stamps it into the result file name.
Without it every file carries the stamp `unversioned` and cannot be traced back to the commit that
produced it, so every reported number comes from a run started through `run.py`.

The script does three things in order: it recompiles (so that the `.class` files certainly match the
source whose sha is being stamped), checks that the working tree is clean (a sha identifies the code
that ran only when no change is pending), and only then sets the variable and calls `Runner`.

## `preregistered_analysis.py`

```bash
python tools/preregistered_analysis.py --sc3 results-invariant --sc2 results-invariant --out results-invariant/h2_h3_analysis.txt
```

The script does **not** choose the test, the thresholds or the pairing. All of these were locked in
`config/preregistration.md` before SC3 ran; here they are only read back and carried out. The
constants sit together in the class `LOCKED`, each noting the section of the preregistration it
comes from, so that they can be checked by eye.

It checks three things itself and **stops with exit code 1** when one fails: an SC3 file lacks
columns (it was produced by an old version of the code), the configuration groups recomputed from
SC2 differ from the table locked in section 3 of the preregistration, or the share of excluded instances exceeds 10%.

Next to H2 it prints the table of pairs (|R|, Lost) that section 5 of the preregistration specifies
for the instances where a baseline uses more masks — descriptive, not tested. H3 groups by
`method_key`, not by the display name.

Exit code 0 does **not** mean that H2 is supported. It only means that the analysis ran.

Run `python tools/preregistered_analysis_test.py` first. Its tests pin Pratt, rank-biserial, Holm
and Hodges–Lehmann to hand-computed values, including an enumeration of all 2⁸ outcomes that
catches the error of scipy's `method="exact"` under Pratt.

## `check_english.py`

```bash
python tools/check_english.py
python tools/check_english_test.py
```

Checks that every code file (comments, printed strings, names, file names) is written in English and
carries no section or theorem number of the paper. The test injects each kind of violation into a
temporary repository and requires the check to catch it.

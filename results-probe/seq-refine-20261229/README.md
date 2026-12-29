# Probe: a per-sequence refinement of CUT-HIDE under HIDE-SEQ with several sensitive patterns

Feasibility probe on the development machine, 2026-12-29. Counts of masks and of lost patterns do not depend on the
machine; no time measured here is a result.

## Question

In the comparison with FPH, DBPH and SSPH (HIDE-SEQ, r = 1, files `results-invariant/SC4Z_*`), with five sensitive
patterns DBPH uses fewer masks than CUT-HIDE on 157 of 257 distinct-item instances and on 320 of 385 repeated-item
instances of the main datasets (median ratio 0.999 and 0.994, smallest 0.888 and 0.807). Under HIDE-SEQ the greedy rule of
CUT-HIDE has no refinement step; under HIDE-DB the refinement (one-pattern components replaced by their exact solution,
then masks removed in reverse order of choice while every pattern stays hidden) lowered the sets on which HHA uses fewer
masks from 15 to 0. Does the same refinement, applied inside each sequence, remove the deficit against DBPH?

## Hypothesis, written before the run

With the per-sequence refinement, DBPH uses fewer masks than CUT-HIDE on at most 5% of the five-pattern instances in
each scope. Expected side effect: Lost does not rise on the instances where only the reverse delete acted.

## Decision this probe takes

- Hypothesis met: propose to the author to make the refinement part of CUT-HIDE under HIDE-SEQ and to rerun the
  HIDE-SEQ comparisons with it.
- Not met: keep the algorithm, and use the per-sequence diagnostic of this folder to name the lever (which sequences
  DBPH wins, and how far both are from the largest single-pattern minimum of the sequence).

## What is run

`SC4Z` on the 34 five-pattern cells of the main datasets (the cells of batch `g9-seq1-s5`), methods
`cut-hide,cut-hide-refine`, same options otherwise. The rows of `dbph` are read from the official files. Check before any
comparison: the `cut-hide` row of the probe equals the official `cut-hide` row (masks and Lost) on every instance.

The code change is `seq_refine.patch` against the commit named in the file names; the working tree was not committed.

## Diagnostic 2: the minimum per sequence by branch and bound (written before the run)

Diagnostic 1 (folder `diagnostic/`, five cells, five orders of the greedy rule) showed that the refinement removes few
masks and that the order of the greedy rule matters on three cells, while on msnbc and bpi2013 no order closes the gap:
there the greedy rule breaks ties towards the position of lowest weight and pays one more mask in short sequences.

Question: under HIDE-SEQ with r = 1 the sequences are independent and hiding means hitting every occurrence, so the
minimum number of masks of a sequence is a minimum hitting set over its occurrences. Is it cheap enough to compute it
per sequence, and what happens to Lost when, among the hitting sets of minimum size, the one of lowest total weight is
taken?

Method (diagnostic code only, scratch copy): per sequence, branch and bound over the occurrences of the sensitive
patterns, objective (number of masks, sum of the position weights before any mask) in lexicographic order, lower bound
by a greedy packing of disjoint occurrences, start from the solution of the occurrence-count order, at most 200,000
nodes per sequence; a sequence that reaches the limit keeps the best solution found and is counted as not proven.

Hypothesis: on each of the five diagnostic cells at least 99% of the sequences are proven within the node limit, and
the run of a cell takes less than ten times the run of the greedy rule. Where every sequence of a set is proven, the
number of masks is at most that of DBPH by construction, so that count is not a finding; the findings are the share
proven, the time, and Lost against the greedy rule and against DBPH.

## Results (probe, development machine; no time below is a result)

Commands: `python3 results-probe/seq-refine-20261229/run_probe.py --jobs=4`, then `analyse.py` (output in
`analysis_main.txt`). Three cells of the first pass stopped at start because two runs claimed the same result file name;
the runner now staggers the starts, and the second pass ran them (`run_main_first_pass.out`, `run_main.out`). 34 of 34
cells finished. The 14 cells of the added datasets were not run: the question was answered on the main datasets.

Check: the `cut-hide` row of the probe equals the official row (masks and Lost) on 642 of 642 instances.

| scope | instances | DBPH fewer masks than the greedy rule | DBPH fewer masks than the refined rule | share |
|---|---|---|---|---|
| distinct | 257 | 157 | 139 | 54.1% |
| repeated | 385 | 320 | 263 | 68.3% |

**The hypothesis (at most 5% in each scope) is refuted.** The refinement removes a median share of 0.0002 (distinct) and
0.0053 (repeated) of the masks, at most 0.0799. Lost rises on 0 of 257 distinct-item and on 9 of 385 repeated-item
instances (the replacement step), falls on 24 and 112.

### Diagnostic 1: five cells, five orders of the greedy rule (`diagnostic/report.txt`)

Sets on which the method uses at most as many masks as DBPH:

| cell | sets | greedy | refined | refined, occurrence count first | best order per sequence |
|---|---|---|---|---|---|
| sepsis, [0,3], sigma 300, repeated | 20 | 0 | 1 | 16 | 20 |
| dna, [0,3], sigma 2500, distinct | 3 | 0 | 0 | 3 | 3 |
| protein_sdb4, [0,3], sigma 900, distinct | 20 | 7 | 10 | 19 | 19 |
| msnbc, [0,1], sigma 2000, distinct | 20 | 11 | 11 | 11 | 11 |
| bpi2013, [0,1], sigma 1000, repeated | 20 | 3 | 4 | 8 | 11 |

The rule in use ranks a position by the fall of the sensitive supports divided by one plus its weight, so it pays masks
to keep patterns; ranking by the number of sensitive occurrences through the position first closes the gap on three
cells. On msnbc every order gives the same masks: the difference to DBPH comes from ties, which the rule breaks towards
the lowest weight (example: sequence `1 8 4 2 1 4 1 3 6` with the patterns (4,1) and (1,4), minimum 2, the rule uses 3).

### Diagnostic 2: the minimum per sequence by branch and bound (`diagnostic/report_branch_and_bound.txt`)

The solver equals a brute-force search on 3,000 random instances (`diagnostic/BruteForceCheck.java`; a bound weakened by
one is caught). On every sequence proven minimum the number of masks is at most that of every other method (checked on
the dumps).

| cell | sequences | proven minimum | masks: greedy / DBPH / branch and bound | Lost: greedy / DBPH / branch and bound | sets with masks <= DBPH |
|---|---|---|---|---|---|
| sepsis, [0,3], repeated | 11,210 | 99.41% | 25,794 / 24,089 / 23,620 | 3,230 / 3,931 / 3,096 | 20 of 20 |
| dna, [0,3], distinct | 1,494 | 100% | 27,380 / 25,801 / 25,052 | 147 / 152 / 138 | 3 of 3 |
| protein_sdb4, [0,3], distinct | 11,741 | 99.42% | 117,704 / 117,544 / 117,354 | 374 / 571 / 370 | 20 of 20 |
| msnbc, [0,1], distinct | 241,066 | 99.98% | 438,049 / 436,085 / 436,062 | 550 / 807 / 550 | 20 of 20 |
| bpi2013, [0,1], repeated | 81,558 | 99.96% | 146,196 / 145,432 / 143,201 | 600 / 632 / 593 | 20 of 20 |

Hypothesis of diagnostic 2: met on the five cells (at least 99% of the sequences proven; console time between 0.15 and
1.86 times that of the greedy rule, both under load).

Three harder cells, run afterwards against the official rows (`diagnostic/report_hard_cells.txt`):

| cell | sets compared | sequences | proven minimum | masks: greedy / DBPH / branch and bound | Lost: greedy / DBPH / branch and bound | sets with masks <= DBPH |
|---|---|---|---|---|---|---|
| dna, [0,10], sigma 2500, repeated | 20 of 20 | 9,960 | 93.81% | 163,925 / 157,902 / 147,834 | 5,676 / 5,534 / 5,436 | 20 of 20 |
| msnbc, [0,10], sigma 1000, repeated | 20 of 20 | 145,875 | 99.96% | 271,711 / 266,811 / 264,093 | 6,438 / 7,609 / 6,417 | 20 of 20 |
| protein_sdb1, [0,3], sigma 400, repeated | 20 of 20 | 9,395 | 97.87% | 50,622 / 50,416 / 50,274 | 1,442 / 1,871 / 1,459 | 20 of 20 |

On dna with the gap [0,10] the share proven falls with the support of the patterns: 371 of 498 sequences on set 16 (236 s where the greedy rule took 15 s) and 50 of 498 on set 18 (306 s against 55 s);
the solutions kept there still use fewer masks than DBPH.

Limits seen: (i) the bound is weak on protein_sdb1 (97.87% proven with 200,000 nodes per sequence, 99.43% with
5,000,000, for 7 masks fewer out of 50,274: the unproven sequences are already near their minimum); (ii) on the sets of
highest support of dna with the gap [0,10] the diagnostic code takes minutes per set where the greedy rule takes 15 to
60 s, so the time hypothesis of diagnostic 2 does not carry over to that cell; (iii) summed over a cell, Lost lies between 6.1% below and 1.2% above that of the greedy rule, and on dna with the
gap [0,10] it is above that of DBPH on 5 of 20 sets; (iv) the formulation as a hitting set of the occurrences holds for r = 1 only.

## Conclusion of the probe

The refinement alone is not worth adopting for the comparison with DBPH. The lever is the choice of positions inside a
sequence, and because the sequences are independent under HIDE-SEQ the minimum can be computed sequence by sequence;
with it CUT-HIDE used at most as many masks as DBPH on every set of the eight cells tried. This is a hypothesis for a
real implementation and a real run, not a result.


# Superseded: running times measured before the CUT-HIDE changes of generation 10

These files were measured on ADMIN-PC. They are kept for the record and read by no analysis tool: every reader takes
the result files at the top level of `results-invariant/` and `results/` only.

| scenario | files | batches |
|---|---|---|
| SC6 | 162 | sc6 (earlier closure rule), g4-sc6, g8-sc6 |
| SC6STEPS | 113 | g9-steps-s1 (54), g9-steps-s10 (27), g9-steps-new (28), g9-steps-seq1 (4 of 54; the run was stopped) |
| `sc6_timing_ADMIN-PC_20261108.txt` | 1 | the timing report written from the SC6 files |

**Why they are superseded.** After they were measured, CUT-HIDE was changed to do less work for the same output
(preregistration sections 27 and 28): the position weights are computed only in the sequences that hold a sensitive
pattern; the adaptive weight reads the weights of its first iteration off the vital positions it indexes anyway; and
the band and watched patterns that cannot put weight on a position a mask may take are left out of the index (those
sharing no item with a sensitive pattern, and, in each sequence, those that do not occur there, found over a trie of
prefixes). The masks, their positions and Lost are unchanged, checked by `WeightRestrictionTest` and `BandFilterTest`
and on real cells by `tools/compare_invariant.py`; the running times of CUT-HIDE are not, so these files no longer
describe the code that will be published.

**What stays valid.** Every count in these files (mask_count, lost, and the counts of SC6) is unchanged by the code
change; `tools/compare_step_counts.py` checks the new files against these, key for key.

**Where the new files are.** The same cells run again as the batches `g10-steps` (every cell of the SC6STEPS and SC6SYN
batches of generation 9) and `g10-sc6` (the cells of g4-sc6) listed in `tools/campaign.py`; their files sit at the top
level, and the ledger is `results-invariant/campaign_ADMIN-PC_g10/cells.tsv`. The SC6 cells of the earlier closure rule
(batch sc6) are not run again: no table of the corrected rule reads them. The ledger rows of these files stay in the
ledgers of their own generations.

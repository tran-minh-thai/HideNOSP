# Overlap of the timing batches g10-steps and g10-sc6 (2026-12-29)

Question: does batch `g10-sc6` (SC6, 81 cells) measure anything that `g10-steps` (SC6STEPS) has not measured already?

`compare.py` joins the superseded SC6 files (closure necessary; same cells and sets as `g10-sc6`) with the HIDE-DB
files of `g10-steps`, by dataset, gap, sigma, scope, number of sensitive patterns, set and method. Both sides were
measured on ADMIN-PC. `output.txt` holds the two commits read and the result.

- All 392 instances of SC6 are in `g10-steps`, for seven of the nine methods, with equal |R| and Lost on 392 of 392
  instances per method; the mining row is there for all 81 cells.
- Not in `g10-steps`: `occurrence`, `hha-stop`, and the index rows (build, incremental update, rebuild).
- The code of HHA, DBSH and SBSH did not change between the two sides. Their median time per instance is 1.05 to 1.11
  times as long in `g10-steps` (1.04 to 1.06 on instances of at least 20 ms), the mining 1.01 times.

The ratios cross sessions, so they describe the two measurement protocols and are not results of the paper. The rows of
the CUT-HIDE methods also cross a change of code.

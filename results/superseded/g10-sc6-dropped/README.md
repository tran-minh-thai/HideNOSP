# Not read: six cells of the dropped batch g10-sc6

Batch `g10-sc6` was dropped on 2026-12-29 (preregistration section 34): `g10-steps` already holds its measurements. The
measuring machine was still running an earlier command block that listed the batch, so 6 of its 81 cells ran between
17:34 and 18:43 that day, before the run was stopped by hand.

The six files are kept for the record and read by no analysis tool, which take the files at the top level of `results/`
only. No number of the paper comes from them. Their mask counts and Lost equal the earlier SC6 files on every key
(`tools/compare_step_counts.py`). Their ledger rows stay in `results-invariant/campaign_ADMIN-PC_g10/cells.tsv`.

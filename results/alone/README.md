# Runs with one method per process

Memory check of 2026-12-31 on ADMIN-PC with a heap of 8 GB: each file holds one method, run alone in its Java process, on
road_fines ([0,3], sigma 100) or hospital_billing ([0,3], sigma 600), one sensitive pattern, five sets.

The timed batch in `results/` runs several methods in one process, so an out-of-memory row there does not say which method
needs the memory. These files answer that question only. Their cells are also in the timed batch, so they are kept in a
folder of their own and no timing table reads them. `tools/paper_numbers.py` (`alone`) reads the peak memory of road_fines.

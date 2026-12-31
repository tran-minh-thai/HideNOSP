# Probe: sensitivity of the exhaustive-search time limit of ILPINST (2026-12-23)

Kind: PROBE on the development machine (MacBook, `--probe`, `-Xmx8g`). Times here are not measurements; they only
decide whether the limit of the measured runs (600 s per instance, generation 12) is adequate.

Code: commit 236e4844 with `src/main/java/hidenosp/exp/IlpInstances.java` replaced by the version of commit b595cef2
(same blob, 2ecc5dee), hence the stamp `236e48449a36-dirty`. Datasets checked against `datasets/provenance.tsv`.

Files:
- `probe_cells.py`, `g12_cells_27_54.json`, `probe_cells.log`: cells 28-54 of the g12-ilpinst plan at a 30 s limit
  (cell 27 skipped, probed separately). The summary of cell 54 failed in the script (a CSV field above the default
  field size limit); its output file is complete and was read with a larger limit: 1 instance stopped at 30 s.
- `sens_probe.py`, `sens_jobs.json`, `sens_probe.log`: cells 20, 22, 23, 25 at 600 s; cell 27 at 600 s and 3600 s.
- `runs/`: every ILPINST and ILPINSTM output of these runs and of the morning probe of cell 27 at 30 s.

Results (counts read from the output files):
- Cells 20, 23, 25 at 600 s: no instance stopped. Cell 22 (sepsis [0,1], sigma 300): 3 instances stopped, the same 3
  as on the measuring machine (instances 104, 134, 164), which the uncapped generation 9 run solved.
- Cell 27 (dna_mt745584 [0,3], sigma 2500, repeated): instances stopped at 30 s / 600 s / 3600 s = 9 / 9 / 6.
  Of the 9 stopped at 600 s, at 3600 s: 1 solved (instance 99), 2 refused by the 12-mask bound (103, 104), 6 still
  stopped. The other 171 rows are identical at 600 s and 3600 s. Wall time 5491 s at 600 s, 25571 s at 3600 s.

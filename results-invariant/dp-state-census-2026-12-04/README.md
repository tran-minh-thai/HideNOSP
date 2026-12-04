# State census of the exact program on real data

- `patterns.tsv`: the 6,350 distinct (dataset, format, gap, sensitive pattern) that CUT-HIDE hid in the
  stored invariant runs, written by `python tools/dp_state_patterns.py <file>` at commit 0dc49ee0.
- Result: `../DPSTATES_20261204-124802-927_dev_0dc49ee06353_s2026.csv`, from
  `python tools/run.py --jvm=-Xmx8g DPSTATES --patterns=results-invariant/dp-state-census-2026-12-04/patterns.tsv`
  (clean tree, commit 0dc49ee0, 485 s on the development machine; the count does not depend on the machine).
- Each row: every sequence of the full dataset with sup_NO > 0 is solved; `max_states` is the largest number of
  distinct state vectors held at one position (each vector carries one entry per budget 0..F); `state_bound` is
  (g+ + 2)^(m-1) for g- = 0 (2^(m-1) when g+ is at least the longest sequence) and 2^((m-1)(g+ + 1)) for g- > 0.
- The run refuses a row whose count exceeds the bound; none did.

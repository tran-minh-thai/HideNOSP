# Probe: cell 27 of batch g9-ilpinst on the development machine (2026-12-23)

Probe, not a measurement: run on the development machine (Apple M5, 10 logical processors, 32 GB) with
`tools/run.py --probe`, from branch `campaign-admin-pc-g9` at commit 236e4844. No time in this folder may be cited.

Question: where does cell 27 of `g9-ilpinst` spend its time? On the measuring machine it had run for about 19.5 hours
(from 2026-12-22 11:35) without finishing, while cells 1-26 took 4 to 2,910 s.

Command (options of cell 27 as `tools/campaign.py` builds them for generation 9):

    python3 tools/run.py --probe --jvm=-Xmx8g ILPINST --machine=probe --dataset=datasets/dna_mt745584.txt
      --format=SPMF --sigma=2500 --gmin=0 --gmax=3 --maxPatternLength=4 --patternKind=repeated --setsPerStratum=1
      --window=15,30,60 --carrying=5,10 --without=5,10 --sensitiveSize=1,5 --exact=true --closure=necessary

Dataset: `datasets/dna_mt745584.txt`, sha256 bd1a4377...188209c, equal to `datasets/provenance.tsv`.

Files:
- `run_output.txt`: the output of the run.
- `main_thread_stacks.txt`: the stack of the main thread, sampled every 120 s (07:10:29 to 07:28:31).
- `ILPINST_*.partial`, `ILPINSTM_*.partial`: the rows written before the run was stopped (stopped by hand at 07:28:32).

Observed:
- Every sample (10 of 10; the first was taken 66 s after the start) is inside `IlpExact.search`, the exhaustive search of `--exact=true`, under
  `IlpExact.gapOf` -> `SupportNO.of` (Nettree or max flow); recursion depth 6 to 8 search frames.
- 84 instance rows, the last one cut by the stop (of 180 in the cell: sizes 1 and 5, windows 15/30/60, pairs (5,5) and (10,10), 5 sets, 3 drops)
  were in the file; the count did not change between 07:19 and 07:28. All are |S| = 1. Exact outcome among the 83
  whole rows: 18 solved, 65 refused (more than 64 candidate positions). The search then stayed on one instance of
  |S| = 1, window 60, 10 windows with an occurrence and 10 without, for at least the last 9 minutes, and the search was running in every sample from 07:10:29.
- **Correction (2026-12-23, later the same day).** The sentence above on "one instance of |S| = 1, window 60" is wrong:
  it was read from the last row of the `.partial` file, but the writer flushes in blocks of 8,192 bytes (the file is
  163,840 bytes, 20 blocks), so the file lags behind the run. A rerun of the same cell with `--exactTimeLimit=30`
  (code of generation 12) gives the same first 83 rows, refuses instance 84 at once (404 candidate positions), and
  stops 9 instances at the limit, all with |S| = 5. Which instance the uncapped run was on cannot be read from this
  folder; the stack samples still place the time in the exhaustive search.
- `IlpExact.solveExactly` has no time limit: it is bounded only by 64 candidate positions, 12 masks and 20,000
  optimal sets, so the number of subsets it may try is of the order of C(64, k) for k up to 12.

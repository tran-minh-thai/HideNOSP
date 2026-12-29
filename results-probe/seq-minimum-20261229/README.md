# Probe: the per-sequence minimum inside CUT-HIDE (2026-12-29)

**Kind: probe.** Development machine, working tree with uncommitted changes on top of commit 649fbc04bc69, counts
only. No number here is a result of the paper; the official run is registered in `config/preregistration.md`,
section 35, and is made by `tools/seq_minimum.py`.

## Question

The diagnostic of `results-probe/seq-refine-20261229/` found, with a scratch search, that giving each sequence a set of
masks of least size (HIDE-SEQ, r = 1, five sensitive patterns) uses at most as many masks as DBPH on 143 of 143
sensitive sets of eight cells. Does the implementation in the repository (`hidenosp.hide.OccurrenceHittingSet`, used by
the method key `cut-hide`) reproduce that on the same cells, and how many sequences does it prove?

Expectation, taken from the diagnostic before the implementation ran: at most the masks of DBPH on every set; 93.8 % to
100 % of the sequences proven per cell.

## Runs

`tools/run.py --probe --no-build --jvm=-Xmx8g SC4Z --machine=dev --dataset=<file> --format=SPMF --sigma=<s> --gmin=0
--gmax=<g> --maxPatternLength=4 --setsPerStratum=4 --sensitiveSize=5 --patternKind=<kind> --timeLimit=1800
--methods=cut-hide,cut-hide-seq-greedy --r=1 --closure=necessary`, on the cells listed in `analysis_final.txt`.

| folder | code | use |
|---|---|---|
| `trial1/` | first version of the search (`--methods=cut-hide`); two cells stopped by hand | superseded |
| `trial1b/` | intermediate bound, four cells | superseded |
| `trial2/` | final search, eight cells; the file of dna_mt745584 with gap [0,10] was lost by a mistake in handling the files, its console log is kept | read for six cells |
| `trial3/` | final code: the greedy rule also runs where the search stops early and the smaller set is kept; the two cells with gap [0,10] | read |
| `trial4/` | the keys `cut-hide-seq-n20k` and `cut-hide-seq-n2m` (20,000 and 2,000,000 nodes per run): the sepsis cell; the run of dna_mt745584 with gap [0,10] was stopped after 16 sets and its file lost by a second mistake in handling the files, `dna10r_stopped.log` is its console log | node limit |

`trial2/superseded_msnbc10r.csv.txt` is the msnbc file of trial2, renamed so that it is not read next to the one of
trial3 (masks 264,071 against 264,063 with the greedy rule beside a stopped search).

## Result (`python results-probe/seq-minimum-20261229/compare.py`, output in `analysis_final.txt`)

143 instances of eight cells, each compared with the official rows of the same instance.

- Masks: at most those of DBPH on 143 of 143 instances, fewer on 121. The earlier rule: 28 of 143.
- The row of `cut-hide-seq-greedy` equals the official row of `cut-hide` in every count column on 143 of 143
  (checked with `compare_cell` of `tools/seq_minimum.py`); against FPH and SSPH the new rule is at most theirs on 143
  of 143 each.
- Lost: at most that of DBPH on 132 of 143, at most that of the earlier rule on 104 of 143. On dna_mt745584 with gap
  [0,10] the total Lost is 5,459 against 5,534 for DBPH and 5,676 for the earlier rule.
- Sequences proven least: 510,804 of 512,299. Six cells: all. msnbc with gap [0,10]: 145,817 of 145,875.
  dna_mt745584 with gap [0,10]: 8,523 of 9,960; 5 of its 20 sets have every sequence proven, the lowest set has 78 of
  498.

Against the expectation: the masks behave as expected. The share proven is higher than in the diagnostic in every cell
but one, and lower on dna_mt745584 with gap [0,10] (85.6 % against 93.8 %, 147,943 masks against 147,834). The
diagnostic search branched on the occurrence with the fewest positions left and excluded the positions already tried;
the implementation keeps a table of states along the sequence. With occurrences of span up to 34 positions over four
symbols the table helps less.

Lever for that cell: the node limit. `trial4/` holds the sepsis cell at the three limits (proven 11,186, 11,210 and
11,210 of 11,210 at 20,000, 200,000 and 2,000,000 nodes); section 35 registers the same sweep for every official cell
below 99.9 %.
On the first 16 sets of dna_mt745584 with gap [0,10] the masks are 103,158, 102,205 and 101,881 at the three limits (console log;
the 200,000 column from `trial3/`), so ten times the nodes removes about 0.3 % of the masks there.

## Running time (probe only: development machine, other runs going on at the same time)

Seconds per cell, summed over its sets, new rule / earlier rule: bpi2013 3 / 12; dna [0,3] 1 / 8; msnbc [0,1] 11 / 15;
protein_sdb1 10 / 33; protein_sdb4 4 / 25; sepsis 5 / 13; msnbc [0,10] 77 / 76; dna [0,10] 637 / 162. The new rule
builds no index update per mask, so it is faster where the search ends quickly; on dna with gap [0,10] the stopped
searches and the greedy rule beside them make it about four times as slow. These are not measurements.

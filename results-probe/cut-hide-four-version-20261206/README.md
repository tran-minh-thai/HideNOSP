# Probe: four versions of the CUT-HIDE weight step (development machine)

**Label: probe.** Run on the development machine on 2026-12-06, with other load on it; the running times
here only decide whether the code changes are worth measuring. The measured times come from the batches
g10-steps and g10-sc6 on the measuring machine.

| version | code | what it adds |
|---|---|---|
| A | cab06c2b | the weight step before any change |
| B | 9dfd846c | weights only in sequences holding a sensitive pattern; the adaptive weight reads its first iteration off its index |
| C | 029dcccf with `variant_C.patch` (prefix trie off) | B, and band and watched patterns sharing no item with the sensitive set are left out |
| D | 029dcccf | C, and in each sequence the patterns that do not occur there are skipped, found over a prefix trie |

Cells: SC3, one sensitive pattern, repeated-item kind, gap [0, 1], maximum length 4, four sets per stratum,
closure `necessary`, methods cut-hide, cut-hide-rw, cut-hide-rw-ls, on road_fines (sigma 100), hospital_billing
(600), msnbc (5000), bible (2000), sepsis (300), protein_sdb1 (400) and bpi2013 (500). Two rounds; the second
runs the versions in reverse order.

- `probe.sh REPO SCRATCH` reruns it (version C needs a tree at 029dcccf with `variant_C.patch` applied, at
  SCRATCH/treeC); `logs/` holds the console output of every run; `A/` .. `D/` hold the result files.
- `parse.py logs` writes `summary.txt`: masks and Lost of B, C and D equal A on 690/690 (set, method, round);
  method seconds summed over the sets, mean of the two rounds, for each version and the ratios between them;
  the run pairs where the two rounds differ by more than 5%; the total run time per version.

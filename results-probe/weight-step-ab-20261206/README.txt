PROBE (development machine, not a measurement). Interleaved comparison of the weight step before and after
restricting it to the sequences that hold the sensitive pattern and sharing the first weight pass of the
adaptive weight with its index (commit 0387ca04) against the code before (commit cab06c2b).

What was run: probe.sh. SC3, one sensitive pattern, kind repeated, gap [0,1], maximum length 4, four sets per
stratum, closure necessary, methods cut-hide, cut-hide-rw, cut-hide-rw-ls; road_fines sigma 100, hospital_billing
600, msnbc 5000, bible 2000, dna_mt745584 4000. Two rounds, the order old/new swapped in round 2.
Result files: results-probe/SC3_20261206-12*.csv and SC3_20261206-13*.csv (commit field cab06c2bb665 = old,
0387ca046270 = new). Console logs: logs/. Summary: summary.txt, produced by parse_ab.py logs.

Timing here is the method time printed by SC3 at 0.1 s resolution on a development machine with other load; it
decides whether the generation-10 timed cells are worth running and gives no number for the paper. Masks and
Lost are exact and machine-independent.

# Probe: does CUT-HIDE finish the road_fines set with a larger heap?

Feasibility probe on the development machine (Temurin 25.0.4.1, heap 20 GB, source tree of commit 240b6881), 2026-12-31. No time is
kept. Dataset road_fines, [0,3], sigma 100, the one-pattern set [2, 9, 4] on which CUT-HIDE runs out of 8 GB
(`results/alone/`). Command: `java -Xmx20g hidenosp.exp.HeapProbe datasets/road_fines.txt 100 3 cut-hide-rw-ls`.

Result: it finishes with 79,761 masks, 60 lost patterns of 511, hiding failure 0. The peak of the old generation alone is
9,280 MB; the sum of the pool peaks is an upper bound of the need and depends on the heap size.

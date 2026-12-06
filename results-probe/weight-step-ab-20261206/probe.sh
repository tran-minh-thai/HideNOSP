#!/bin/bash
# Interleaved probe: SC3 with the code before (cab06c2b) and after (main), two rounds, order swapped in round 2.
NEW=<repository root>
OLD=<worktree of commit cab06c2b>
OUT=<logs directory>
mkdir -p $OUT
cd "$NEW"; git worktree add -q --detach $OLD cab06c2b 2>/dev/null
for f in road_fines hospital_billing msnbc bible dna_mt745584; do test -f $OLD/datasets/$f.txt || cp datasets/$f.txt $OLD/datasets/; done
C=(--format=SPMF --gmin=0 --gmax=1 --maxPatternLength=4 --setsPerStratum=4 --sensitiveSize=1 --patternKind=repeated --methods=cut-hide,cut-hide-rw,cut-hide-rw-ls --timeLimit=1800 --closure=necessary)
for round in 1 2; do
  for a in "road_fines 100" "hospital_billing 600" "msnbc 5000" "bible 2000" "dna_mt745584 4000"; do
    set -- $a
    if [ $round = 1 ]; then order="old new"; else order="new old"; fi
    for which in $order; do
      if [ $which = old ]; then cd "$OLD"; else cd "$NEW"; fi
      PYTHONDONTWRITEBYTECODE=1 python tools/run.py --probe --jvm=-Xmx8g SC3 --dataset=datasets/$1.txt --sigma=$2 "${C[@]}" > $OUT/$1_${which}_r$round.log 2>&1
      echo "$(date +%T) round $round $1 $which: $(grep 'done in' $OUT/$1_${which}_r$round.log)"
    done
  done
done

#!/bin/bash
# Interleaved probe of four code versions in one session: A original (cab06c2b), B + shortcuts 1-2 (9dfd846c),
# C + shared-item filter (029dcccf with the prefix trie off, local branch probe-items-only), D + prefix trie (029dcccf).
# Two rounds; round 2 runs the versions in reverse order.
NEW="$1"   # this repository
S="$2"   # a scratch folder for the version trees and logs
OUT=$S/ab4
mkdir -p $OUT
cd "$NEW"
git worktree add -q --detach $S/treeA cab06c2b 2>/dev/null
git worktree add -q --detach $S/treeB 9dfd846c 2>/dev/null
tree() { case $1 in A) echo $S/treeA;; B) echo $S/treeB;; C) echo $S/treeC;; D) echo "$NEW";; esac; }
for v in A B C; do
  for f in road_fines hospital_billing msnbc bible sepsis protein_sdb1 bpi2013; do
    test -f $(tree $v)/datasets/$f.txt || cp datasets/$f.txt $(tree $v)/datasets/
  done
done
C=(--format=SPMF --gmin=0 --gmax=1 --maxPatternLength=4 --setsPerStratum=4 --sensitiveSize=1 --patternKind=repeated --methods=cut-hide,cut-hide-rw,cut-hide-rw-ls --timeLimit=1800 --closure=necessary)
for round in 1 2; do
  if [ $round = 1 ]; then order="A B C D"; else order="D C B A"; fi
  for a in "road_fines 100" "hospital_billing 600" "msnbc 5000" "bible 2000" "sepsis 300" "protein_sdb1 400" "bpi2013 500"; do
    set -- $a
    for v in $order; do
      cd "$(tree $v)"
      PYTHONDONTWRITEBYTECODE=1 python tools/run.py --probe --jvm=-Xmx8g SC3 --dataset=datasets/$1.txt --sigma=$2 "${C[@]}" > $OUT/$1_${v}_r$round.log 2>&1
      echo "$(date +%T) round $round $1 $v: $(grep 'done in' $OUT/$1_${v}_r$round.log)"
    done
  done
done

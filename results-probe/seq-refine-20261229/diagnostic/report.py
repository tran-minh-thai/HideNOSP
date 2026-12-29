"""Per-sequence diagnostic: totals per scoring order, the per-sequence lower bound, and what a per-sequence choice would give."""
import glob, os, sys, collections
def load(path):
    sets = collections.defaultdict(dict)
    for line in open(path, encoding="utf-8"):
        f = line.rstrip("\n").split("\t")
        if len(f) < 6: continue
        per = {int(a): int(b) for a, b in (x.split(":") for x in f[5].split(";") if x)}
        sets[f[0], f[1]][f[2]] = (int(f[3]), f[4], per)
    return sets
ORD = ["cut-hide@ratio", "cut-hide-refine@ratio", "cut-hide-refine@lex", "cut-hide-refine@droppaths", "cut-hide-refine@paths",
       "cut-hide-refine@pathsdrop", "dbph@ratio", "dbph-rd@ratio"]
for path in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "*.tsv"))):
    sets = load(path)
    print("\n== %s: %d sets" % (os.path.basename(path), len(sets)))
    tot = collections.Counter(); wins = collections.Counter(); n = 0
    for key, m in sorted(sets.items()):
        if not all(k in m for k in ORD + ["LB"]): print("  incomplete set", key[0], sorted(m)); continue
        n += 1
        seqs = set().union(*[m[k][2].keys() for k in ORD])
        lb = m["LB"][2]
        for k in ORD:
            tot[k] += m[k][0]; tot[k + " lost"] += int(m[k][1])
            wins[k] += m[k][0] <= m["dbph@ratio"][0]
            tot[k + " seq>LB"] += sum(m[k][2].get(s, 0) > lb.get(s, 0) for s in seqs)
            assert all(m[k][2].get(s, 0) >= lb.get(s, 0) for s in seqs), (key, k)
        tot["LB"] += m["LB"][0]; tot["seqs"] += len(seqs)
        ours = [k for k in ORD if k.startswith("cut-hide-refine")]
        tot["best of our orders"] += sum(min(m[k][2].get(s, 0) for k in ours) for s in seqs)
        tot["best of ratio and lex"] += sum(min(m[k][2].get(s, 0) for k in ours[:2]) for s in seqs)
        tot["best of ratio and paths"] += sum(min(m[k][2].get(s, 0) for k in (ours[0], ours[3])) for s in seqs)
        tot["best of all incl. dbph"] += sum(min(m[k][2].get(s, 0) for k in ORD[1:]) for s in seqs)
        wins["best of our orders"] += sum(min(m[k][2].get(s, 0) for k in ours) for s in seqs) <= m["dbph@ratio"][0]
        wins["best of ratio and paths"] += sum(min(m[k][2].get(s, 0) for k in (ours[0], ours[3])) for s in seqs) <= m["dbph@ratio"][0]
    if not n: continue
    print("  sequences with a mask: %d; lower bound %d" % (tot["seqs"], tot["LB"]))
    for k in ORD:
        print("  %-28s masks %7d  over LB %.4f  Lost %6d  sequences above LB %6d  sets with masks <= dbph %d/%d"
              % (k, tot[k], tot[k] / tot["LB"], tot[k + " lost"], tot[k + " seq>LB"], wins[k], n))
    for k in ("best of ratio and lex", "best of ratio and paths", "best of our orders", "best of all incl. dbph"):
        print("  %-28s masks %7d  over LB %.4f  %s" % (k, tot[k], tot[k] / tot["LB"], ("sets <= dbph %d/%d" % (wins[k], n)) if k in wins else ""))

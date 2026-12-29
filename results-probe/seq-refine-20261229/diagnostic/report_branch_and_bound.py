"""Diagnostic 2: the per-sequence branch and bound against the greedy rule, its refinement and DBPH."""
import collections, glob, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
def load(path):
    sets = collections.defaultdict(dict)
    for line in open(path, encoding="utf-8"):
        f = line.rstrip("\n").split("\t")
        if len(f) < 6: continue
        per = {int(a): int(b) for a, b in (x.split(":") for x in f[5].split(";") if x)}
        sets[f[0], f[1]][f[2]] = (int(f[3]), f[4], per)
    return sets
def seconds(log, key):
    out = collections.defaultdict(list)
    for line in open(log, encoding="utf-8", errors="replace"):
        m = re.match(r"set (\d+)\s+CUT-HIDE (CutHide\[[^\]]*\]).*?([\d.]+) s\s*$", line)
        if m and (("refineSeveral" in m.group(2)) == (key == "refine")): out[m.group(1)].append(float(m.group(3)))
    return out
for path in sorted(glob.glob(os.path.join(HERE, "out", "*.tsv"))):
    cell = os.path.basename(path)[:-4]; sets = load(path)
    need = ["cut-hide@ratio", "cut-hide-refine@ratio", "cut-hide-refine@pathsdrop", "dbph@ratio", "cut-hide@bb", "BBSTATS", "LB"]
    done = [k for k, m in sets.items() if all(x in m for x in need)]
    print("\n== %s: %d of %d sets with every row" % (cell, len(done), len(sets)))
    if not done: continue
    t = collections.Counter(); le = collections.Counter(); lost_le = collections.Counter()
    for k in done:
        m = sets[k]; st = m["BBSTATS"]
        t["sequences"] += st[0]; t["proven"] += st[2][0]; t["nodes"] += st[2][1]; t["start optimal"] += st[2][2]; t["bb seconds"] += float(st[1])
        t["all proven sets"] += st[2][0] == st[0]
        for x in need[:5]:
            t[x] += m[x][0]; t[x + " lost"] += int(m[x][1]); le[x] += m[x][0] <= m["dbph@ratio"][0]
            lost_le[x] += int(m[x][1]) <= int(m["dbph@ratio"][1])
        t["LB"] += m["LB"][0]
        t["bb seq at LB"] += sum(m["cut-hide@bb"][2].get(s, 0) == b for s, b in m["LB"][2].items())
        t["LB seqs"] += len(m["LB"][2])
        assert all(m["cut-hide@bb"][2].get(s, 0) >= b for s, b in m["LB"][2].items())
        if st[2][0] == st[0]:
            assert all(m["cut-hide@bb"][2].get(s, 0) <= m[x][2].get(s, 0) for x in need[:4] for s in m["LB"][2]), (cell, k)
            t["checked proven minimum <= every other method, sequences"] += len(m["LB"][2])
    g = seconds(os.path.join(HERE, "out", cell + ".ratio.log"), "greedy")
    gs = sum(v[0] for k, v in g.items() if any(k == d[0] for d in done))
    print("  sequences solved %d, proven minimum %d (%.4f), sets with every sequence proven %d/%d, nodes %d, start already minimum %d"
          % (t["sequences"], t["proven"], t["proven"] / t["sequences"], t["all proven sets"], len(done), t["nodes"], t["start optimal"]))
    print("  time: branch and bound %.1f s, greedy rule %.1f s (both under load, console times), ratio %.2f" % (t["bb seconds"], gs, t["bb seconds"] / gs if gs else float("nan")))
    print("  per-sequence lower bound %d; branch and bound at the bound on %d of %d sequences; proven minimum checked against every other method on %d sequences"
          % (t["LB"], t["bb seq at LB"], t["LB seqs"], t["checked proven minimum <= every other method, sequences"]))
    for x in need[:5]:
        print("  %-28s masks %7d  Lost %6d  sets with masks <= dbph %2d/%d  sets with Lost <= dbph %2d/%d"
              % (x, t[x], t[x + " lost"], le[x], len(done), lost_le[x], len(done)))

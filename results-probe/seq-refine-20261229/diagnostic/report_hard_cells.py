"""Branch-and-bound dump of a cell against the official SC4Z rows of the same instances (cut-hide, dbph, fph)."""
import csv, glob, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = sys.argv[1]
CELLS = {"dna10r": ("dna_mt745584", "gmax=10,", "sigma=2500,", "repeated"), "msnbc10r": ("msnbc", "gmax=10,", "sigma=1000,", "repeated"),
         "sdb1_3r": ("protein_sdb1", "gmax=3,", "sigma=400,", "repeated")}
def official(cell):
    d, g, s, k = CELLS[cell]; out = {}
    for f in glob.glob(os.path.join(ROOT, "results-invariant", "SC4Z_*ADMIN-PC*.csv")):
        lines = open(f, encoding="utf-8", newline="").read().replace("\r", "").split("\n")
        o = next((l for l in lines if l.startswith("# options ")), "")
        if not ("datasets/%s.txt" % d in o and g in o and s in o and "patternKind=%s" % k in o and "sensitiveSize=5," in o): continue
        for r in csv.DictReader(l for l in lines if l and not l.startswith("#")):
            if not r["status"]: out.setdefault(r["sensitive_set"], {})[r["method_key"]] = (int(r["mask_count"]), int(r["lost"]))
    return out
for cell in CELLS:
    path = os.path.join(HERE, "out", cell + ".tsv")
    if not os.path.exists(path): print("%s: no dump yet" % cell); continue
    off = official(cell); rows = {}; stats = {}
    for line in open(path, encoding="utf-8"):
        f = line.rstrip("\n").split("\t")
        if f[2] == "cut-hide@bb": rows[f[1]] = (int(f[3]), int(f[4]))
        if f[2] == "BBSTATS": stats[f[1]] = (int(f[3]), float(f[4]), [int(x.split(":")[1]) for x in f[5].split(";") if x])
    common = [k for k in rows if k in off and "dbph" in off[k] and "cut-hide" in off[k]]
    print("\n== %s: %d sets in the dump, %d official sets, %d compared" % (cell, len(rows), len(off), len(common)))
    if not common: continue
    t = collections.Counter()
    for k in common:
        b, o, d = rows[k], off[k]["cut-hide"], off[k]["dbph"]
        t["bb"] += b[0]; t["greedy"] += o[0]; t["dbph"] += d[0]; t["bb lost"] += b[1]; t["greedy lost"] += o[1]; t["dbph lost"] += d[1]
        t["bb<=dbph"] += b[0] <= d[0]; t["bb<dbph"] += b[0] < d[0]; t["greedy<=dbph"] += o[0] <= d[0]; t["bb<=greedy"] += b[0] <= o[0]
        t["lost bb<=dbph"] += b[1] <= d[1]; t["lost bb<=greedy"] += b[1] <= o[1]
        s = stats[k]; t["seqs"] += s[0]; t["proven"] += s[2][0]; t["nodes"] += s[2][1]; t["seconds"] += s[1]; t["all proven"] += s[2][0] == s[0]
        if s[2][0] == s[0]: assert b[0] <= d[0] and b[0] <= o[0], (cell, k)
    n = len(common)
    print("  sequences %d, proven minimum %d (%.4f), sets with every sequence proven %d/%d, nodes %d, time %.0f s" % (t["seqs"], t["proven"], t["proven"] / t["seqs"], t["all proven"], n, t["nodes"], t["seconds"]))
    print("  masks: branch and bound %d, greedy rule %d, dbph %d; Lost: %d, %d, %d" % (t["bb"], t["greedy"], t["dbph"], t["bb lost"], t["greedy lost"], t["dbph lost"]))
    print("  sets with masks <= dbph: branch and bound %d/%d (strictly fewer %d), greedy rule %d/%d; masks <= greedy %d/%d; Lost <= dbph %d/%d; Lost <= greedy %d/%d"
          % (t["bb<=dbph"], n, t["bb<dbph"], t["greedy<=dbph"], n, t["bb<=greedy"], n, t["lost bb<=dbph"], n, t["lost bb<=greedy"], n))

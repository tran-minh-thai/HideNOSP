# SPDX-License-Identifier: MIT
"""Rows of CUT-HIDE with the per-sequence minimum (probe files) against the official SC4Z rows of the same instances.

    python results-probe/seq-minimum-20261229/compare.py [--self-test]

The probe files read are those of the final code: trial2/ (six cells) and trial3/ (the two cells with gap [0,10], run
again after the greedy rule was added beside a stopped search). A probe row counts when its key is cut-hide and its
method name carries "minimumPerSequence". Per cell (dataset, gap, sigma, scope): the
instances compared, the masks and Lost of the minimum, of the earlier greedy rule (official cut-hide row) and of DBPH
(official row), the instances on which each uses at most as many masks as DBPH, and the sequences whose number of
masks is proven least out of those that need a mask. Every count is printed with its denominator; an instance of the
probe with no official row stops the comparison.
"""
import csv
import glob
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MARK = "minimumPerSequence"


class Broken(Exception):
    pass


def rows_of(path):
    with open(path, encoding="utf-8", newline="") as f:
        lines = f.read().replace("\r", "").split("\n")
    options = next((l for l in lines if l.startswith("# options ")), "")
    scope = "repeated" if "patternKind=repeated" in options else "distinct"
    size = "5" if "sensitiveSize=5," in options else "other"
    for r in csv.DictReader(l for l in lines if l and not l.startswith("#")):
        yield scope, size, r


def key_of(scope, r):
    return (os.path.basename(r["dataset"]), r["gap"], r["sigma"], scope, r["sensitive_set"])


def load_official(paths):
    out = defaultdict(dict)
    for path in paths:
        for scope, size, r in rows_of(path):
            if size == "5" and not r["status"]:
                out[key_of(scope, r)][r["method_key"]] = (int(r["mask_count"]), int(r["lost"]))
    return out


def load_probe(paths):
    out, stopped = {}, Counter()
    for path in paths:
        for scope, size, r in rows_of(path):
            if size != "5" or r["method_key"] != "cut-hide" or MARK not in r["method"]:
                continue
            if r["status"]:
                stopped[r["status"]] += 1
                continue
            value = (int(r["mask_count"]), int(r["lost"]), int(r["certified_pairs"]), int(r["total_pairs"]))
            key = key_of(scope, r)
            if out.get(key, value) != value:
                raise Broken("two probe rows of %s differ: %s and %s" % (key, out[key], value))
            out[key] = value
    return out, stopped


def report(probe, official, write=print):
    if not probe:
        raise Broken("no probe row carries %s: nothing was compared" % MARK)
    missing = [k for k in probe if "cut-hide" not in official.get(k, {}) or "dbph" not in official.get(k, {})]
    if missing:
        raise Broken("%d probe instances have no official cut-hide and dbph row, e.g. %s" % (len(missing), missing[0]))
    cells = defaultdict(list)
    for k in probe:
        cells[k[:4]].append(k)
    total = Counter()
    write("%-18s %-7s %6s %-8s %5s | %27s | %21s | %-9s %-9s | %s" % (
        "dataset", "gap", "sigma", "scope", "sets", "masks min/greedy/dbph", "Lost min/greedy/dbph", "min<=dbph",
        "grd<=dbph", "sequences proven least"))
    for cell in sorted(cells):
        t = Counter()
        for k in cells[cell]:
            m, g, d = probe[k], official[k]["cut-hide"], official[k]["dbph"]
            if m[0] > g[0]:
                raise Broken("the minimum uses more masks than the greedy rule on %s: %d against %d" % (k, m[0], g[0]))
            t["n"] += 1
            t["m"] += m[0]; t["g"] += g[0]; t["d"] += d[0]
            t["ml"] += m[1]; t["gl"] += g[1]; t["dl"] += d[1]
            t["m<=d"] += m[0] <= d[0]; t["g<=d"] += g[0] <= d[0]; t["m<d"] += m[0] < d[0]
            t["lost m<=d"] += m[1] <= d[1]; t["lost m<=g"] += m[1] <= g[1]
            t["cert"] += m[2]; t["need"] += m[3]
            t["all proven"] += m[2] == m[3]
            if m[2] == m[3] and m[0] > d[0]:
                raise Broken("every sequence proven least, yet DBPH uses fewer masks on %s" % (k,))
        total.update(t)
        write("%-18s %-7s %6s %-8s %5d | %8d %8d %8d | %6d %6d %6d | %3d/%-5d %3d/%-5d | %d/%d (%.4f)" % (
            cell[0].split(".")[0], cell[1], cell[2], cell[3], t["n"], t["m"], t["g"], t["d"], t["ml"], t["gl"], t["dl"],
            t["m<=d"], t["n"], t["g<=d"], t["n"], t["cert"], t["need"], t["cert"] / t["need"] if t["need"] else 1.0))
    write("all cells: %d instances; minimum <= dbph on %d (fewer on %d), greedy <= dbph on %d; Lost of the minimum <= dbph "
          "on %d, <= greedy on %d; every sequence proven on %d instances; sequences proven %d/%d (%.4f)" % (
              total["n"], total["m<=d"], total["m<d"], total["g<=d"], total["lost m<=d"], total["lost m<=g"],
              total["all proven"], total["cert"], total["need"], total["cert"] / total["need"] if total["need"] else 1.0))
    return total


def self_test():
    key = ("d.txt", "[0,1]", "10", "distinct", "s")
    official = {key: {"cut-hide": (10, 2), "dbph": (9, 3)}}
    quiet = lambda *_: None
    cases = [("a good row is counted", report({key: (9, 2, 4, 4)}, official, quiet)["m<=d"] == 1)]
    for name, probe, off in (
            ("no probe row", {}, official),
            ("a probe instance without an official row", {("x",) * 5: (1, 0, 1, 1)}, official),
            ("more masks than the greedy rule", {key: (11, 2, 4, 4)}, official),
            ("all proven and above dbph", {key: (10, 2, 4, 4)}, official)):
        try:
            report(probe, off, quiet)
            cases.append((name, False))
        except Broken:
            cases.append((name, True))
    cases.append(("not all proven and above dbph is reported, not refused",
                  report({key: (10, 2, 3, 4)}, official, quiet)["m<=d"] == 0))
    for name, ok in cases:
        print("%-55s %s" % (name, "ok" if ok else "FAILED"))
    print("self-test: %d/%d" % (sum(ok for _, ok in cases), len(cases)))
    return 0 if all(ok for _, ok in cases) else 1


def main(argv):
    if "--self-test" in argv:
        return self_test()
    official = load_official(sorted(glob.glob(os.path.join(ROOT, "results-invariant", "SC4Z_*ADMIN-PC*.csv"))))
    probe, stopped = load_probe(sorted(glob.glob(os.path.join(HERE, "trial2", "SC4Z_*.csv"))
                                       + glob.glob(os.path.join(HERE, "trial3", "SC4Z_*.csv"))))
    print("official five-pattern instances: %d; probe instances: %d; probe rows with a status: %s"
          % (len(official), len(probe), dict(stopped)))
    try:
        report(probe, official)
    except Broken as e:
        print("compare: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

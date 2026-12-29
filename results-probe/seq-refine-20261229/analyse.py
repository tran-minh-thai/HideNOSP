# SPDX-License-Identifier: MIT
"""Compare the probe rows (cut-hide, cut-hide-refine) with the official SC4Z rows of the measuring machine.

    python results-probe/seq-refine-20261229/analyse.py [--self-test]

Check first: on every instance the probe's cut-hide row equals the official cut-hide row in masks and Lost; one
difference stops the analysis. Then, per dataset set (main / added), scope and method b in (dbph, fph, ssph): the
number of instances where b uses fewer, the same and more masks than cut-hide and than cut-hide-refine, the median and
smallest ratio |R|(b) / |R|(ours), and the relation of (|R|, Lost). Every count is printed with its denominator.
"""
import csv
import glob
import os
import statistics
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
NEW = ("hospital_billing", "road_fines", "bpi2017", "foursquare_nyc")
PROBE_STAMP = "_dev_649fbc04bc69-dirty_"


class Broken(Exception):
    pass


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        lines = f.read().replace("\r", "").split("\n")
    options = next((l for l in lines if l.startswith("# options ")), "")
    return options, list(csv.DictReader(l for l in lines if l and not l.startswith("#")))


def load(paths, want_five=True):
    """{instance: {method: (masks, lost, lost_rel)}}; rows with a status are counted apart."""
    out, status = defaultdict(dict), Counter()
    for path in paths:
        options, rows = read(path)
        if want_five and "sensitiveSize=5," not in options:
            continue
        scope = "repeated" if "patternKind=repeated" in options else "distinct"
        for r in rows:
            if r["status"]:
                status[r["method_key"], r["status"]] += 1
                continue
            key = (os.path.basename(r["dataset"]), r["gap"], r["sigma"], scope, r["sensitive_set"])
            value = (int(r["mask_count"]), int(r["lost"]), float(r["lost_rel"]))
            if out[key].get(r["method_key"], value) != value:
                raise Broken("two rows of %s %s differ: %s and %s" % (key, r["method_key"], out[key][r["method_key"]], value))
            out[key][r["method_key"]] = value
    return out, status


def relation(a, b):
    """a against b on (masks, lost)."""
    if a[:2] == b[:2]:
        return "equal"
    if a[0] <= b[0] and a[1] <= b[1]:
        return "ours dominates"
    if a[0] >= b[0] and a[1] >= b[1]:
        return "ours dominated"
    return "incomparable"


def report(probe, official, write=print):
    common = [k for k in probe if k in official]
    if not common:
        raise Broken("no probe instance has an official row: nothing was compared")
    differ = [k for k in common if probe[k].get("cut-hide") != official[k].get("cut-hide")]
    write("check: cut-hide of the probe equals the official cut-hide row on %d of %d instances"
          % (len(common) - len(differ), len(common)))
    if differ:
        raise Broken("the probe does not reproduce the official cut-hide rows, e.g. %s: %s against %s"
                     % (differ[0], probe[differ[0]].get("cut-hide"), official[differ[0]].get("cut-hide")))
    missing = [k for k in common if "cut-hide-refine" not in probe[k]]
    write("instances without a cut-hide-refine row: %d" % len(missing))
    summary = {}
    for new in (False, True):
        for scope in ("distinct", "repeated"):
            keys = [k for k in common if (k[0].split(".")[0] in NEW) == new and k[3] == scope and "cut-hide-refine" in probe[k]]
            if not keys:
                continue
            base = [probe[k]["cut-hide"] for k in keys]
            refined = [probe[k]["cut-hide-refine"] for k in keys]
            write("\n%s datasets, %s scope, %d instances" % ("added" if new else "main", scope, len(keys)))
            write("  refinement against the greedy: fewer masks on %d, the same on %d, more on %d; Lost lower on %d, equal on %d, "
                  "higher on %d; masks removed, median share %.4f, largest %.4f"
                  % (sum(r[0] < b[0] for r, b in zip(refined, base)), sum(r[0] == b[0] for r, b in zip(refined, base)),
                     sum(r[0] > b[0] for r, b in zip(refined, base)), sum(r[1] < b[1] for r, b in zip(refined, base)),
                     sum(r[1] == b[1] for r, b in zip(refined, base)), sum(r[1] > b[1] for r, b in zip(refined, base)),
                     statistics.median(1 - r[0] / b[0] for r, b in zip(refined, base)),
                     max(1 - r[0] / b[0] for r, b in zip(refined, base))))
            for other in ("dbph", "fph", "ssph"):
                have = [k for k in keys if other in official[k]]
                if not have:
                    continue
                for label, ours in (("greedy", "cut-hide"), ("refined", "cut-hide-refine")):
                    o = [official[k][other] for k in have]
                    a = [probe[k][ours] for k in have]
                    ratio = sorted(x[0] / y[0] for x, y in zip(o, a))
                    rel = Counter(relation(y, x) for x, y in zip(o, a))
                    fewer = sum(x[0] < y[0] for x, y in zip(o, a))
                    summary[new, scope, other, label] = (fewer, len(have))
                    write("  %-4s against %-7s (n = %d): %s fewer masks on %d, same on %d, more on %d; ratio median %.4f, "
                          "smallest %.4f; ours dominates %d, dominated %d, equal %d, incomparable %d; median Lost_rel "
                          "difference %.4f"
                          % (other, label, len(have), other, fewer, sum(x[0] == y[0] for x, y in zip(o, a)),
                             sum(x[0] > y[0] for x, y in zip(o, a)), statistics.median(ratio), ratio[0],
                             rel["ours dominates"], rel["ours dominated"], rel["equal"], rel["incomparable"],
                             statistics.median(x[2] - y[2] for x, y in zip(o, a))))
    return summary


def self_test():
    official = {("d.txt", "[0,1]", "10", "distinct", "s%d" % i): {"cut-hide": (10, 2, 0.2), "dbph": (9, 3, 0.3)} for i in range(4)}
    good = {k: {"cut-hide": (10, 2, 0.2), "cut-hide-refine": (9 - (i % 2), 2, 0.2)} for i, k in enumerate(sorted(official))}
    quiet = lambda *_: None
    cases = []
    cases.append(("a good probe gives the counts", report(good, official, quiet)[False, "distinct", "dbph", "refined"] == (0, 4)
                  and report(good, official, quiet)[False, "distinct", "dbph", "greedy"] == (4, 4)))
    bad = {k: dict(v) for k, v in good.items()}
    bad[sorted(bad)[0]]["cut-hide"] = (11, 2, 0.2)
    for name, probe, off in (("a cut-hide row that differs from the official one", bad, official),
                             ("no common instance", {("x",) * 5: {"cut-hide": (1, 0, 0.0)}}, official)):
        try:
            report(probe, off, quiet)
            cases.append((name, False))
        except Broken:
            cases.append((name, True))
    for name, ok in cases:
        print("%-55s %s" % (name, "ok" if ok else "FAILED"))
    print("self-test: %d/%d" % (sum(ok for _, ok in cases), len(cases)))
    return 0 if all(ok for _, ok in cases) else 1


def main(argv):
    if "--self-test" in argv:
        return self_test()
    official, status = load(sorted(glob.glob(os.path.join(ROOT, "results-invariant", "SC4Z_*ADMIN-PC*.csv"))))
    probe, probe_status = load(sorted(glob.glob(os.path.join(ROOT, "results-probe", "SC4Z_*%s*.csv" % PROBE_STAMP))))
    print("official five-pattern instances: %d; rows with a status: %s" % (len(official), dict(status)))
    print("probe instances: %d; rows with a status: %s" % (len(probe), dict(probe_status)))
    try:
        report(probe, official)
    except Broken as e:
        print("analyse: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

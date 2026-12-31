# SPDX-License-Identifier: MIT
"""Robustness of the Lost comparison, from the stored results only (no new run).

    python tools/lost_robustness.py --machine=ADMIN-PC --out DIR
    python tools/lost_robustness.py --self-test

Loading. The rows are loaded by tools/reopened_analysis.py (the same helpers and order as
tools/preregistered_analysis.py), and its reproduction check rebuilds the tables h2, h3, h5, h6 of
results-invariant/paper_numbers.json first. This tool then recomputes, for the full data, the raw and Holm p of every
row of table h2 and stops on any difference, so the leave-one-out tests below start from the tests of the paper.

Three analyses, written to DIR as TSV files and a report:

1. per_dataset.tsv. For H2, H2-R (CUT-HIDE against the four adapted baselines) and H4b, H4b-R (against the two
   competitors that stop at the threshold), per dataset of the main group: the instances paired, those with equal
   mask counts (the share that enters the test), the median of Lost_rel(other) - Lost_rel(CUT-HIDE) on them, and the
   rank-biserial on d - delta_L (as table h2) and on the raw d.
2. leave_one_out.tsv. For H2-R and H4b-R, the locked test repeated with one dataset left out at a time: one-sided
   Wilcoxon-Pratt of median d > delta_L on the equal-count instances, Holm over the family, the exclusion threshold of
   preregistration section 5. Reports n, median, raw p, Holm p and whether H0 is rejected, next to the full-data verdict.
3. dominance.tsv. For CUT-HIDE against each of the six other methods, on every instance of every group (not only the
   equal-count ones; the datasets reported only are left out, as in the tests): CUT-HIDE dominates (masks <= and
   Lost <=, one strictly), is dominated, equal on both, or incomparable; excluded pairs (a status, or HF > 0) are counted
   apart. Split by scope, repetition group and size of the sensitive set, with the median share of masks CUT-HIDE saves,
   1 - |R| of CUT-HIDE / |R| of the method.
4. dominance_dataset.tsv. The same counts on the main group per dataset, sizes pooled (preregistration section 41.3).

Exit status: 0 when every check passed, 1 otherwise, 2 when the self-test fails.
"""
import argparse
import csv
import io
import json
import os
import statistics
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import preregistered_analysis as pa  # noqa: E402
import reopened_analysis as ra  # noqa: E402

DELTA = pa.LOCKED.DELTA_L
ALPHA = pa.LOCKED.ALPHA
TESTS = (("H2", "distinct", ra.BASELINES), ("H2-R", "repeated", ra.BASELINES),
         ("H4b", "distinct", ra.RIVALS), ("H4b-R", "repeated", ra.RIVALS))
GROUPS = ("main", "intermediate", "degenerate")


def rows_for(loaded, test_family, scope, groups, group="main", drop=None):
    rows, stop = loaded
    pool = rows + (stop if test_family == ra.RIVALS else [])
    out = ra.in_group(ra.by_scope(pool, scope), groups, group)
    if drop is not None:
        out = [r for r in out if r["dataset"] != drop]
    return out


def locked_test(rows, family):
    """The H2 procedure on these rows: {method: (n, median, p_raw)}, Holm p, exclusion share."""
    raw, info = {}, {}
    excluded = total = 0
    for m in family:
        bins = pa.pair_up(rows, m, "lost_rel")
        used = len(bins["tested"]) + len(bins["baseline more"]) + len(bins["ours more"])
        total += used + len(bins["excluded"])
        excluded += len(bins["excluded"])
        d = [e[1] for e in bins["tested"]]
        if len(d) < 2:
            info[m] = (len(d), float(np.median(d)) if d else None, None)
            continue
        _, p, _, n, _ = pa.wilcoxon_one_sided(d, DELTA)
        raw[m] = p
        info[m] = (len(d), float(np.median(d)), p)
    holm = pa.holm(raw) if len(raw) >= 2 else dict(raw)
    share = excluded / total if total else 0.0
    return info, holm, share


def verdict(p_holm, share):
    if share > pa.LOCKED.MAX_EXCLUDED_SHARE:
        return "no conclusion (exclusions)"
    if p_holm is None:
        return "not testable"
    return "H0 rejected" if p_holm < ALPHA else "not rejected"


def check_full(loaded, numbers):
    """The full-data raw and Holm p of every row of table h2, recomputed here; returns the number compared."""
    compared = 0
    for test, scope, family in TESTS:
        groups = ra.groups_of("SC3", "zero", scope)
        info, holm, _ = locked_test(rows_for(loaded, family, scope, groups), family)
        for want in numbers["tables"]["h2"]["rows"]:
            if want["test"] != test:
                continue
            m = want["method"]
            n, _, p = info[m]
            got_raw = round(p, 4) if p is not None else None
            got_holm = round(holm[m], 4) if m in holm else None
            if n != want["same"] or (want.get("p_raw") is not None and abs(want["p_raw"] - got_raw) > 5e-5) \
                    or (want.get("p_holm") is not None and abs(want["p_holm"] - got_holm) > 5e-5):
                raise ra.Failed("table h2 %s %s: (n, p_raw, p_holm) = (%s, %s, %s) in paper_numbers.json, (%d, %s, %s) here"
                                % (test, m, want["same"], want.get("p_raw"), want.get("p_holm"), n, got_raw, got_holm))
            compared += 1
    return compared


def per_dataset(loaded):
    out = []
    for test, scope, family in TESTS:
        groups = ra.groups_of("SC3", "zero", scope)
        rows = rows_for(loaded, family, scope, groups)
        for m in family:
            bins = pa.pair_up(rows, m, "lost_rel")
            paired, equal = defaultdict(int), defaultdict(list)
            for name in ("tested", "baseline more", "ours more"):
                for e in bins[name]:
                    paired[e[0][0]] += 1
            for e in bins["tested"]:
                equal[e[0][0]].append(e[1])
            for ds in sorted(paired):
                d = equal.get(ds, [])
                out.append({"test": test, "scope": scope, "method": m, "dataset": ds, "instances": paired[ds],
                            "equal_count": len(d), "share_equal": round(len(d) / paired[ds], 4),
                            "median_diff": round(float(np.median(d)), 4) if d else "",
                            "rb_shifted": round(pa.effect_size(d, raw=False), 3) if d else "",
                            "rb_raw": round(pa.rank_biserial(d), 3) if d else ""})
    return out


def leave_one_out(loaded):
    out = []
    for test, scope, family in TESTS:
        if test not in ("H2-R", "H4b-R"):
            continue
        groups = ra.groups_of("SC3", "zero", scope)
        full_rows = rows_for(loaded, family, scope, groups)
        info, holm, share = locked_test(full_rows, family)
        full = {m: verdict(holm.get(m), share) for m in family}
        for ds in [None] + sorted({r["dataset"] for r in full_rows}):
            info, holm, share = locked_test(rows_for(loaded, family, scope, groups, drop=ds), family)
            for m in family:
                n, med, p = info[m]
                v = verdict(holm.get(m), share)
                out.append({"test": test, "method": m, "left_out": ds or "(none)", "n": n,
                            "median_diff": round(med, 4) if med is not None else "",
                            "p_raw": "%.4g" % p if p is not None else "",
                            "p_holm": "%.4g" % holm[m] if m in holm else "", "verdict": v,
                            "full_verdict": full[m], "kept": "yes" if v == full[m] else "no"})
    return out


def classify(ours, other):
    a, b = (ours["mask_count"], ours["lost"]), (other["mask_count"], other["lost"])
    if a == b:
        return "equal"
    if a[0] <= b[0] and a[1] <= b[1]:
        return "dominates"
    if a[0] >= b[0] and a[1] >= b[1]:
        return "dominated"
    return "incomparable"


def dominance(loaded, by_dataset=False):
    """The counts per scope, group, size and method; with by_dataset per scope, dataset and method on the main group."""
    rows, stop = loaded
    tally = defaultdict(lambda: defaultdict(int))
    saved = defaultdict(list)
    for scope in ("distinct", "repeated"):
        groups = ra.groups_of("SC3", "zero", scope)
        for group in GROUPS[:1] if by_dataset else GROUPS:
            for m in ra.BASELINES + ra.RIVALS:
                pool = rows + (stop if m in ra.RIVALS else [])
                part = ra.in_group(ra.by_scope(pool, scope), groups, group)
                bins = pa.pair_up(part, m, "lost_rel")
                for name in ("tested", "baseline more", "ours more"):
                    for key, _, ours, other in bins[name]:
                        cell = (scope, group, key[0] if by_dataset else pa.pattern_count(key[3]), m)
                        tally[cell][classify(ours, other)] += 1
                        saved[cell].append(1 - ours["mask_count"] / other["mask_count"])
                for key, _ in bins["excluded"]:
                    tally[(scope, group, key[0] if by_dataset else pa.pattern_count(key[3]), m)]["excluded"] += 1
    out = []
    for (scope, group, size, m), c in sorted(tally.items()):
        out.append({"scope": scope, "group": group, "dataset" if by_dataset else "size": size, "method": m,
                    "instances": sum(v for k, v in c.items() if k != "excluded"),
                    **{k: c.get(k, 0) for k in ("dominates", "dominated", "equal", "incomparable", "excluded")},
                    "median_saving": round(statistics.median(saved[(scope, group, size, m)]), 6)
                    if saved[(scope, group, size, m)] else ""})
    return out


def write_tsv(path, rows):
    with io.open(path, "w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run(machine, out_dir):
    import subprocess
    sha = subprocess.run(["git", "rev-parse", "--short=8", "HEAD"], cwd=ra.ROOT, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "src", "tools", "config"], cwd=ra.ROOT,
                           capture_output=True, text=True).stdout.strip()
    lines = ["commit %s, tree %s; command: python tools/lost_robustness.py --machine=%s --out %s"
             % (sha, "MODIFIED" if dirty else "clean", machine, os.path.relpath(out_dir, ra.ROOT))]
    with open(ra.NUMBERS, encoding="utf-8") as h:
        numbers = json.load(h)
    loaded_all = ra.reproduce(machine, numbers, lines.append)
    loaded = loaded_all[("SC3", "zero")]
    compared = check_full(loaded, numbers)
    lines.append("Full-data check: raw and Holm p of %d rows of table h2 recomputed, 0 differences." % compared)
    pd_rows, loo_rows, dom_rows = per_dataset(loaded), leave_one_out(loaded), dominance(loaded)
    os.makedirs(out_dir, exist_ok=True)
    write_tsv(os.path.join(out_dir, "per_dataset.tsv"), pd_rows)
    write_tsv(os.path.join(out_dir, "leave_one_out.tsv"), loo_rows)
    write_tsv(os.path.join(out_dir, "dominance.tsv"), dom_rows)
    write_tsv(os.path.join(out_dir, "dominance_dataset.tsv"), dominance(loaded, by_dataset=True))
    flips = [r for r in loo_rows if r["kept"] == "no"]
    lines.append("Per dataset: %d rows. Leave one out: %d rows, verdict changed in %d. Dominance: %d cells."
                 % (len(pd_rows), len(loo_rows), len(flips), len(dom_rows)))
    for r in flips:
        lines.append("  verdict changed: %(test)s %(method)s without %(left_out)s: %(verdict)s (full: %(full_verdict)s), "
                     "p_holm %(p_holm)s" % r)
    with io.open(os.path.join(out_dir, "report.txt"), "w", encoding="utf-8", newline="\n") as h:
        h.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


def self_test():
    def row(method, masks, lost):
        return {"mask_count": masks, "lost": lost, "method_key": method}
    ok = []
    ok.append(("fewer masks, same lost dominates", classify(row("o", 3, 2), row("b", 4, 2)) == "dominates"))
    ok.append(("same masks, more lost is dominated", classify(row("o", 3, 3), row("b", 3, 2)) == "dominated"))
    ok.append(("equal on both is equal", classify(row("o", 3, 2), row("b", 3, 2)) == "equal"))
    ok.append(("fewer masks, more lost is incomparable", classify(row("o", 2, 5), row("b", 4, 1)) == "incomparable"))
    ok.append(("excluded share above the threshold gives no conclusion", verdict(0.001, 0.2).startswith("no conclusion")))
    ok.append(("Holm p at alpha is not rejected", verdict(ALPHA, 0.0) == "not rejected"))
    for name, v in ok:
        print("%-4s %s" % ("OK" if v else "FAIL", name))
    print("self-test: %d/%d" % (sum(v for _, v in ok), len(ok)))
    return 0 if all(v for _, v in ok) else 2


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--machine", default="ADMIN-PC")
    ap.add_argument("--out", default=os.path.join(ra.RESULTS, "lost-robustness"))
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    try:
        return run(args.machine, args.out)
    except ra.Failed as e:
        print("FAILED: %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

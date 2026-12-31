# SPDX-License-Identifier: MIT
"""Sensitivity of the verdicts to the thresholds (preregistration section 43), from the stored results only (no new run).

    python tools/threshold_sensitivity.py --machine=ADMIN-PC --out DIR
    python tools/threshold_sensitivity.py --self-test

One threshold moves at a time over the grid of preregistration section 43.1. The rows, the pairing, the tests and the intervals are those of
tools/reopened_analysis.py and tools/lost_robustness.py; the groups are read again from the medians of the locked tables.
Before a replacement is read, the values in use must give back the locked group of every configuration, the tables h2 and h3
and the interval verdicts of results-invariant/paper_numbers.json; a difference stops the tool.

Written to DIR: groups.tsv (changes of group and of label), dominance.tsv, ratio_one_pattern.tsv, superiority.tsv,
ratio_verdicts.tsv, equivalence.tsv, summary.json and report.txt.

Exit status: 0 when every check passed, whatever the stop rule of preregistration section 43.3 says (it is printed and in summary.json);
1 when a check failed; 2 when the self-test fails.
"""
import argparse
import io
import json
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lost_robustness as lr  # noqa: E402
import preregistered_analysis as pa  # noqa: E402
import reopened_analysis as ra  # noqa: E402
import report_only  # noqa: E402

SCOPES = ("distinct", "repeated")
HIGH, LOW = pa.LOCKED.RHO_MAIN, pa.LOCKED.RHO_DEGENERATE
EFFECTIVE, DEGENERATE = pa.LOCKED.BETA_EFFECTIVE, pa.LOCKED.BETA_DEGENERATE
ABOVE, NEAR = pa.LOCKED.R_ABOVE_1, pa.LOCKED.R_NEAR_1
DELTA = pa.LOCKED.DELTA_L
HIGH_GRID, LOW_GRID = (0.15, 0.25, 0.30), (0.03, 0.10)
EFFECTIVE_GRID, DEGENERATE_GRID = (0.15, 0.25), (0.03, 0.10)
ABOVE_GRID, NEAR_GRID = (1.05, 1.10, 1.15, 1.20), (1.02, 1.05, 1.08)
RATIO_GRID = tuple((a, n) for a in ABOVE_GRID for n in NEAR_GRID if a > n and (a, n) != (ABOVE, NEAR))
DELTA_GRID = (0.01, 0.03)
MARGIN_GRID = (0.5, 1.5)
MIN_SHARE = 0.90                                   # preregistration section 43.3 (a)


# ---------------------------------------------------------------- the three rules with free thresholds

def group_of(rho, high=HIGH, low=LOW):
    return "main" if rho >= high else "degenerate" if rho <= low else "intermediate"


def label_of(beta, effective=EFFECTIVE, degenerate=DEGENERATE):
    return "effective" if beta >= effective else "degenerate" if beta <= degenerate else "between"


def zone(x, above=ABOVE, near=NEAR):
    return "more" if x >= above else "same" if x <= near else "no conclusion"


def letter(low, high, margin):
    return "E" if low > -margin and high < margin else "D" if low >= margin or high <= -margin else "?"


def regroup(table, high=HIGH, low=LOW):
    return {k: dict(v, group=group_of(v["rho_rep"], high, low)) for k, v in table.items()}


def test_with(rows, family, delta):
    """The superiority test of preregistration section 2 with a free margin: (methods supported, {method: (n, Holm p)}, exclusion share)."""
    raw, n = {}, {}
    excluded = total = 0
    for m in family:
        bins = pa.pair_up(rows, m, "lost_rel")
        used = len(bins["tested"]) + len(bins["baseline more"]) + len(bins["ours more"])
        total += used + len(bins["excluded"])
        excluded += len(bins["excluded"])
        d = [e[1] for e in bins["tested"]]
        n[m] = len(d)
        if len(d) >= 2:
            raw[m] = pa.wilcoxon_one_sided(d, delta)[1]
    holm = pa.holm(raw) if len(raw) >= 2 else dict(raw)
    share = excluded / total if total else 0.0
    kept = sorted(m for m, p in holm.items() if p < pa.LOCKED.ALPHA) if share <= pa.LOCKED.MAX_EXCLUDED_SHARE else []
    return kept, {m: (n[m], holm.get(m)) for m in family}, share


# ---------------------------------------------------------------- what one grouping gives

class Data:
    def __init__(self, machine, numbers, write):
        self.loaded = ra.reproduce(machine, numbers, write)[("SC3", "zero")]
        rows, stop = self.loaded
        self.table = {s: {k: dict(v, rho_rep=float(v["rho_rep_median"]), beta=float(v["beta_median"]))
                          for k, v in ra.groups_of("SC3", "zero", s).items() if k[0] not in report_only.NAMES}
                      for s in SCOPES}
        self.rows = {s: [r for r in ra.by_scope(rows, s) if r["dataset"] not in report_only.NAMES] for s in SCOPES}
        self.stop = {s: [r for r in ra.by_scope(stop, s) if r["dataset"] not in report_only.NAMES] for s in SCOPES}

    def pool(self, scope, m):
        return self.rows[scope] + (self.stop[scope] if m in ra.RIVALS else [])

    def main_rows(self, scope, groups, rivals):
        return ra.in_group(self.rows[scope] + (self.stop[scope] if rivals else []), groups, "main")

    def files_of(self, scope, m):
        return {(r["dataset"], r["gap"], r["sigma"]) for r in self.pool(scope, m) if r["method_key"] == m}

    def dominance(self, scope, groups):
        """{method: (dominates, instances)} on the main group of this grouping."""
        out = {}
        for m in ra.BASELINES + ra.RIVALS:
            bins = pa.pair_up(self.main_rows(scope, groups, m in ra.RIVALS), m, "lost_rel")
            pairs = [e for name in ("tested", "baseline more", "ours more") for e in bins[name]]
            out[m] = (sum(lr.classify(o, t) == "dominates" for _, _, o, t in pairs), len(pairs))
        return out

    def ratio_one(self, scope, groups, group):
        """{baseline: (n, median of |R|/|R|*)} with one sensitive pattern."""
        out = {}
        for m in ra.BASELINES:
            v = [r["mask_ratio"] for r in ra.ratio_rows(self.rows[scope], groups, scope, group, m)]
            out[m] = (len(v), float(np.median(v)) if v else None)
        return out

    def supported(self, scope, groups, delta=DELTA):
        out = {}
        for family, rivals in ((ra.BASELINES, False), (ra.RIVALS, True)):
            kept, info, _ = test_with(self.main_rows(scope, groups, rivals), family, delta)
            out.update({m: (m in kept,) + info[m] for m in family})
        return out


def names(result):
    return sorted(m for m, v in result.items() if v[0])


def check_base(data, numbers):
    """The values in use must give the locked groups, the table h2 and the medians and zones of the paper; returns counts."""
    checked = 0
    for s in SCOPES:
        for k, v in data.table[s].items():
            if group_of(v["rho_rep"]) != v["group"] or label_of(v["beta"]) != v["beta_group"]:
                raise ra.Failed("%s %s: the thresholds in use give %s, %s; the locked table has %s, %s"
                                % (s, k, group_of(v["rho_rep"]), label_of(v["beta"]), v["group"], v["beta_group"]))
            checked += 1
        got = data.supported(s, data.table[s])
        for r in numbers["tables"]["h2"]["rows"]:
            if r["scope"] != s:
                continue
            kept, n, p = got[r["method"]]
            if n != r["same"] or kept != (r["p_holm"] is not None and r["p_holm"] < pa.LOCKED.ALPHA):
                raise ra.Failed("superiority %s %s: %s here, the table h2 has n %d, p %s"
                                % (s, r["method"], (kept, n, p), r["same"], r["p_holm"]))
            for q, margin in (("lost", 0.02), ("supdist", 0.01)):
                want = {"equivalent": "E", "different beyond the margin": "D", "no conclusion": "?"}[r["eq_" + q]]
                if letter(r["hl_" + q][1], r["hl_" + q][2], margin) != want:
                    raise ra.Failed("equivalence %s %s %s: not the verdict of the table h2" % (s, r["method"], q))
            checked += 1
        for group in ("main", "degenerate"):
            got_ratio = data.ratio_one(s, data.table[s], group)
            for r in numbers["tables"]["h3"]["rows"]:
                if (r["scope"], r["group"]) == (s, group) and r["method"] in got_ratio:
                    if got_ratio[r["method"]][0] != r["n"] or round(got_ratio[r["method"]][1], 4) != r["median"]:
                        raise ra.Failed("ratio %s %s %s differs from the table h3" % (s, group, r["method"]))
                    checked += 1
    return checked


# ---------------------------------------------------------------- the grid

def by_groups(data):
    """Rows of the group part of the grid: changes, dominance, ratios with one pattern, superiority."""
    changes, dom, ratio, sup = [], [], [], []
    for high in (HIGH,) + HIGH_GRID:
        for s in SCOPES:
            groups = regroup(data.table[s], high=high)
            moved = sorted(k for k in groups if groups[k]["group"] != data.table[s][k]["group"])
            entered = [k for k in moved if groups[k]["group"] == "main"]
            ours = data.files_of(s, ra.OURS)
            without = [k for k in entered if any(k not in data.files_of(s, m) or k not in ours for m in ra.BASELINES + ra.RIVALS)]
            changes.append({"threshold": "rho_high", "value": high, "scope": s, "configurations": len(groups),
                            "changed": len(moved), "entered": len(entered), "left": len(moved) - len(entered),
                            "entered_without_file": len(without), "which": "; ".join("%s %s %d" % k for k in moved)})
            for m, (a, n) in data.dominance(s, groups).items():
                dom.append({"value": high, "scope": s, "method": m, "dominates": a, "instances": n,
                            "share": round(a / n, 6) if n else ""})
            for m, (n, med) in data.ratio_one(s, groups, "main").items():
                ratio.append({"threshold": "rho_high", "value": high, "scope": s, "method": m, "n": n,
                              "median": round(med, 6), "verdict": zone(med)})
            for m, (kept, n, p) in data.supported(s, groups).items():
                sup.append({"threshold": "rho_high", "value": high, "scope": s, "method": m, "n": n,
                            "p_holm": "%.4g" % p if p is not None else "", "supported": "yes" if kept else "no"})
    for low in (LOW,) + LOW_GRID:
        for s in SCOPES:
            groups = regroup(data.table[s], low=low)
            moved = sorted(k for k in groups if groups[k]["group"] != data.table[s][k]["group"])
            entered = [k for k in moved if groups[k]["group"] == "degenerate"]
            changes.append({"threshold": "rho_low", "value": low, "scope": s, "configurations": len(groups),
                            "changed": len(moved), "entered": len(entered), "left": len(moved) - len(entered),
                            "entered_without_file": sum(any(k not in data.files_of(s, m) for m in ra.BASELINES) for k in entered),
                            "which": "; ".join("%s %s %d" % k for k in moved)})
            for m, (n, med) in data.ratio_one(s, groups, "degenerate").items():
                ratio.append({"threshold": "rho_low", "value": low, "scope": s, "method": m, "n": n,
                              "median": round(med, 6) if med is not None else "", "verdict": zone(med) if med is not None else ""})
    for name, used, grid in (("beta_effective", EFFECTIVE, EFFECTIVE_GRID), ("beta_degenerate", DEGENERATE, DEGENERATE_GRID)):
        for value in (used,) + grid:
            for s in SCOPES:
                new = {k: label_of(v["beta"], *((value, DEGENERATE) if name == "beta_effective" else (EFFECTIVE, value)))
                       for k, v in data.table[s].items()}
                moved = sorted(k for k in new if new[k] != data.table[s][k]["beta_group"])
                changes.append({"threshold": name, "value": value, "scope": s, "configurations": len(new), "changed": len(moved),
                                "entered": sum(new[k] == name[5:] for k in moved), "left": sum(new[k] != name[5:] for k in moved),
                                "entered_without_file": "", "which": "; ".join("%s %s %d" % k for k in moved)})
    for delta in DELTA_GRID:
        for s in SCOPES:
            for m, (kept, n, p) in data.supported(s, data.table[s], delta).items():
                sup.append({"threshold": "delta_L", "value": delta, "scope": s, "method": m, "n": n,
                            "p_holm": "%.4g" % p if p is not None else "", "supported": "yes" if kept else "no"})
    return changes, dom, ratio, sup


def judged_intervals(numbers):
    import paper_numbers
    return [r for r in numbers["tables"]["ci"]["rows"] if paper_numbers.judged(r)]


def ratio_verdicts(intervals):
    """One row per judged interval and pair of thresholds; crossing: the interval leaves the zone of its median."""
    out = []
    for r in intervals:
        base = zone(r["median"])
        cross = lambda a, n: len({zone(r[k], a, n) for k in ("lo", "median", "hi")}) > 1
        for a, n in ((ABOVE, NEAR),) + RATIO_GRID:
            out.append({"test": r["test"], "scope": r["scope"], "group": r["group"], "method": r["method"],
                        "median": r["median"], "lo": r["lo"], "hi": r["hi"], "above": a, "near": n,
                        "verdict": zone(r["median"], a, n), "changed": "yes" if zone(r["median"], a, n) != base else "no",
                        "crosses": "yes" if cross(a, n) else "no",
                        "crossing_changed": "yes" if cross(a, n) != cross(ABOVE, NEAR) else "no"})
    return out


def equivalence(h2_rows):
    out = []
    for r in h2_rows:
        for q, margin in (("lost", pa.LOCKED.EQUIVALENCE_MARGIN["lost_rel"]), ("supdist", pa.LOCKED.EQUIVALENCE_MARGIN["sup_dist"])):
            _, lo, hi = r["hl_" + q]
            for f in (1.0,) + MARGIN_GRID:
                out.append({"scope": r["scope"], "method": r["method"], "measure": q, "margin": margin * f, "lo": lo, "hi": hi,
                            "letter": letter(lo, hi, margin * f),
                            "changed": "yes" if letter(lo, hi, margin * f) != letter(lo, hi, margin) else "no"})
    return out


def distinct_changed(rows, keys, field="changed"):
    """(units with at least one change, units): a unit is counted once however many replacements change it."""
    units = defaultdict(bool)
    for r in rows:
        units[tuple(r[k] for k in keys)] |= r[field] == "yes"
    return sum(units.values()), len(units)


def summarize(changes, dom, ratio, sup, verdicts, equiv):
    high = [r for r in changes if r["threshold"] == "rho_high" and r["value"] != HIGH]
    moved = {(r["scope"], w) for r in high for w in r["which"].split("; ") if w}
    supported = lambda th, v: {(r["scope"], r["method"]) for r in sup if (r["threshold"], r["value"]) == (th, v) and r["supported"] == "yes"}
    base = supported("rho_high", HIGH)
    zones = lambda th, v: {(r["scope"], r["method"]): r["verdict"] for r in ratio if (r["threshold"], r["value"]) == (th, v)}
    share = {v: min(r["share"] for r in dom if r["value"] == v and r["instances"]) for v in (HIGH,) + HIGH_GRID}
    lists = {("rho_high", v): supported("rho_high", v) for v in HIGH_GRID}
    lists.update({("delta_L", v): supported("delta_L", v) for v in DELTA_GRID})
    fmt = lambda x: sorted("%s %s" % k for k in x)
    stop = {"a_dominance_below_90": sorted(v for v in HIGH_GRID if share[v] < MIN_SHARE),
            "b_superiority_list": {"%s=%s" % k: {"gained": fmt(x - base), "lost": fmt(base - x)}
                                   for k, x in lists.items() if x != base},
            "c_ratio_one_pattern": {"rho_high=%s" % v: sorted("%s %s: %s -> %s" % (k + (zones("rho_high", HIGH)[k], z))
                                                              for k, z in zones("rho_high", v).items() if z != zones("rho_high", HIGH)[k])
                                    for v in HIGH_GRID if zones("rho_high", v) != zones("rho_high", HIGH)}}
    r_changed, r_n = distinct_changed(verdicts, ("test", "scope", "group", "method"))
    c_changed, _ = distinct_changed(verdicts, ("test", "scope", "group", "method"), "crossing_changed")
    e_changed, e_n = distinct_changed(equiv, ("scope", "method", "measure"))
    low_ok = {s: {str(v): all(r["median"] == 1.0 for r in ratio if (r["threshold"], r["value"], r["scope"]) == ("rho_low", v, s)
                              and r["n"]) for v in (LOW,) + LOW_GRID} for s in SCOPES}
    return {"group.n": sum(r["configurations"] for r in high if r["value"] == HIGH_GRID[0]), "group.changed": len(moved),
            "group.without_file": sum(r["entered_without_file"] for r in high), "dom.share.used": share[HIGH],
            "dom.share.min": min(share[v] for v in HIGH_GRID), "dom.share": {str(k): v for k, v in share.items()},
            "ratio.n": r_n, "ratio.changed": r_changed, "ratio.crossing_changed": c_changed,
            "equiv.n": e_n, "equiv.changed": e_changed, "low.every_median_one": low_ok,
            "superiority.used": fmt(base), "stop": stop, "stopped": any(stop.values())}


# ---------------------------------------------------------------- run

def compute(data, numbers):
    """The six tables of the grid, in the order of the files of DIR."""
    changes, dom, ratio, sup = by_groups(data)
    verdicts = ratio_verdicts(judged_intervals(numbers))
    equiv = equivalence(numbers["tables"]["h2"]["rows"])
    return changes, dom, ratio, sup, verdicts, equiv


def run(machine, out_dir):
    lines = ["command: python tools/threshold_sensitivity.py --machine=%s" % machine]
    with io.open(ra.NUMBERS, encoding="utf-8") as h:
        numbers = json.load(h)
    data = Data(machine, numbers, lines.append)
    lines.append("Values in use: %d groups, tests and medians rebuilt, 0 differences." % check_base(data, numbers))
    parts = compute(data, numbers)
    summary = summarize(*parts)
    os.makedirs(out_dir, exist_ok=True)
    for name, rows in zip(("groups", "dominance", "ratio_one_pattern", "superiority", "ratio_verdicts", "equivalence"), parts):
        lr.write_tsv(os.path.join(out_dir, name + ".tsv"), rows)
    with io.open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8", newline="\n") as h:
        h.write(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    lines.append(json.dumps(summary, indent=1, sort_keys=True))
    with io.open(os.path.join(out_dir, "report.txt"), "w", encoding="utf-8", newline="\n") as h:
        h.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


def self_test():
    ok = []
    t = lambda name, v: ok.append((name, bool(v)))
    t("a median equal to the threshold is in the high group", group_of(0.20) == "main" and group_of(0.25, high=0.25) == "main")
    t("just below leaves it", group_of(0.25, high=0.2500001) == "intermediate")
    t("a median equal to the low threshold is in the low group", group_of(0.05) == "degenerate" and group_of(0.04, low=0.03) == "intermediate")
    t("labels of beta", [label_of(x) for x in (0.2, 0.05, 0.1)] == ["effective", "degenerate", "between"])
    t("zones at the two thresholds", [zone(x) for x in (1.10, 1.05, 1.07)] == ["more", "same", "no conclusion"])
    t("letters", [letter(*x) for x in ((-.01, .01, .02), (.03, .05, .02), (.01, .03, .02))] == ["E", "D", "?"])
    t("an end on the margin is not inside it", letter(0.0, 0.02, 0.02) == "?" and letter(0.02, 0.05, 0.02) == "D")
    t("grid of ratio thresholds: nine pairs, none the pair in use", len(RATIO_GRID) == 9 and (ABOVE, NEAR) not in RATIO_GRID
      and all(a > n for a, n in RATIO_GRID))
    r = lambda med, lo, hi: {"test": "T", "scope": "s", "group": "main", "method": "m", "median": med, "lo": lo, "hi": hi}
    t("a ratio of 1.12 changes at 1.15", distinct_changed(ratio_verdicts([r(1.12, 1.11, 1.13)]), ("test", "method")) == (1, 1))
    t("a ratio of 1.50 never changes", distinct_changed(ratio_verdicts([r(1.5, 1.4, 1.6)]), ("test", "method")) == (0, 1))
    t("an interval end between the grid values is seen", distinct_changed(ratio_verdicts([r(1.5, 1.18, 1.6)]), ("test", "method"),
                                                                       "crossing_changed") == (1, 1))
    t("an equivalence that needs the whole margin changes at half", distinct_changed(equivalence(
        [{"scope": "s", "method": "m", "hl_lost": [0, .005, .015], "hl_supdist": [0, 0, .001]}]), ("method", "measure")) == (1, 2))

    def rows(diff, n=12):
        out = []
        for i in range(n):
            for m, lost in ((ra.OURS, 0.1), ("a", 0.1 + diff + i * 1e-4), ("b", 0.1)):
                out.append({"dataset": "d", "gap": "[0,1]", "sigma": 1, "sensitive_set": "[[%d, 0]]" % (i + 1), "method_key": m,
                            "mask_count": 3, "lost_rel": lost, "status": "", "hf": 0.0})
        return out
    t("a difference of 0.015 is supported at 0.01, not at 0.02", test_with(rows(0.015), ("a", "b"), 0.01)[0] == ["a"]
      and test_with(rows(0.015), ("a", "b"), 0.02)[0] == [])
    base = dict(changes=[{"threshold": "rho_high", "value": v, "scope": "s", "configurations": 2, "entered_without_file": 0,
                          "which": "x" if v == .25 else ""} for v in (HIGH,) + HIGH_GRID],
                dom=[{"value": v, "share": .95, "instances": 5} for v in (HIGH,) + HIGH_GRID],
                ratio=[{"threshold": "rho_high", "value": v, "scope": "s", "method": "a", "verdict": "more"} for v in (HIGH,) + HIGH_GRID],
                sup=[{"threshold": th, "value": v, "scope": "s", "method": "a", "supported": "yes"}
                     for th, v in [("rho_high", v) for v in (HIGH,) + HIGH_GRID] + [("delta_L", v) for v in DELTA_GRID]],
                verdicts=[], equiv=[])
    def planted(part, i, field, value):
        c = dict(base, **{part: [dict(x) for x in base[part]]})
        c[part][i][field] = value
        return summarize(**c)
    t("no change: no stop", not summarize(**base)["stopped"])
    t("(a) dominance of 0.89 stops", planted("dom", 2, "share", .89)["stop"]["a_dominance_below_90"] == [0.25])
    t("(b) a method lost at a margin stops", planted("sup", 5, "supported", "no")["stop"]["b_superiority_list"])
    t("(c) a ratio verdict stops", planted("ratio", 3, "verdict", "same")["stop"]["c_ratio_one_pattern"])
    for name, v in ok:
        print("%-4s %s" % ("OK" if v else "FAIL", name))
    print("self-test: %d/%d" % (sum(v for _, v in ok), len(ok)))
    return 0 if all(v for _, v in ok) else 2


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--machine", default="ADMIN-PC")
    ap.add_argument("--out", default=os.path.join(ra.RESULTS, "threshold-sensitivity"))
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

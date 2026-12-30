#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exposure: which sensitive patterns are frequent again in the released database.

    python tools/exposure.py [--machine=ADMIN-PC] [--json=FILE]
    python tools/exposure.py --self-test

Reads the files of batches g9-expose-* (EXPOSE, EXPOSEX) and g9-gaps-g, -2x, -4x (SC3GAPSX) of tools/campaign.py and
computes what preregistration sections 24.1, 24.2 and 29 list:
    published   the methods of the literature as published count the sequences that contain a pattern; share of sensitive
                patterns whose non-overlapping support after masking is still at least sigma, the threshold curve, and
                the share under wider gaps of the recipient
    amplify     sup_NO / sup_seq of the sensitive patterns on the original database
    deletion    share of sensitive patterns at least sigma once the masked events are deleted
    items       the scenario on the check-ins: every frequent pattern with a pharmacy or a medical center

One split was added after the rows had been read, because the unfavourable reading comes first: a pattern contained in
fewer than sigma sequences before hiding is already hidden by the count of these methods, which then change nothing for
it. The share is therefore also given on the patterns contained in at least sigma sequences ("reached").

protein_sdb1 shares most of its sequences with protein_sdb4 and is left out of every share, as in the tests; the event
logs added in the revision are reported apart. Exit code 1 when a cell has no file or a check fails.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import campaign  # noqa: E402
import preregistered_analysis as pa  # noqa: E402
import seq_minimum as seq  # noqa: E402

REPO = HERE.parent
PUBLISHED = ("hha-original", "dbsh-original", "sbsh-original-r1", "sbsh-original-rmax")
OURS = "cut-hide-rw-ls"
CURVE = (1, 1.25, 1.5, 2, 3, 4)
WIDER = ("gplus1", "2gplus", "inf")
RESAMPLES, SEED = 10000, 2026
MAIN = ("g9-expose-s1", "g9-expose-s5", "g9-expose-s10", "g9-expose-s20")
GAPS = (("declared", "g9-gaps-g"), ("2x", "g9-gaps-2x"), ("4x", "g9-gaps-4x"))


class Broken(Exception):
    pass


def cells_with_rows(root, batch, files, scenario=None):
    """(cell options, rows of its file) for every cell of a batch; scenario names a sister file of the same run."""
    for c in campaign.batch_cells(root, batch):
        path = campaign.is_done(c, files)
        if path is None:
            raise Broken("no complete file for %s of %s" % (campaign.label(c), batch))
        path = Path(path)
        if scenario:
            path = path.with_name(path.name.replace(c["scenario"] + "_", scenario + "_", 1))
            if not path.is_file():
                raise Broken("no %s file next to %s" % (scenario, campaign.label(c)))
        yield dict(c["options"]), seq.rows_of(path)


def pattern_rows(options, rows, name):
    """The method rows of one EXPOSE cell as records, each checked against its own columns."""
    sigma, out = int(options["sigma"]), []
    for r in rows:
        if r["method_key"] == "none":
            continue
        if r["status"]:
            out.append({"method": r["method_key"], "excluded": True})
            continue
        before, seqs, after = int(r["sup_no_before"]), int(r["sup_seq_before"]), int(r["sup_no_after"])
        wide = [int(r["sup_no_after_" + w]) for w in WIDER]
        if [after] + wide != sorted([after] + wide):
            raise Broken("%s: a wider gap lowers the support of %s after %s" % (name, r["pattern"], r["method_key"]))
        if (r["exposed"] == "1") != (after >= sigma):
            raise Broken("%s: column exposed of %s disagrees with its support" % (name, r["pattern"]))
        if r["method_key"] in PUBLISHED and r["hidden_by_sequence_count"] != "1":
            raise Broken("%s: %s leaves %s in at least sigma sequences" % (name, r["method_key"], r["pattern"]))
        if before < sigma:
            raise Broken("%s: the sensitive pattern %s is not frequent" % (name, r["pattern"]))
        out.append({"method": r["method_key"], "excluded": False, "dataset": pa.dataset_name(r["dataset"]),
                    "gap": r["gap"], "sigma": sigma, "set": r["sensitive_set"], "pattern": r["pattern"],
                    "before": before, "seqs": seqs, "after": after, "seqs_after": int(r["sup_seq_after"]),
                    "wide": wide, "masks": int(r["mask_count"])})
    if not out:
        raise Broken("%s: no method row" % name)
    return out


def interval(records):
    """Percentile interval of the share exposed; sensitive sets resampled within their dataset."""
    sets = defaultdict(lambda: [0, 0])
    for r in records:
        s = sets[r["dataset"], r["gap"], r["sigma"], r["set"]]
        s[0] += r["after"] >= r["sigma"]
        s[1] += 1
    rng, up, down = np.random.default_rng(SEED), 0, 0
    for dataset in sorted({k[0] for k in sets}):
        a = np.array([v for k, v in sorted(sets.items()) if k[0] == dataset])
        pick = rng.integers(0, len(a), size=(RESAMPLES, len(a)))
        up, down = up + a[pick, 0].sum(axis=1), down + a[pick, 1].sum(axis=1)
    lo, hi = np.percentile(up / down, [2.5, 97.5])
    return float(lo), float(hi)


def shares(records):
    """Counts of one group of records (one method)."""
    n = len(records)
    if not n:
        raise Broken("a share over no pattern")
    reached = [r for r in records if r["seqs"] >= r["sigma"]]
    back = lambda rs, c=1: sum(r["after"] >= c * r["sigma"] for r in rs)
    lo, hi = interval(records)
    out = {"patterns": n, "sets": len({(r["dataset"], r["gap"], r["sigma"], r["set"]) for r in records}),
           "exposed": back(records), "share": back(records) / n, "lo": lo, "hi": hi,
           "reached": len(reached), "reached_exposed": back(reached),
           "reached_share": back(reached) / len(reached) if reached else None,
           "curve": {str(c): back(records, c) / n for c in CURVE},
           "wide": {w: sum(r["wide"][k] >= r["sigma"] for r in records) / n for k, w in enumerate(WIDER)}}
    return out


def published(groups):
    out = []
    for (part, scope, size), records in sorted(groups.items(), key=str):
        for m in PUBLISHED:
            mine = [r for r in records if r["method"] == m]
            kept = [r for r in mine if not r["excluded"]]
            out.append(dict(shares(kept), part=part, scope=scope, size=size, method=m,
                            excluded=len(mine) - len(kept)))
    return out


def quartiles(values):
    q = np.percentile(values, [25, 50, 75])
    return [float(x) for x in q]


def amplification(groups):
    """sup_NO / sup_seq per dataset and scope on the sets of one pattern; every method row repeats it, so one is read."""
    values = defaultdict(list)
    for (part, scope, size), records in groups.items():
        if size == "1":
            for r in records:
                if r["method"] == PUBLISHED[0] and not r["excluded"]:
                    values[part, scope, r["dataset"]].append(r["before"] / r["seqs"])
    out = []
    for (part, scope, dataset), v in sorted(values.items()):
        q1, median, q3 = quartiles(v)
        out.append({"part": part, "scope": scope, "dataset": dataset, "patterns": len(v), "q1": q1, "median": median,
                    "q3": q3, "largest": max(v)})
    return out


def contained(inner, outer):
    value = lambda g: [float("inf") if x == "inf" else int(x) for x in g.strip("[]").split(",")]
    (a, b), (c, d) = value(inner), value(outer)
    return c <= a and b <= d


def deletion_cell(options, rows, name, count, checked):
    """Adds one SC3GAPSX cell to count[hide, method] and to the check that a hidden pattern stays hidden under every
    constraint inside the one it was hidden under."""
    sigma = int(options["sigma"])
    for r in rows:
        if r["status"] or r["row"] not in ("masked", "deleted"):
            continue
        at_least = int(r["sup_no_after"]) >= sigma
        if r["row"] == "masked":
            if contained(r["constraint"], r["hide_gap"]):
                checked["compared"] += 1
                if at_least:
                    raise Broken("%s: %s is frequent under %s though hidden under %s by %s"
                                 % (name, r["pattern"], r["constraint"], r["hide_gap"], r["method_key"]))
        elif r["constraint"] == r["gap"]:
            c = count[r["method_key"]]
            c["patterns"] += 1
            c["back"] += at_least


def run(root, machine):
    files = campaign.result_files(root, machine)
    groups, items, checks = defaultdict(list), [], Counter()
    for batch in MAIN + ("g9-expose-new", "g9-expose-medical"):
        for options, rows in cells_with_rows(root, batch, files):
            name = "%s %s" % (batch, Path(options["dataset"]).stem)
            records = pattern_rows(options, rows, name)
            checks["cells"] += 1
            checks["rows"] += len(records)
            if batch == "g9-expose-medical":
                items += records
            elif Path(options["dataset"]).stem not in pa.LOCKED.REPORT_ONLY:
                groups["added" if batch == "g9-expose-new" else "main", options["patternKind"],
                       options["sensitiveSize"]] += records
        for options, rows in cells_with_rows(root, batch, files, "EXPOSEX"):
            for r in rows:
                if r["method_key"] in PUBLISHED and not r["status"]:
                    checks["own count"] += 1
                    if int(r["still_seq_frequent"]):
                        raise Broken("%s: %s does not hide by its own count" % (options["dataset"], r["method_key"]))
    for (part, scope, size), records in list(groups.items()):
        if size != "all":
            groups[part, scope, "all"] += records
    deleted = []
    for hide, batch in GAPS:
        count = defaultdict(lambda: defaultdict(Counter))
        for options, rows in cells_with_rows(root, batch, files, "SC3GAPSX"):
            if Path(options["dataset"]).stem not in pa.LOCKED.REPORT_ONLY:
                deletion_cell(options, rows, batch, count[options["patternKind"]], checks)
        for scope, methods in sorted(count.items()):
            for m, c in sorted(methods.items()):
                deleted.append({"hide": hide, "scope": scope, "method": m, "patterns": c["patterns"], "back": c["back"],
                                "share": c["back"] / c["patterns"]})
    if not checks["compared"] or not checks["own count"]:
        raise Broken("a check compared nothing: %s" % dict(checks))
    return {"checks": dict(checks), "published": published(groups), "amplification": amplification(groups),
            "deletion": deleted,
            "items": [{k: r[k] for k in ("method", "gap", "sigma", "pattern", "before", "seqs", "after", "seqs_after",
                                         "masks")} for r in items if not r["excluded"]]}


def show(d, write=print):
    write("checks: %s" % d["checks"])
    for r in d["published"]:
        write("%-5s %-8s |S| %-3s %-18s %5d patterns of %4d sets, %d excluded: at least sigma %5d (%.3f [%.3f, %.3f]); "
              "of %5d in at least sigma sequences %5d (%s); >= 2 sigma %.3f; G=g+1 %.3f, 2g+ %.3f, inf %.3f"
              % (r["part"], r["scope"], r["size"], r["method"], r["patterns"], r["sets"], r["excluded"], r["exposed"],
                 r["share"], r["lo"], r["hi"], r["reached"], r["reached_exposed"],
                 "-" if r["reached_share"] is None else "%.3f" % r["reached_share"], r["curve"]["2"],
                 r["wide"]["gplus1"], r["wide"]["2gplus"], r["wide"]["inf"]))
    for r in d["amplification"]:
        write("sup_NO/sup_seq %-5s %-8s %-16s %4d patterns: %.2f [%.2f, %.2f], largest %.1f"
              % (r["part"], r["scope"], r["dataset"], r["patterns"], r["median"], r["q1"], r["q3"], r["largest"]))
    for r in d["deletion"]:
        write("deleted, hidden under %-8s %-8s %-16s %4d of %4d at least sigma under the declared gap (%.3f)"
              % (r["hide"], r["scope"], r["method"], r["back"], r["patterns"], r["share"]))
    for r in d["items"]:
        write("items %s %-18s %-16s sup_NO %5d -> %5d, sequences %4d -> %4d, sigma %d, masks %d" % (
            r["gap"], r["method"], r["pattern"], r["before"], r["after"], r["seqs"], r["seqs_after"], r["sigma"], r["masks"]))


def self_test():
    results = []

    def case(name, ok):
        results.append(bool(ok))
        print("%-100s %s" % (name, "ok" if ok else "FAILED"))

    def broken(fn):
        try:
            fn()
        except Broken:
            return True
        return False

    def row(**edit):
        r = dict(dataset="datasets/a.txt", gap="[0,1]", sigma="10", sensitive_set="[[1]]", method_key="hha-original",
                 pattern="[1]", sup_no_before="30", sup_seq_before="12", sup_no_after="20", sup_seq_after="9",
                 hidden_by_sequence_count="1", exposed="1", mask_count="3", status="", sup_no_after_gplus1="20",
                 sup_no_after_2gplus="21", sup_no_after_inf="25")
        r.update(edit)
        return r

    options = {"sigma": "10"}
    read = lambda *rows: pattern_rows(options, list(rows), "t")
    a = read(row(), row(pattern="[2]", sup_seq_before="8", sup_no_after="12"), row(pattern="[3]", sup_no_after="9", exposed="0"))
    s = shares(a)
    case("shares counted by hand", (s["patterns"], s["exposed"], s["reached"], s["reached_exposed"]) == (3, 2, 2, 1)
         and s["curve"]["2"] == 1 / 3 and s["sets"] == 1 and s["wide"]["gplus1"] == 1)
    case("one set gives an interval of width zero", s["lo"] == s["hi"] == s["share"])
    case("a support exactly at sigma counts as exposed", shares(read(row(sup_no_after="10")))["exposed"] == 1)
    case("a support one below sigma does not", shares(read(row(sup_no_after="9", exposed="0")))["exposed"] == 0)
    case("a column exposed that disagrees with the support is refused", broken(lambda: read(row(exposed="0"))))
    case("a wider gap with a smaller support is refused", broken(lambda: read(row(sup_no_after_2gplus="19"))))
    case("a method that does not hide by its own count is refused", broken(lambda: read(row(hidden_by_sequence_count="0"))))
    case("a sensitive pattern below sigma before hiding is refused", broken(lambda: read(row(sup_no_before="9", sup_no_after="9", exposed="0"))))
    case("a stopped run is excluded, not counted", read(row(status="OT"))[0]["excluded"])
    case("a share over nothing is refused", broken(lambda: shares([])))
    case("a cell without a method row is refused", broken(lambda: read(row(method_key="none"))))
    case("containment of constraints", contained("[0,1]", "[0,3]") and contained("[0,3]", "[0,inf]")
         and not contained("[0,3]", "[0,1]") and not contained("[0,inf]", "[0,3]") and not contained("[0,3]", "[1,3]"))
    x = lambda **e: dict(dict(status="", row="masked", sup_no_after="9", constraint="[0,1]", gap="[0,1]", hide_gap="[0,2]",
                              method_key="hha", pattern="[1]"), **e)
    count, checked = defaultdict(Counter), Counter()
    deletion_cell(options, [x(), x(constraint="[0,3]", sup_no_after="15"), x(row="deleted", sup_no_after="11"),
                            x(row="deleted", constraint="[0,2]", sup_no_after="11")], "t", count, checked)
    case("deletion counted under the declared gap alone; a constraint outside the hidden one is not compared",
         count["hha"] == Counter(patterns=1, back=1) and checked["compared"] == 1)
    case("a hidden pattern frequent under a constraint inside the hidden one is refused",
         broken(lambda: deletion_cell(options, [x(sup_no_after="10")], "t", count, checked)))
    files = campaign.result_files(REPO, "ADMIN-PC")
    first = campaign.batch_cells(REPO, MAIN[0])[0]
    gone = [f for f in files if f[0] != campaign.is_done(first, files)]
    case("a missing file of a cell is refused", broken(lambda: list(cells_with_rows(REPO, MAIN[0], gone))))
    print("self-test: %d/%d" % (sum(results), len(results)))
    return 0 if all(results) else 1


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    options = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    if set(options) - {"machine", "json"} or len(options) != len(argv):
        print(__doc__)
        return 2
    try:
        d = run(REPO, options.get("machine", "ADMIN-PC"))
    except Broken as problem:
        print("FAIL " + str(problem))
        return 1
    show(d)
    if "json" in options:
        Path(options["json"]).write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

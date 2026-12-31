# SPDX-License-Identifier: MIT
"""CUT-HIDE against FPH, DBPH and SSPH of Zhao et al. (2025) under HIDE-SEQ with r = 1 (scenario SC4Z).

    python tools/zhao_comparison.py report [--machine=ADMIN-PC] [--counts=dev]
    python tools/zhao_comparison.py --self-test

The analysis fixed in the preregistration, sections 24.3 and 24.4 with the amendments of sections 30, 31 and 35:
  masks   per scope and number of sensitive patterns, the instances on which CUT-HIDE uses fewer, as many and more masks,
          and both totals (descriptive);
  Lost    the same for the lost patterns, and, per scope with the sizes pooled, the test of non-inferiority: d =
          Lost_rel(method) - Lost_rel(CUT-HIDE) on every instance, H1: median d > -delta_L, one-sided Wilcoxon signed-rank
          with Pratt's zeros, Holm over the four keys (SSPH-watched, on the one-pattern cells of the main comparison only,
          is a member of the family and of nothing else). The datasets added in the revision are tested apart.
CUT-HIDE is the row of cut-hide-rw-ls with one pattern and, with five, the row of cut-hide in the count files of
tools/seq_minimum.py (the per-sequence minimum, preregistration section 35).

Preregistration section 31: a row whose time in the cell log exceeds the limit of its run counts as stopped, whatever its status. The log
line of every row that is read must exist and must state the masks and the Lost of the row. A stopped run drops the pair
and is counted. A family in which more than the locked share of the pairs is dropped has no verdict.
"""
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import campaign  # noqa: E402
import report_only  # noqa: E402
import no_mining  # noqa: E402
import preregistered_analysis as pa  # noqa: E402
import seq_minimum as seq  # noqa: E402
from seq_minimum import Broken  # noqa: E402

REPO = HERE.parent
METHODS = ("fph", "dbph", "ssph")
WATCHED = "ssph-watched"
FAMILY = METHODS + (WATCHED,)
GROUP = {"g9-seq1-s1": "main", "g9-seq1-s5": "main", "g9-seq1-new": "new"}
GENERATIONS = ("9", "11")
LINE = re.compile(r"^set (\d+)\s+(fph|dbph|ssph|ssph-watched)\s+\|R\|\s*(\d+)\s+lost\s+(\d+) .*?\s([\d.]+) s$")
DELTA = pa.LOCKED.DELTA_L


def log_index(root, machine):
    """Result file name -> log of the cell, over the ledgers of the generations that ran SC4Z."""
    out = {}
    for g in GENERATIONS:
        path = root / "results-invariant" / ("campaign_%s_g%s" % (machine, g)) / "cells.tsv"
        lines = path.read_text(encoding="utf-8").splitlines()
        head = lines[0].split("\t")
        for line in lines[1:]:
            row = dict(zip(head, line.split("\t")))
            if row["outcome"] == "done" and row["batch"].split("-", 1)[1].startswith("seq1"):
                out[row["result_files"]] = root / row["log"]
    return out


def log_times(text):
    """(index of the set, method) -> (masks, Lost, seconds) of one cell log."""
    out = {}
    for line in text.replace("\r", "").split("\n"):
        m = LINE.match(line)
        if m:
            key = (int(m.group(1)), m.group(2))
            if key in out:
                raise Broken("two log lines of set %d, %s" % key)
            out[key] = (int(m.group(3)), int(m.group(4)), float(m.group(5)))
    return out


def stop_late(name, rows, times, limit):
    """The rows with those past the limit marked OT (preregistration section 31); refuses a row its log does not confirm."""
    order, late = {}, 0
    for r in rows:
        order.setdefault(r["sensitive_set"], len(order))
    out = []
    for r in rows:
        if r["method_key"] in FAMILY and not r["status"]:
            seen = times.get((order[r["sensitive_set"]], r["method_key"]))
            if seen is None:
                raise Broken("%s: set %d, %s: no time in the cell log" % (name, order[r["sensitive_set"]], r["method_key"]))
            if seen[:2] != (int(r["mask_count"]), int(r["lost"])):
                raise Broken("%s: set %d, %s: the log states %d masks and Lost %d, the row %s and %s" % (
                    name, order[r["sensitive_set"]], r["method_key"], seen[0], seen[1], r["mask_count"], r["lost"]))
            if seen[2] > limit:
                r, late = dict(r, status="OT"), late + 1
        out.append(r)
    return out, late


def pairs_of(name, rows, ours_key, watched):
    """One record per instance and method of the family; a stopped side leaves the record without values."""
    out = []
    for key, methods in seq.by_instance(rows).items():
        ours = methods.get(ours_key)
        if ours is None:
            raise Broken("%s: set %s has no row of %s" % (name, key, ours_key))
        for m in METHODS + ((WATCHED,) if watched else ()):
            other = methods.get(m)
            if other is None:
                raise Broken("%s: set %s has no row of %s" % (name, key, m))
            stopped = bool(ours["status"] or other["status"])
            if not stopped and ours["frequent_before"] != other["frequent_before"]:
                raise Broken("%s: set %s: another number of frequent patterns for %s" % (name, key, m))
            if not stopped and float(ours["hf"]) != 0:
                raise Broken("%s: set %s is not hidden" % (name, key))
            out.append({"method": m, "stopped": stopped,
                        "masks": None if stopped else (int(ours["mask_count"]), int(other["mask_count"])),
                        "lost": None if stopped else (int(ours["lost"]), int(other["lost"])),
                        "d": None if stopped else float(other["lost_rel"]) - float(ours["lost_rel"])})
    return out


def load(root, machine, counts):
    files, counted = campaign.result_files(root, machine), campaign.result_files(root, counts)
    logs, records, info = log_index(root, machine), [], Counter()
    for batch, group in GROUP.items():
        for c in report_only.cells(campaign.batch_cells(root, batch)):
            options = dict(c["options"])
            size, scope, name = int(options["sensitiveSize"]), options["patternKind"], batch + " " + seq.label(c)
            path = campaign.is_done(c, files)
            if path is None:
                raise Broken("no official file for %s" % name)
            path = Path(path)
            log = logs.get(path.name)
            if log is None or not log.is_file():
                raise Broken("%s: no cell log of %s" % (name, path.name))
            rows, late = stop_late(name, seq.rows_of(path), log_times(log.read_text(encoding="utf-8")),
                                   float(options["timeLimit"]))
            ours = "cut-hide-rw-ls"
            if size > 1:
                new = campaign.is_done(seq.rerun_cell(c), counted)
                if new is None:
                    raise Broken("no count file of the per-sequence minimum for %s" % name)
                ours = "cut-hide"
                rows = ([r for r in rows if not r["method_key"].startswith("cut-hide")]
                        + [r for r in seq.rows_of(new) if r["method_key"] == ours])
            info["cells"] += 1
            info["late"] += late
            for p in pairs_of(name, rows, ours, batch == "g9-seq1-s1"):
                records.append(dict(p, group=group, scope=scope, size=size))
                if group == "new" and p["method"] == METHODS[0]:
                    info["added", Path(options["dataset"]).stem, size] += 1
    return records, info


def compare(records):
    """(size, scope or 'both', method) -> counts and totals."""
    out = defaultdict(Counter)
    for r in records:
        if r["method"] == WATCHED:
            continue
        for scope in (r["scope"], "both"):
            t = out[r["size"], scope, r["method"]]
            t["instances"] += 1
            if r["stopped"]:
                t["stopped"] += 1
                continue
            t["n"] += 1
            for what in ("masks", "lost"):
                a, b = r[what]
                t[what, "ours"] += a
                t[what, "other"] += b
                t[what, "fewer" if a < b else "equal" if a == b else "more"] += 1
    return dict(out)


def tests(records):
    """(group, scope) -> method -> the test of non-inferiority in Lost, Holm over the keys present."""
    out = {}
    for group in ("main", "new"):
        for scope in ("distinct", "repeated"):
            mine = [r for r in records if r["group"] == group and r["scope"] == scope]
            family = {}
            for m in FAMILY:
                d = [r["d"] for r in mine if r["method"] == m and not r["stopped"]]
                if d:
                    _, p, effect, n, zeros = pa.wilcoxon_one_sided(d, -DELTA)
                    family[m] = {"n": n, "median": statistics.median(d), "p": p}
            if not family:
                continue
            adjusted = pa.holm({m: v["p"] for m, v in family.items()})
            # The share of dropped pairs is taken over the three published methods; SSPH-watched is reported apart.
            published = [r for r in mine if r["method"] in METHODS]
            share = sum(r["stopped"] for r in published) / len(published)
            for m, v in family.items():
                v["p_holm"] = adjusted[m]
                v["stopped"] = sum(r["stopped"] for r in mine if r["method"] == m)
                v["verdict"] = ("no conclusion (exclusions)" if share > pa.LOCKED.MAX_EXCLUDED_SHARE else
                                "non-inferior" if adjusted[m] < pa.LOCKED.ALPHA else "not shown")
            out[group, scope] = family
    return out


def report(root, machine, counts, write=print):
    records, info = load(root, machine, counts)
    table, tested = compare(records), tests(records)
    write("%d cells; %d rows past the time limit in the cell log and without a status, counted as stopped" % (info["cells"], info["late"]))
    for (size, scope, m), t in sorted(table.items()):
        write("|S|=%d %-9s %-5s instances %4d stopped %3d | masks %d vs %d: fewer %d, equal %d, more %d | Lost %d vs %d: "
              "fewer %d, equal %d, more %d" % ((size, scope, m, t["instances"], t["stopped"]) + tuple(
                  t[w, k] for w in ("masks", "lost") for k in ("ours", "other", "fewer", "equal", "more"))))
    for (group, scope), family in sorted(tested.items()):
        for m, v in family.items():
            write("test %-5s %-9s %-13s n %4d stopped %3d  median d %+.4f  p %.3g  Holm %.3g  %s"
                  % (group, scope, m, v["n"], v["stopped"], v["median"], v["p"], v["p_holm"], v["verdict"]))
    return {"table": table, "tests": tested, "info": info}


def self_test():
    results = []

    def case(name, ok):
        results.append(bool(ok))
        print("%-100s %s" % (name, "ok" if ok else "FAILED"))

    def row(key, s="[[1, 2]]", masks=5, lost=3, rel=0.10, status="", frequent="50", hf="0.000000"):
        return dict(method_key=key, sensitive_set=s, mask_count=str(masks), lost=str(lost), lost_rel=str(rel), status=status,
                    frequent_before=frequent, hf=hf)

    def refused(go):
        try:
            go()
        except Broken:
            return True
        return False

    log = ("set 0  fph                                |R|    6  lost    4 (0.1300)  supDist 0.0039  0.1 s\r\n"
           "set 0  dbph                               |R|    5  lost    3 (0.1000)  supDist 0.0067  0.0 s\n"
           "set 0  ssph                               |R|    7  lost    2 (0.0700)  supDist 0.0067  1800.1 s\n")
    rows = [row("cut-hide"), row("fph", masks=6, lost=4, rel=0.13), row("dbph"), row("ssph", masks=7, lost=2, rel=0.07)]
    times = log_times(log)
    marked, late = stop_late("cell", rows, times, 1800.0)
    case("the log lines are read, with either line end", len(times) == 3 and times[0, "ssph"] == (7, 2, 1800.1))
    case("a row past the limit counts as stopped, the others do not",
         late == 1 and [r["status"] for r in marked] == ["", "", "", "OT"])
    case("a row at the limit is kept", stop_late("cell", rows, {**times, (0, "ssph"): (7, 2, 1800.0)}, 1800.0)[1] == 0)
    case("a row without a log line is refused",
         refused(lambda: stop_late("cell", rows, {k: v for k, v in times.items() if k[1] != "dbph"}, 1800.0)))
    case("a log line with other masks is refused", refused(lambda: stop_late("cell", rows, {**times, (0, "fph"): (9, 4, 0.1)}, 1800.0)))
    case("a log line with another Lost is refused", refused(lambda: stop_late("cell", rows, {**times, (0, "fph"): (6, 5, 0.1)}, 1800.0)))
    case("two log lines of one run are refused", refused(lambda: log_times(log + log.split("\r\n")[0] + "\n")))
    recs = [dict(p, group="main", scope="distinct", size=5) for p in pairs_of("cell", marked, "cut-hide", False)]
    t = compare(recs)
    case("fewer, equal and stopped are counted in their places",
         t[5, "distinct", "fph"]["masks", "fewer"] == 1 and t[5, "both", "dbph"]["masks", "equal"] == 1
         and t[5, "distinct", "ssph"]["stopped"] == 1 and t[5, "distinct", "ssph"]["n"] == 0)
    case("the difference is the other method minus CUT-HIDE", abs(recs[0]["d"] - 0.03) < 1e-12)
    case("a set without a method is refused", refused(lambda: pairs_of("cell", rows[:3], "cut-hide", False)))
    case("a set that is not hidden is refused", refused(lambda: pairs_of("cell", [row("cut-hide", hf="0.5")] + rows[1:], "cut-hide", False)))
    case("another number of frequent patterns is refused",
         refused(lambda: pairs_of("cell", [row("cut-hide", frequent="51")] + rows[1:], "cut-hide", False)))

    def family(d, stopped=0):
        return [{"method": m, "group": "main", "scope": "distinct", "size": 1, "stopped": k < stopped, "masks": (1, 1),
                 "lost": (1, 1), "d": d + 0.0001 * k} for m in METHODS for k in range(40)]
    case("equal losses are non-inferior", tests(family(0.0))["main", "distinct"]["fph"]["verdict"] == "non-inferior")
    case("losses worse by twice the margin are not", tests(family(-2 * DELTA))["main", "distinct"]["fph"]["verdict"] == "not shown")
    case("too many stopped pairs leave no verdict",
         tests(family(0.0, stopped=5))["main", "distinct"]["fph"]["verdict"].startswith("no conclusion"))
    print("self-test: %d/%d" % (sum(results), len(results)))
    return 0 if all(results) else 1


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    options = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    if [a for a in argv if not a.startswith("--")] != ["report"] or set(options) - {"machine", "counts"}:
        print(__doc__)
        return 2
    try:
        report(REPO, options.get("machine", no_mining.OFFICIAL), options.get("counts", no_mining.COUNTS))
    except Broken as problem:
        print("FAIL " + str(problem))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

# SPDX-License-Identifier: MIT
"""Summarise the running times of batches g10-steps, g13-steps-seq5 and g14-steps-* (SC6STEPS; preregistration
sections 24.5, 28, 34, 36 and 40).

    python tools/timing_table.py [--machine=NAME] [--dir=DIR] [--out FILE] [--closure=RULE]
    python tools/timing_table.py --self-test

Reads the SC6STEPS_*.csv files of one machine at the top level of DIR/results (default: the repository). The files of
five problems are never pooled; each is a block of its own:

    main     HIDE-DB on the configurations of the main comparison: the timing table of the paper
    new      HIDE-DB on the event logs added in the revision (config/configuration_groups_new*.tsv)
    seq1     HIDE-SEQ with r = 1 and one sensitive pattern, with the methods of Zhao et al.
    seq5     HIDE-SEQ with r = 1 and five sensitive patterns; CUT-HIDE runs under the key cut-hide there, with the
             minimum of each sequence, next to its earlier rule cut-hide-seq-greedy
    unmined  HIDE-DB, the files that hold cut-hide-uniform (generation 14): CUT-HIDE without F_sigma(D) is the method the
             others are compared with, next to CUT-HIDE with it, HHA and DBSH, and the four that delete the events

One warm-up run is followed by three timed runs. The time of a method on a sensitive set is the median of its timed runs;
a line of the table is the median of these times over the sets of a pattern kind and set size. The mining of
F_sigma(D), the preprocessing shared by the methods marked *, is timed once per cell on rows of its own and never added
to a method. A comparison is given in two readings, both the median over the sets of a ratio taken on one set: "ours/it",
the methods alone, and "with mining", where the median mining time of the cell is added to each side that reads
F_sigma(D). The second is the reading unfavourable to CUT-HIDE. For CUT-HIDE each step is given as its share of the summed time of all sets, and as the median time.

Checks that stop the run with exit status 1, each with the number of rows it covered:
  - every file starts with the mining rows, as many as there are timed runs;
  - every finished method has the same number of timed runs, and in each run the steps add up to the total;
  - in block main every method finished on every set, and |R| and Lost equal the SC3 row of the same set and method on
    the same machine (results-invariant/SC3_*.csv): the timed code is the code of the comparison tables. The versions
    of CUT-HIDE with a smaller pass limit have no SC3 row and are left out of this comparison.
In the other blocks a set that ended with a status (OT: time limit; OOM: out of memory) is listed and left out of the
medians of that method. An OOM right after the OOM of another method on the same set is listed as "not measured": the
methods of a set share one Java process, and the memory of the failed method may still be in use.
"""
import csv
import glob
import io
import statistics
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import closure_rule  # noqa: E402
import report_only
from lower_bound_table import machine_of, one_machine

REPO = Path(__file__).resolve().parent.parent
OURS = "cut-hide-rw-ls"
READS = (OURS, "cut-hide-rw", "cut-hide", "cut-hide-seq-greedy", "sbsh-r1", "sbsh-rmax", "cut-hide-deleting")
UNMINED = "cut-hide-uniform"
METHODS = (OURS, "cut-hide-rw", "cut-hide", UNMINED, "cut-hide-seq-greedy", "hha", "dbsh", "sbsh-r1", "sbsh-rmax",
           "cut-hide-deleting", "cut-hide-uniform-deleting", "hha-deleting", "dbsh-deleting", "fph", "dbph", "ssph",
           "ssph-watched")
CAPS = (("cut-hide-rw", 0), (OURS + "@passes5", 5), (OURS + "@passes10", 10), (OURS + "@passes25", 25), (OURS, 50))
MINING = "mine-frequent"
BLOCKS = ("main", "new", "seq1", "seq5", "unmined")
# block unmined: how many times as long the first method runs as the second on a set, preregistration section 40
PAIRS = ((UNMINED, OURS), (UNMINED, "cut-hide"), ("cut-hide-uniform-deleting", UNMINED),
         ("cut-hide-uniform-deleting", "hha-deleting"), ("cut-hide-uniform-deleting", "dbsh-deleting"),
         ("hha-deleting", "hha"), ("dbsh-deleting", "dbsh"))
OURS_IN = {"seq5": "cut-hide", "unmined": UNMINED}      # the key of CUT-HIDE in a block; OURS elsewhere


class Broken(Exception):
    pass


def read(path):
    """The '# name value' header lines and the rows of one result file."""
    head, body = {}, []
    with io.open(path, encoding="utf-8", newline="") as handle:
        for line in handle:
            if line.startswith("# "):
                name, _, value = line[2:].strip().partition(" ")
                head.setdefault(name, value)
            else:
                body.append(line)
    return head, list(csv.DictReader(body))


def dataset_name(text):
    return Path(text.replace("\\", "/")).stem


def new_datasets(root):
    names = set()
    for path in sorted((root / "config").glob("configuration_groups_new*.tsv")):
        with io.open(path, encoding="utf-8", newline="") as handle:
            for row in csv.DictReader((l for l in handle if not l.startswith("#")), delimiter="\t"):
                names.add(dataset_name(row["dataset"]))
    if not names:
        raise Broken("no dataset read from config/configuration_groups_new*.tsv")
    return names


def block_of(head, dataset, new, size, methods=()):
    if head["mode"] == "HIDE_DB":
        if UNMINED in methods:
            return "unmined"
        return "new" if dataset in new else "main"
    if head["mode"] == "HIDE_SEQ, r = 1":
        return "seq1" if size == 1 else "seq5"
    raise Broken("unknown mode %r" % head["mode"])


def load(root, machine="", want="necessary"):
    """(records, mining, statuses, info): one record per finished method and set."""
    paths, machine, refusal = one_machine(sorted(glob.glob(str(root / "results" / "SC6STEPS_*.csv"))), machine,
                                          "--machine", "SC6STEPS")
    if refusal:
        raise Broken(refusal)
    paths = report_only.files(closure_rule.keep(paths, want)[0])       # protein_sdb1 is never pooled
    if not paths:
        raise Broken("no SC6STEPS file of %s under closure rule %s in %s" % (machine or "any machine", want,
                                                                           (root / "results").as_posix()))
    new = new_datasets(root)
    records, mining, statuses, seen = [], [], [], {}
    heaps, repeats = Counter(), Counter()
    for path in paths:
        head, rows = read(path)
        name = Path(path).name
        heaps[int(head["heap_max_bytes"])] += 1
        first = rows[0]
        dataset = dataset_name(first["dataset"])
        cell = (block_of(head, dataset, new, int(first["sensitive_size"]), {r["method_key"] for r in rows}), dataset,
                first["gap"], first["sigma"], first["pattern_kind"], int(first["sensitive_size"]))
        if cell in seen:
            raise Broken("%s and %s hold the same cell %s" % (seen[cell], name, cell))
        seen[cell] = name
        mine = [r for r in rows if r["method_key"] == MINING]
        if not mine or rows[:len(mine)] != mine or [r["repetition"] for r in mine] != [str(k + 1) for k in range(len(mine))]:
            raise Broken("%s: the mining rows are not the first rows, one per timed run" % name)
        mining.append((cell, statistics.median(float(r["total_ms"]) for r in mine)))
        groups = {}
        for r in rows[len(mine):]:
            groups.setdefault((r["sensitive_set"], r["method_key"]), []).append(r)
        oom_sets = set()
        for (sensitive, method), part in groups.items():
            status = {r["status"] for r in part}
            if status != {""}:
                label = "; ".join(sorted(status))
                if label == "OOM":
                    if sensitive in oom_sets:
                        label = "not measured (follows an OOM on this set)"
                    oom_sets.add(sensitive)
                statuses.append((cell, sensitive, method, label))
                continue
            runs = defaultdict(list)
            for r in part:
                runs[r["repetition"]].append(r)
            if len(runs) != len(mine):
                raise Broken("%s %s %s: %d timed runs, %d of the mining" % (name, sensitive, method, len(runs), len(mine)))
            totals, steps, counts = [], defaultdict(list), set()
            for run in runs.values():
                total = {r["total_ms"] for r in run}
                walls = [float(r["wall_ms"]) for r in run]
                if len(total) != 1 or abs(sum(walls) - float(run[0]["total_ms"])) > 0.001 * (len(walls) + 1):
                    raise Broken("%s %s %s: the steps add up to %.3f ms, the total is %s" % (name, sensitive, method,
                                                                                            sum(walls), sorted(total)))
                totals.append(float(run[0]["total_ms"]))
                for r in run:
                    steps[r["step"]].append(float(r["wall_ms"]))
                    counts.add((r["mask_count"], r["lost"]))
            if len(counts) != 1:
                raise Broken("%s %s %s: |R| or Lost differs between timed runs" % (name, sensitive, method))
            repeats[len(totals)] += 1
            masks, lost = counts.pop()
            records.append({"cell": cell, "set": sensitive, "method": method, "ms": statistics.median(totals),
                            "cv": statistics.stdev(totals) / statistics.mean(totals) if len(totals) > 1 else 0.0,
                            "steps": {s: statistics.median(v) for s, v in steps.items()},
                            "heap_low": max(float(r["peak_heap_sampled_mb"]) for r in part),
                            "heap_high": max(float(r["peak_heap_pools_mb"]) for r in part),
                            "masks": masks, "lost": lost})
    return records, mining, statuses, {"machine": machine, "files": len(paths), "heaps": heaps, "repeats": repeats,
                                       "rule": want}


def join(root, records, info):
    """Compare block main with the SC3 rows of the same machine and rule; the number of rows compared."""
    paths = [p for p in sorted(glob.glob(str(root / "results-invariant" / "SC3_*.csv"))) if machine_of(p) == info["machine"]]
    sc3 = {}
    for path in closure_rule.keep(paths, info["rule"])[0]:
        for r in read(path)[1]:
            sc3[(dataset_name(r["dataset"]), r["gap"], r["sigma"], r["sensitive_set"], r["method_key"])] = (r["mask_count"], r["lost"])
    compared = 0
    for r in records:
        if r["cell"][0] != "main" or "@" in r["method"]:
            continue
        key = r["cell"][1:4] + (r["set"], r["method"])
        if key not in sc3:
            raise Broken("no SC3 row of %s for %s" % (info["machine"], key))
        if sc3[key] != (r["masks"], r["lost"]):
            raise Broken("%s: |R|, Lost %s, %s here, %s, %s in SC3" % ((key, r["masks"], r["lost"]) + sc3[key]))
        compared += 1
    if not compared:
        raise Broken("no timed row could be compared with SC3")
    return compared


def paired(by):
    """{(a, b): sets, the median over the sets of time of a over time of b, sets on which a takes longer} for PAIRS."""
    out = {}
    for a, b in PAIRS:
        if a not in by or b not in by:
            continue
        other = {(r["cell"], r["set"]): r["ms"] for r in by[b]}
        values = [r["ms"] / other[r["cell"], r["set"]] for r in by[a] if (r["cell"], r["set"]) in other]
        if not values:
            raise Broken("%s and %s have no set in common" % (a, b))
        out[a, b] = {"n": len(values), "ratio": statistics.median(values), "longer": sum(v > 1 for v in values)}
    return out


def compute(root=REPO, machine="", want="necessary"):
    """Every number of the report as plain data; raises Broken when a check fails."""
    records, mining, statuses, info = load(root, machine, want)
    bad = [s for s in statuses if s[0][0] == "main"]
    if bad:
        raise Broken("block main: %d method runs did not finish, first %s" % (len(bad), bad[0]))
    info["joined"] = join(root, records, info)
    out = {"info": info, "statuses": statuses, "blocks": {}}
    for block in BLOCKS:
        here = [r for r in records if r["cell"][0] == block]
        mined = [m for m in mining if m[0][0] == block]
        if not mined:
            continue
        key, groups = OURS_IN.get(block, OURS), {}
        for scope, size in sorted({c[4:6] for c, _ in mined}):
            part = [r for r in here if r["cell"][4:6] == (scope, size)]
            by = defaultdict(list)
            for r in part:
                by[r["method"]].append(r)
            methods = {m: {"n": len(v), "ms": statistics.median(r["ms"] for r in v),
                           "ms_max": max(r["ms"] for r in v),
                           "heap_low": statistics.median(r["heap_low"] for r in v),
                           "heap_high": statistics.median(r["heap_high"] for r in v),
                           "heap_high_max": max(r["heap_high"] for r in v),
                           "lost": sum(int(r["lost"]) for r in v)} for m, v in by.items()}
            if key not in by:
                raise Broken("block %s, %s, %d patterns: no row of %s" % (block, scope, size, key))
            steps, whole = {}, sum(sum(r["steps"].values()) for r in by[key])
            for s in sorted({s for r in by[key] for s in r["steps"]}):
                values = [r["steps"].get(s, 0.0) for r in by[key]]
                steps[s] = {"share": sum(values) / whole, "ms": statistics.median(values)}
            mine = [ms for c, ms in mined if c[4:6] == (scope, size)]
            ours = {(r["cell"], r["set"]): r["ms"] for r in by[key]}
            cost = dict(mined)

            methods[key]["ms_mined"] = statistics.median(r["ms"] + (cost[r["cell"]] if key in READS else 0.0) for r in by[key])

            def ratio(m, v, add, dataset=None):
                pairs = [(ours[r["cell"], r["set"]], r["ms"], cost[r["cell"]] if add else 0.0) for r in v
                         if (r["cell"], r["set"]) in ours and dataset in (None, r["cell"][1])]
                return statistics.median((a + c * (key in READS)) / (b + c * (m in READS)) for a, b, c in pairs) if pairs else None

            groups[(scope, size)] = {"cells": len(mine), "mine_ms": statistics.median(mine), "methods": methods,
                                     "steps": steps,
                                     # paired by set: how many times as long CUT-HIDE runs as the method
                                     "ratio": {m: ratio(m, v, False) for m, v in by.items() if m != key},
                                     "ratio_mined": {m: ratio(m, v, True) for m, v in by.items() if m != key},
                                     # the same per dataset, against HHA only: the median depends on the dataset
                                     "mined_hha_dataset": {d: ratio("hha", by["hha"], True, d)
                                                           for d in sorted({r["cell"][1] for r in by.get("hha", [])})}}
            if block == "unmined":
                groups[(scope, size)]["paired"] = paired(by)
        out["blocks"][block] = {"cells": len(mined), "timed": len(here), "groups": groups,
                                "cv_median": statistics.median(r["cv"] for r in here)}
    return out


def report(data):
    info = data["info"]
    lines = ["SC6STEPS files of %s under closure rule %s: %d; timed runs per method and set %s; heap %s bytes"
             % (info["machine"], info["rule"], info["files"], sorted(info["repeats"]), sorted(info["heaps"])),
             "Block main: %d rows equal the SC3 row of the same set and method" % info["joined"],
             "Methods marked * read F_sigma(D); its mining is the separate line, not part of their times."]
    for block, b in data["blocks"].items():
        lines += ["", "=== block %s: %d cells, %d methods timed on a set, median coefficient of variation %.4f"
                  % (block, b["cells"], b["timed"], b["cv_median"])]
        for (scope, size), g in b["groups"].items():
            lines += ["", "== %s scope, |S| = %d, %d cells" % (scope, size, g["cells"]),
                      "   %-26s %5s %12s %12s %10s %12s %12s %14s" % ("method", "sets", "median ms", "largest ms", "ours/it",
                                                                      "with mining", "heap MB <=", "largest heap")]
            for m in METHODS:
                v = g["methods"].get(m)
                if v:
                    lines.append("   %-26s %5d %12.3f %12.1f %10s %12s %12.1f %14.1f" % (
                        m + ("*" if m in READS else ""), v["n"], v["ms"], v["ms_max"],
                        "%.2f" % g["ratio"][m] if g["ratio"].get(m) else "",
                        "%.2f" % g["ratio_mined"][m] if g["ratio_mined"].get(m) else "", v["heap_high"], v["heap_high_max"]))
            lines.append("   %-26s %5d %12.3f   (cells, not sets)" % ("mine F_sigma", g["cells"], g["mine_ms"]))
            ours = g["methods"][OURS_IN.get(block, OURS)]
            lines.append("   %-26s %5d %12.3f" % ("CUT-HIDE and its mining", ours["n"], ours["ms_mined"]))
            for (a, b), v in g.get("paired", {}).items():
                lines.append("   %s / %s: median %.2f; longer on %d of %d sets" % (a, b, v["ratio"], v["longer"], v["n"]))
            lines.append("   steps of CUT-HIDE, share of the summed time (median ms): " + "; ".join(
                "%s %.1f%% (%.1f)" % (s, 100 * v["share"], v["ms"])
                for s, v in sorted(g["steps"].items(), key=lambda e: -e[1]["share"])))
            caps = [(cap, g["methods"][m]) for m, cap in CAPS if m in g["methods"]]
            if len(caps) == len(CAPS):
                lines.append("   pass limit of the local search, median ms and summed Lost: " + "; ".join(
                    "%d: %.1f, %d" % (cap, v["ms"], v["lost"]) for cap, v in caps))
    lines += ["", "Not finished: %d" % len(data["statuses"])]
    lines += ["   %s %s %s %s %s |S|=%d %s %s: %s" % (c + (s, m, label)) for c, s, m, label in data["statuses"]]
    return "\n".join(lines) + "\n"


def self_test():
    """Faults put into a copy of three real cells; each must stop the run, and the untouched copy must pass."""
    pick = []
    for path in sorted(glob.glob(str(REPO / "results" / "SC6STEPS_*.csv"))):
        head, rows = read(path)
        if head["mode"] == "HIDE_DB" and dataset_name(rows[0]["dataset"]) == "protein_sdb4" and len(pick) < 2:
            pick.append(path)
    pick.append(next(p for p in sorted(glob.glob(str(REPO / "results" / "SC6STEPS_*.csv")))
                     if read(p)[0]["mode"] == "HIDE_SEQ, r = 1" and read(p)[1][0]["sensitive_size"] == "5"))
    machine = machine_of(pick[0])

    def edit(k, change):
        def go(root):
            p = root / "results" / Path(pick[k]).name
            text = p.read_text(encoding="utf-8")
            lines = text.splitlines(True)
            after = change(list(lines))
            if after == lines:
                raise AssertionError("the fault changed nothing")
            p.write_text("".join(after), encoding="utf-8", newline="")
        return go

    def column(lines, name, value, method, once=True):
        body = [i for i, l in enumerate(lines) if not l.startswith("#")]
        names = next(csv.reader([lines[body[0]]]))
        for i in body[1:]:
            row = next(csv.reader([lines[i]]))
            if row[names.index("method_key")] == method:
                row[names.index(name)] = value(row[names.index(name)])
                buf = io.StringIO()
                csv.writer(buf, lineterminator="\n").writerow(row)
                lines[i] = buf.getvalue()
                if once:
                    break
        return lines

    def duplicate(root):
        p = root / "results" / Path(pick[0]).name
        (root / "results" / p.name.replace("_s2026", "_s2027")).write_bytes(p.read_bytes())

    def unmined(root):
        """The same cell again as a file of generation 14: sbsh-r1 renamed to the method without F_sigma(D)."""
        p = root / "results" / Path(pick[0]).name
        text = p.read_text(encoding="utf-8").replace(",sbsh-r1,", ",%s," % UNMINED)
        (root / "results" / p.name.replace("_s2026", "_s2027")).write_text(text, encoding="utf-8", newline="")

    def first_row(lines, method):
        return next(i for i, l in enumerate(lines) if not l.startswith("#") and ",%s," % method in l)

    def cut(lines, method):
        del lines[first_row(lines, method)]
        return lines

    faults = [
        ("untouched copy", lambda root: None, None),
        ("a step time changed", edit(0, lambda l: column(l, "wall_ms", lambda v: str(float(v) + 1), OURS)), "steps add up"),
        ("|R| changed in every run", edit(0, lambda l: column(l, "mask_count", lambda v: str(int(v) + 1), "hha", False)), "in SC3"),
        ("Lost changed in one run", edit(0, lambda l: column(l, "lost", lambda v: str(int(v) + 1), "dbsh")), "differs between"),
        ("a timed run missing", edit(0, lambda l: cut(l, "hha")), "timed runs"),
        ("a mining run missing", edit(1, lambda l: cut(l, MINING)), "mining rows"),
        ("a method out of time", edit(1, lambda l: column(l, "status", lambda v: "OT", "sbsh-r1", False)), "did not finish"),
        ("the same cell twice", duplicate, "same cell"),
        ("the same cell once more with the method that reads no F_sigma(D)", unmined, None),
        ("five patterns under r = 1 without CUT-HIDE",
         edit(2, lambda l: [x for x in l if ",cut-hide," not in x]), "no row of cut-hide"),
        ("an unknown problem", edit(0, lambda l: [x.replace("# mode HIDE_DB", "# mode HIDE_SEQ, r = 2") for x in l]), "unknown mode"),
    ]
    failed = 0
    invariant = [p for p in glob.glob(str(REPO / "results-invariant" / "SC3_*.csv"))
                 if machine_of(p) == machine and "protein_sdb4" in Path(p).open(encoding="utf-8").read(4000)]
    for name, fault, expected in faults:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for sub, paths in (("results", pick), ("results-invariant", invariant),
                               ("config", (REPO / "config").glob("configuration_groups_new*.tsv"))):
                (root / sub).mkdir()
                for p in paths:
                    (root / sub / Path(p).name).write_bytes(Path(p).read_bytes())
            fault(root)
            try:
                data = compute(root, machine)
                got = None
                if fault is unmined and "unmined" not in data["blocks"]:
                    got = "no block unmined"
                for b in data["blocks"].values():
                    for g in b["groups"].values():
                        for m, both in g["ratio_mined"].items():
                            # the added time moves a ratio towards 1 when both sides read F_sigma(D)
                            alone = g["ratio"][m]
                            if m in READS and b is not data["blocks"].get("unmined") and both and abs(both - 1) > abs(alone - 1):
                                got = "the ratio with mining is on the wrong side for %s" % m
            except Broken as e:
                got = str(e)
        good = (got is None) if expected is None else (got is not None and expected in got)
        failed += not good
        print("%s: %s (%s)" % ("pass" if good else "FAIL", name, got or "accepted"))
    print("self-test: %d/%d cases pass" % (len(faults) - failed, len(faults)))
    return 1 if failed else 0


def main(argv):
    out_path, root, machine, want = None, REPO, "", "necessary"
    if argv == ["--self-test"]:
        return self_test()
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--out" and i + 1 < len(argv):
            out_path = argv[i + 1]
            i += 2
            continue
        if a.startswith("--machine="):
            machine = a.split("=", 1)[1]
        elif a.startswith("--dir="):
            root = Path(a.split("=", 1)[1])
        elif a.startswith("--closure="):
            want = a.split("=", 1)[1]
        else:
            print("usage: python tools/timing_table.py [--machine=NAME] [--dir=DIR] [--out FILE] [--closure=RULE] | "
                  "--self-test", file=sys.stderr)
            return 1
        i += 1
    try:
        text = report(compute(root, machine, want))
    except Broken as e:
        print("timing_table: %s" % e, file=sys.stderr)
        return 1
    if out_path:
        with io.open(out_path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        print("wrote %s" % Path(out_path).as_posix())
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

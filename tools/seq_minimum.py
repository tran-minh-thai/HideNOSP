# SPDX-License-Identifier: MIT
"""The five-pattern cells of SC4Z again, for CUT-HIDE with the per-sequence minimum (preregistration section 35).

    python tools/seq_minimum.py plan  [--machine=dev]
    python tools/seq_minimum.py run   [--machine=dev] [--workers=3]
    python tools/seq_minimum.py check [--machine=dev] [--official=ADMIN-PC]
    python tools/seq_minimum.py --self-test

Under HIDE-SEQ with r = 1 and several sensitive patterns the method key cut-hide changed (preregistration section 35);
FPH, DBPH and SSPH did not. Each five-pattern cell of the batches g9-seq1-s5 and g9-seq1-new therefore runs once more
with the methods cut-hide (the new rule) and cut-hide-seq-greedy (the earlier rule). The rows are counts that do not depend on the
machine: the search of the minimum is limited by nodes, never by time.

plan   lists the cells with the file that holds each, or the command that would run it.
run    runs the cells that have no complete file of the machine, several at a time; a cell that fails is reported and
       the others go on. Running it again continues.
check  compares, instance by instance, the new files with the official files of the same cells:
         - the row of cut-hide-seq-greedy equals the official row of cut-hide in every count column, which shows that
           the instances are the same and that the earlier rule is reproduced;
         - cut-hide uses at most as many masks as cut-hide-seq-greedy;
         - where every sequence is proven (certified_pairs = total_pairs), cut-hide uses at most as many masks as
           every other method with a row for the instance.
       It prints one line per cell and the totals, every count with its denominator, and exits with 1 when a cell or an
       instance is missing or a comparison fails.
"""
import csv
import io
import os
import subprocess
import sys
import threading
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
import campaign  # noqa: E402

METHODS = "cut-hide,cut-hide-seq-greedy"
NEW_KEY = "cut-hide"
EARLIER_KEY = "cut-hide-seq-greedy"
MARK = "minimumPerSequence"
SOURCE_BATCHES = ("g9-seq1-s5", "g9-seq1-new")
# The columns of a row that hold counts or values computed from the output alone.
COUNT_COLUMNS = ("hf", "lost", "lost_rel", "ghost", "dist_r", "sup_dist", "mask_count", "frequent_before",
                 "nonsensitive_before", "frequent_after", "lost_subseq", "lost_rel_subseq", "sup_dist_subseq",
                 "nonsensitive_before_subseq", "status")


class Broken(Exception):
    pass


def official_cells(root):
    """The five-pattern cells of the source batches, as generation 9 defined them."""
    out = []
    for batch in SOURCE_BATCHES:
        for c in campaign.batch_cells(root, batch):
            if dict(c["options"]).get("sensitiveSize") == "5":
                out.append(c)
    return out


def rerun_cell(c):
    return dict(c, options=[(k, METHODS if k == "methods" else v) for k, v in c["options"]])


def label(c):
    o = dict(c["options"])
    return "%s [%s,%s] sigma=%s %s" % (Path(o["dataset"]).stem, o["gmin"], o["gmax"], o["sigma"], o["patternKind"])


def command(root, machine, c):
    return [sys.executable, str(root / "tools" / "run.py"), "--jvm=" + c["heap"], "--no-build", c["scenario"],
            "--machine=" + machine] + ["--%s=%s" % kv for kv in c["options"]]


def shown(root, parts):
    return " ".join(Path(p).relative_to(root).as_posix() if os.path.isabs(p) and str(p).startswith(str(root)) else
                    ("python" if p == sys.executable else p) for p in parts)


def rows_of(path):
    with io.open(path, encoding="utf-8", newline="") as handle:
        lines = handle.read().replace("\r", "").split("\n")
    return list(csv.DictReader(l for l in lines if l and not l.startswith("#")))


def by_instance(rows):
    out = defaultdict(dict)
    for r in rows:
        if r["method_key"] in out[r["sensitive_set"]]:
            raise Broken("two rows of %s for the sensitive set %s" % (r["method_key"], r["sensitive_set"]))
        out[r["sensitive_set"]][r["method_key"]] = r
    return out


def compare_cell(name, new_rows, official_rows):
    """Counts of one cell; raises Broken on the first comparison that fails."""
    new, official = by_instance(new_rows), by_instance(official_rows)
    if set(new) != set(official):
        raise Broken("%s: the sensitive sets differ (%d new, %d official, %d shared)"
                     % (name, len(new), len(official), len(set(new) & set(official))))
    t = Counter()
    for key in sorted(new):
        n, o = new[key], official[key]
        if NEW_KEY not in n or EARLIER_KEY not in n:
            raise Broken("%s: set %s has no row of %s or of %s" % (name, key, NEW_KEY, EARLIER_KEY))
        if NEW_KEY not in o:
            raise Broken("%s: set %s has no official row of %s" % (name, key, NEW_KEY))
        if MARK not in n[NEW_KEY]["method"] or MARK in n[EARLIER_KEY]["method"] or MARK in o[NEW_KEY]["method"]:
            raise Broken("%s: set %s: the rows are not the new rule, the earlier rule and the official earlier rule "
                         "(the method names say otherwise)" % (name, key))
        t["instances"] += 1
        differing = [c for c in COUNT_COLUMNS if n[EARLIER_KEY][c] != o[NEW_KEY][c]]
        if differing:
            raise Broken("%s: set %s: the earlier rule is not reproduced in %s (%s against %s)" % (
                name, key, differing[0], n[EARLIER_KEY][differing[0]], o[NEW_KEY][differing[0]]))
        if n[NEW_KEY]["status"]:
            t["new rule stopped"] += 1
            continue
        if o[NEW_KEY]["status"]:
            t["earlier rule stopped"] += 1
            continue
        t["compared"] += 1
        masks, earlier = int(n[NEW_KEY]["mask_count"]), int(o[NEW_KEY]["mask_count"])
        lost, earlier_lost = int(n[NEW_KEY]["lost"]), int(o[NEW_KEY]["lost"])
        if masks > earlier:
            raise Broken("%s: set %s: the new rule uses %d masks, the earlier rule %d" % (name, key, masks, earlier))
        certified, total = int(n[NEW_KEY]["certified_pairs"]), int(n[NEW_KEY]["total_pairs"])
        if certified > total or (total == 0 and masks > 0):
            raise Broken("%s: set %s: %d sequences proven of %d that need a mask, with %d masks"
                         % (name, key, certified, total, masks))
        proven = certified == total
        t["masks"] += masks
        t["masks earlier"] += earlier
        t["lost"] += lost
        t["lost earlier"] += earlier_lost
        t["fewer than earlier"] += masks < earlier
        t["lost at most earlier"] += lost <= earlier_lost
        t["sequences proven"] += certified
        t["sequences"] += total
        t["all proven"] += proven
        for other, row in sorted(o.items()):
            if other in (NEW_KEY, "cut-hide-rw-ls") or row["status"]:
                continue
            theirs = int(row["mask_count"])
            if proven and masks > theirs:
                raise Broken("%s: set %s: every sequence proven, yet %s uses %d masks against %d"
                             % (name, key, other, theirs, masks))
            t[other + " n"] += 1
            t[other + " at most"] += masks <= theirs
            t[other + " fewer"] += masks < theirs
            t[other + " earlier at most"] += earlier <= theirs
            t[other + " lost at most"] += lost <= int(row["lost"])
    return t


def check(root, machine, official_machine, write=print):
    cells = official_cells(root)
    new_files = campaign.result_files(root, machine)
    official_files = campaign.result_files(root, official_machine)
    total, missing, no_official = Counter(), [], []
    for c in cells:
        new_path = campaign.is_done(rerun_cell(c), new_files)
        official_path = campaign.is_done(c, official_files)
        if official_path is None:
            no_official.append(label(c))
            continue
        if new_path is None:
            missing.append(label(c))
            continue
        t = compare_cell(label(c), rows_of(new_path), rows_of(official_path))
        total.update(t)
        total["cells"] += 1
        write("%-46s sets %3d  masks %8d (earlier %8d)  Lost %6d (earlier %6d)  dbph: at most %3d/%-3d fewer %3d  "
              "proven %d/%d" % (label(c), t["compared"], t["masks"], t["masks earlier"], t["lost"], t["lost earlier"],
                                t["dbph at most"], t["dbph n"], t["dbph fewer"], t["sequences proven"], t["sequences"]))
    write("cells: %d planned, %d compared, %d without a new file, %d without an official file%s" % (
        len(cells), total["cells"], len(missing), len(no_official),
        (" (" + "; ".join(no_official) + ")") if no_official else ""))
    write("instances: %d, compared %d (new rule stopped on %d, earlier rule stopped on %d)" % (
        total["instances"], total["compared"], total["new rule stopped"], total["earlier rule stopped"]))
    write("against the earlier rule: fewer masks on %d/%d, never more; Lost at most the earlier on %d/%d" % (
        total["fewer than earlier"], total["compared"], total["lost at most earlier"], total["compared"]))
    for other in ("fph", "dbph", "ssph"):
        n = total[other + " n"]
        write("against %-4s: masks at most theirs on %d/%d (fewer on %d; the earlier rule: %d/%d); Lost at most theirs on "
              "%d/%d" % (other, total[other + " at most"], n, total[other + " fewer"], total[other + " earlier at most"],
                         n, total[other + " lost at most"], n))
    write("sequences proven least: %d/%d; instances with every sequence proven: %d/%d" % (
        total["sequences proven"], total["sequences"], total["all proven"], total["compared"]))
    if missing:
        raise Broken("%d cells have no complete file of %s, e.g. %s" % (len(missing), machine, missing[0]))
    if total["cells"] == 0:
        raise Broken("no cell was compared")
    return total


def plan(root, machine):
    files = campaign.result_files(root, machine)
    cells = [rerun_cell(c) for c in official_cells(root)]
    done = 0
    for i, c in enumerate(cells, 1):
        path = campaign.is_done(c, files)
        done += path is not None
        print("%2d  %-46s %s" % (i, label(c), path.relative_to(root).as_posix() if path else
                                 "TO RUN: " + shown(root, command(root, machine, c))))
    print("%d cells, %d with a complete file of %s, %d to run" % (len(cells), done, machine, len(cells) - done))
    return 0


def run(root, machine, workers):
    files = campaign.result_files(root, machine)
    todo = [c for c in (rerun_cell(c) for c in official_cells(root)) if campaign.is_done(c, files) is None]
    print("%d cells to run on %s, %d at a time" % (len(todo), machine, workers), flush=True)
    if not todo:
        return 0
    # One build before the cells start; each cell then runs with --no-build, so no two cells compile at once.
    build = subprocess.run(["mvn.cmd" if os.name == "nt" else "mvn", "-q", "compile"], cwd=str(root))
    if build.returncode != 0:
        print("the build failed: nothing ran", file=sys.stderr)
        return 1
    logs = root / "results-invariant" / "seq_minimum_logs"
    logs.mkdir(parents=True, exist_ok=True)
    lock, failed, queue = threading.Lock(), [], list(enumerate(todo, 1))
    start = threading.Lock()

    def worker():
        while True:
            with lock:
                if not queue:
                    return
                i, c = queue.pop(0)
            with start:
                # Two runs started within the same millisecond would claim the same file name.
                proc = subprocess.Popen(command(root, machine, c), cwd=str(root), stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True)
                threading.Event().wait(1.5)
            out, _ = proc.communicate()
            text, _ = campaign.sanitize(out, root)
            name = "%02d_%s.log" % (i, label(c).replace(" ", "_").replace("[", "").replace("]", "").replace(",", "-")
                                    .replace("=", ""))
            with io.open(logs / name, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
            with lock:
                if proc.returncode != 0:
                    failed.append(label(c))
                print("%2d/%d  %-46s exit %d" % (i, len(todo), label(c), proc.returncode), flush=True)

    threads = [threading.Thread(target=worker) for _ in range(max(1, workers))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print("%d cells ran, %d failed%s" % (len(todo), len(failed), (": " + "; ".join(failed)) if failed else ""))
    return 1 if failed else 0


# ---------------------------------------------------------------- self-test

def self_test():
    results = []

    def case(name, ok):
        results.append((name, bool(ok)))

    def row(key, name, masks, lost=3, certified=0, total=0, status="", instance="[[1, 2]]"):
        r = {c: "0" for c in COUNT_COLUMNS}
        r.update(method_key=key, method=name, sensitive_set=instance, mask_count=str(masks), lost=str(lost),
                 certified_pairs=str(certified), total_pairs=str(total), status=status)
        return r

    new_name, old_name = "CutHide[x, %s]" % MARK, "CutHide[x]"

    def official(dbph=9, cut=10, **kw):
        return [row("cut-hide", old_name, cut, **kw), row("dbph", "DBPH", dbph, **kw), row("fph", "FPH", 12, **kw)]

    def new(masks=8, greedy=10, certified=4, total=4, name=new_name, **kw):
        return [row(NEW_KEY, name, masks, certified=certified, total=total, **kw), row(EARLIER_KEY, old_name, greedy, **kw)]

    def broken(new_rows, official_rows):
        try:
            compare_cell("cell", new_rows, official_rows)
        except Broken:
            return True
        return False

    t = compare_cell("cell", new(), official())
    case("a good cell is counted: one instance, fewer than DBPH and than the earlier rule",
         t["compared"] == 1 and t["dbph fewer"] == 1 and t["fph at most"] == 1 and t["fewer than earlier"] == 1
         and t["all proven"] == 1 and t["sequences proven"] == 4)
    case("the earlier rule not reproduced is refused", broken(new(greedy=11), official()))
    case("the earlier rule differing in Lost alone is refused",
         broken([row(NEW_KEY, new_name, 8, certified=4, total=4), row(EARLIER_KEY, old_name, 10, lost=4)], official()))
    case("more masks than the earlier rule is refused", broken(new(masks=11), official()))
    case("every sequence proven and above DBPH is refused", broken(new(masks=10), official()))
    t = compare_cell("cell", new(masks=10, certified=3), official())
    case("not every sequence proven and above DBPH is counted, not refused",
         t["dbph at most"] == 0 and t["dbph n"] == 1 and t["all proven"] == 0)
    case("a new row without the mark of the new rule is refused", broken(new(name=old_name), official()))
    case("another sensitive set is refused", broken(new(instance="[[9, 9]]"), official()))
    case("a missing row of the earlier rule is refused", broken(new()[:1], official()))
    case("more sequences proven than need a mask is refused", broken(new(certified=5, total=4), official()))
    t = compare_cell("cell", new(), official(dbph=7) [:1] + [row("dbph", "DBPH", 0, status="OT")])
    case("a method stopped at its limit is left out of its comparison", t["dbph n"] == 0 and t["compared"] == 1)

    cells = official_cells(REPO)
    reruns = [rerun_cell(c) for c in cells]
    case("the cells are the five-pattern cells of both batches, each once",
         len(cells) >= 48 and len({tuple(c["options"]) for c in cells}) == len(cells)
         and all(dict(c["options"])["sensitiveSize"] == "5" and dict(c["options"])["r"] == "1" for c in cells))
    case("a rerun cell differs from its cell in the methods alone",
         all([kv for kv in a["options"] if kv[0] != "methods"] == [kv for kv in b["options"] if kv[0] != "methods"]
             and dict(b["options"])["methods"] == METHODS and a["heap"] == b["heap"] for a, b in zip(cells, reruns)))
    options = dict(reruns[0]["options"])
    as_file = lambda o: [(Path("results-invariant/SC4Z_x.csv"), "SC4Z", dict(o, **{campaign.HEADER_RULE: "necessary"}), "2026")]
    case("a file of the official methods does not make a rerun cell done, and the reverse",
         campaign.is_done(reruns[0], as_file(dict(cells[0]["options"]))) is None
         and campaign.is_done(cells[0], as_file(options)) is None
         and campaign.is_done(reruns[0], as_file(options)) is not None)

    for name, ok in results:
        print("%-88s %s" % (name, "ok" if ok else "FAILED"))
    print("self-test: %d/%d" % (sum(ok for _, ok in results), len(results)))
    return 0 if all(ok for _, ok in results) else 2


def main(argv):
    if "--self-test" in argv:
        return self_test()
    options = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    words = [a for a in argv if not a.startswith("--")]
    machine = options.get("machine", "dev")
    if words == ["plan"]:
        return plan(REPO, machine)
    if words == ["run"]:
        return run(REPO, machine, int(options.get("workers", "3")))
    if words == ["check"]:
        try:
            check(REPO, machine, options.get("official", "ADMIN-PC"))
        except Broken as e:
            print("seq_minimum: %s" % e, file=sys.stderr)
            return 1
        return 0
    print(__doc__, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

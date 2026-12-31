#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""CUT-HIDE without the frequent patterns: how many masks and how much Lost the mining step buys.

    python tools/no_mining.py plan   [--machine=dev]
    python tools/no_mining.py run    [--machine=dev] [--workers=3]
    python tools/no_mining.py report [--machine=dev]
    python tools/no_mining.py --self-test

The method key cut-hide-uniform hides with the sensitive patterns, the threshold and the gap constraint alone: every
position weighs zero, so F_sigma(D) is never read (preregistration section 38). The scenarios still mine F_sigma(D),
because Lost is counted on it for every method.

Blocks, each on the cells of an official comparison:
    db-1    HIDE-DB, one pattern: already counted (batch g7-sens-uniform of tools/campaign.py), read, not run
    db-5, db-10, db-20    HIDE-DB, the cells of g3-sc3-s5, -s10, -s20; run here as SC3SENS
    seq-1, seq-5          HIDE-SEQ with r = 1, the cells of g9-seq1-s1, -s5 and -new; run here as SC4Z

report joins every row with the official rows of the same sensitive set and prints per block, for CUT-HIDE with
F_sigma(D) and for every other method, both totals of masks and of Lost and the sets on which the run without
F_sigma(D) has fewer, as many or more. It exits with 1 when a cell is missing, when the sensitive sets of a cell differ,
when a set is not hidden, when the size of the frequent set differs between the two files, or when, with one pattern or
with every sequence proven on both sides, the two runs of CUT-HIDE differ in the number of masks.
"""
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import campaign  # noqa: E402
import report_only  # noqa: E402
import seq_minimum as seq  # noqa: E402
from seq_minimum import Broken  # noqa: E402

REPO = HERE.parent
KEY = campaign.UNIFORM
OFFICIAL = "ADMIN-PC"
COUNTS = "dev"           # machine label of the count files of tools/seq_minimum.py
DB_BLOCKS = {"db-1": "g3-sc3-s1", "db-5": "g3-sc3-s5", "db-10": "g3-sc3-s10", "db-20": "g3-sc3-s20"}
SEQ_BLOCKS = {"seq-1": "1", "seq-5": "5"}
SEQ_SOURCES = ("g9-seq1-s1", "g9-seq1-s5", "g9-seq1-new")
BLOCKS = tuple(DB_BLOCKS) + tuple(SEQ_BLOCKS)
DB_OTHERS = ("hha", "dbsh", "sbsh-r1", "sbsh-rmax")
SEQ_OTHERS = ("fph", "dbph", "ssph")


def source_cells(root, block):
    if block in DB_BLOCKS:
        return campaign.batch_cells(root, DB_BLOCKS[block])
    return [c for b in SEQ_SOURCES for c in campaign.batch_cells(root, b)
            if dict(c["options"])["sensitiveSize"] == SEQ_BLOCKS[block]]


def own_cell(block, c):
    options = [(k, KEY if k == "methods" else v) for k, v in c["options"]]
    if block in DB_BLOCKS:
        at = [k for k, _ in options].index("closure")
        return dict(c, scenario="SC3SENS", options=options[:at] + [("epsilon", "0.5")] + options[at:])
    return dict(c, options=options)


def ledger_files(root, generation):
    """(batch, cell label) -> the file of its last done row in the ledger of a generation of the measuring machine."""
    path = root / "results-invariant" / ("campaign_%s_g%s" % (OFFICIAL, generation)) / "cells.tsv"
    lines = path.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    out = {}
    for line in lines[1:]:
        row = dict(zip(head, line.split("\t")))
        if row["outcome"] == "done":
            out[row["batch"], row["cell"]] = root / "results-invariant" / row["result_files"]
    return out


def reference_rows(root, block, c, files, counted, ledgers):
    """Official rows of the cell and the key of CUT-HIDE with F_sigma(D) in them."""
    if block in DB_BLOCKS:
        batch, name = DB_BLOCKS[block], campaign.label(c)
        later = ledgers["8"].get((batch.replace("g3-", "g8-"), name))    # generation 8 ran part of the cells again
        path = later or ledgers["3"].get((batch, name))
        if path is None:
            raise Broken("no official file for %s of %s" % (name, batch))
        return seq.rows_of(path), "cut-hide-rw-ls"
    path = campaign.is_done(c, files)
    if path is None:
        raise Broken("no official file for %s" % seq.label(c))
    rows = seq.rows_of(path)
    if block == "seq-1":
        return rows, "cut-hide-rw-ls"
    new = campaign.is_done(seq.rerun_cell(c), counted)
    if new is None:
        raise Broken("no count file of the per-sequence minimum for %s" % seq.label(c))
    return ([r for r in rows if not r["method_key"].startswith("cut-hide")]
            + [r for r in seq.rows_of(new) if r["method_key"] == "cut-hide"]), "cut-hide"


def compare(name, own_rows, reference, with_key, others, one_pattern):
    own, ref = seq.by_instance(own_rows), seq.by_instance(reference)
    if not own or set(own) != set(ref):
        raise Broken("%s: the sensitive sets differ (%d here, %d official)" % (name, len(own), len(ref)))
    t = Counter()
    for key in sorted(own):
        mine = own[key].get(KEY)
        if mine is None or "UNIFORM" not in mine["method"]:
            raise Broken("%s: set %s has no row of %s with uniform weights" % (name, key, KEY))
        if with_key not in ref[key]:
            raise Broken("%s: set %s has no official row of %s" % (name, key, with_key))
        t["sets"] += 1
        if mine["status"]:
            t["stopped"] += 1
            continue
        if float(mine["hf"]) != 0:
            raise Broken("%s: set %s is not hidden" % (name, key))
        for other in (with_key,) + tuple(others):
            row = ref[key].get(other)
            if row is None or row["status"]:
                continue
            if mine["frequent_before"] != row["frequent_before"]:
                raise Broken("%s: set %s: %s frequent patterns here, %s in the official file"
                             % (name, key, mine["frequent_before"], row["frequent_before"]))
            tag = "with" if other == with_key else other
            t[tag, "n"] += 1
            for what, column in (("masks", "mask_count"), ("lost", "lost")):
                a, b = int(mine[column]), int(row[column])
                t[tag, what, "here"] += a
                t[tag, what, "there"] += b
                t[tag, what, "fewer" if a < b else "equal" if a == b else "more"] += 1
            if tag == "with":
                proven = one_pattern or all(int(r["total_pairs"]) > 0 and r["certified_pairs"] == r["total_pairs"]
                                            and seq.MARK in r["method"] for r in (mine, row))
                t["least on both sides"] += proven
                if proven and mine["mask_count"] != row["mask_count"]:
                    raise Broken("%s: set %s: both numbers of masks are least, yet they differ (%s and %s)"
                                 % (name, key, mine["mask_count"], row["mask_count"]))
    return t


def todo(root):
    return {b: [own_cell(b, c) for c in source_cells(root, b)] for b in BLOCKS if b != "db-1"}


def report(root, machine, write=print):
    own_files = campaign.result_files(root, machine)
    official = campaign.result_files(root, OFFICIAL)
    counted = campaign.result_files(root, COUNTS)
    ledgers = {g: ledger_files(root, g) for g in ("3", "8")}
    missing, totals = [], {}
    for block in BLOCKS:
        total = Counter()
        others = DB_OTHERS if block in DB_BLOCKS else SEQ_OTHERS
        for c in report_only.cells(source_cells(root, block)):
            path = campaign.is_done(own_cell(block, c), official if block == "db-1" else own_files)
            if path is None:
                missing.append("%s %s" % (block, seq.label(c)))
                continue
            rows, with_key = reference_rows(root, block, c, official, counted, ledgers)
            total.update(compare(block + " " + seq.label(c), seq.rows_of(path), rows, with_key, others,
                                 block in ("db-1", "seq-1")))
            total["cells"] += 1
        totals[block] = total
        write("%s: %d cells, %d sets, %d stopped at the limit; least number of masks on both sides on %d sets"
              % (block, total["cells"], total["sets"], total["stopped"], total["least on both sides"]))
        for tag in ("with",) + others:
            if not total[tag, "n"]:
                continue
            write("  against %-28s n=%4d" % ("CUT-HIDE with F_sigma(D)" if tag == "with" else tag, total[tag, "n"])
                  + "".join("  %s %d vs %d (fewer %d, equal %d, more %d)" % (
                      (what,) + tuple(total[tag, what, k] for k in ("here", "there", "fewer", "equal", "more")))
                      for what in ("masks", "lost")))
    if missing:
        raise Broken("%d cells have no complete file, e.g. %s" % (len(missing), missing[0]))
    return totals


def self_test():
    results = []

    def case(name, ok):
        results.append(bool(ok))
        print("%-100s %s" % (name, "ok" if ok else "FAILED"))

    def row(key, masks=5, lost=3, method=None, hf="0.000000", status="", frequent="50", proven="4", total="4", s="[[1, 2]]"):
        method = method or ("CutHide[UNIFORM, minimumPerSequence]" if key == KEY else "CutHide[minimumPerSequence]")
        return dict(method_key=key, method=method, mask_count=str(masks), lost=str(lost), hf=hf, status=status,
                    frequent_before=frequent, certified_pairs=proven, total_pairs=total, sensitive_set=s)

    def go(own, ref, one=False):
        return compare("cell", own, ref, "cut-hide", ("dbph",), one)

    def broken(own, ref, one=False):
        try:
            go(own, ref, one)
        except Broken:
            return True
        return False

    ref = [row("cut-hide", 5, 2), row("dbph", 6, 3)]
    t = go([row(KEY)], ref)
    case("a cell in order is counted", t["with", "n"] == 1 and t["with", "lost", "more"] == 1 and t["with", "masks", "equal"] == 1
         and t["dbph", "masks", "fewer"] == 1 and t["dbph", "lost", "equal"] == 1 and t["least on both sides"] == 1)
    case("two proven numbers of masks that differ are refused", broken([row(KEY, 6)], ref))
    case("with one pattern a difference in masks is refused without a proof",
         broken([row(KEY, 6, proven="0", total="0")], ref, one=True))
    case("without a proof a difference in masks is counted",
         go([row(KEY, 6, proven="3")], ref)["with", "masks", "more"] == 1)
    case("another sensitive set is refused", broken([row(KEY, s="[[7, 7]]")], ref))
    case("a file without a row is refused", broken([], []))
    case("a set that is not hidden is refused", broken([row(KEY, hf="0.500000")], ref))
    case("another set of frequent patterns is refused", broken([row(KEY, frequent="51")], ref))
    case("a row that used weights is refused", broken([row(KEY, method="CutHide[VITAL_NODE, minimumPerSequence]")], ref))
    case("a missing row of CUT-HIDE is refused", broken([row(KEY)], [row("dbph")]))
    case("a stopped run is counted and left out", go([row(KEY, status="OT")], ref)["stopped"] == 1)
    case("a stopped official method is left out", go([row(KEY)], [ref[0], row("dbph", status="OT")])["dbph", "n"] == 0)
    cells = todo(REPO)
    counts = {b: len(v) for b, v in cells.items()}
    case("the blocks hold the cells of the official comparisons",
         counts == {"db-5": 34, "db-10": 27, "db-20": 21, "seq-1": 70, "seq-5": 48})
    case("every cell asks for the method without F_sigma(D) alone",
         all(dict(c["options"])["methods"] == KEY for v in cells.values() for c in v))
    flat = [tuple(c["options"]) + (c["scenario"],) for v in cells.values() for c in v]
    case("no cell stands twice", len(set(flat)) == len(flat))
    official = campaign.result_files(REPO, OFFICIAL)
    case("no official file makes one of these cells done",
         all(campaign.is_done(c, official) is None for v in cells.values() for c in v))
    print("self-test: %d/%d" % (sum(results), len(results)))
    return 0 if all(results) else 1


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    options = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    words = [a for a in argv if not a.startswith("--")]
    if len(words) != 1 or words[0] not in ("plan", "run", "report") or set(options) - {"machine", "workers"}:
        print(__doc__)
        return 2
    machine = options.get("machine", "dev")
    try:
        if words[0] == "report":
            report(REPO, machine)
            return 0
        cells = todo(REPO)
        files = campaign.result_files(REPO, machine)
        for block, planned in cells.items():
            print("%s: %d cells, %d to run" % (block, len(planned), sum(campaign.is_done(c, files) is None for c in planned)))
        if words[0] == "plan":
            return 0
        # Largest blocks last; each block has a log folder of its own, so a resumed run never overwrites another block.
        return max([seq.run_cells(REPO, machine, int(options.get("workers", "3")), cells[b], "no_mining_logs/" + b)
                    for b in ("seq-5", "seq-1", "db-5", "db-10", "db-20")])
    except Broken as problem:
        print("FAIL " + str(problem))
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

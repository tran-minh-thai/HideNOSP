# SPDX-License-Identifier: MIT
"""Compare the timed files of generation 14 with the count files of the same cells (preregistration section 40).

    python tools/timed_counts.py [--machine=ADMIN-PC] [--partial]
    python tools/timed_counts.py --self-test

A time describes the paper's method only if the code that was timed gives the output that was counted. For every cell of
the lots g14-steps-s1, -s5 and -s10 of tools/campaign.py:
  - each timed sensitive set is the first set its stratum has in the count file;
  - the timed runs of a method agree;
  - the number of masks (or of deleted events) and Lost, both measured with the symbols kept, equal the count row.
The count rows: CUT-HIDE, HHA and DBSH from the official SC3 files; CUT-HIDE without F_sigma(D) from the official SC3SENS
file with one pattern and from the files of tools/no_mining.py with several; the methods that delete from the files of
tools/deletion_release.py, lot main. A run stopped at its limit on either side is counted and left out. The number of
patterns of the band and the times are not compared.

Exit status 1 when a comparison fails, when nothing was compared, or when a timed or a count file is missing (with
--partial, a cell without a timed file or without a count file is listed only).
"""
import sys
from collections import Counter

sys.dont_write_bytecode = True
import campaign  # noqa: E402
import deletion_release  # noqa: E402
import no_mining  # noqa: E402
import seq_minimum as seq  # noqa: E402

Broken = seq.Broken
COUNTS = "dev"
OFFICIAL = no_mining.OFFICIAL
# lot -> (block of tools/no_mining.py, block of tools/deletion_release.py or None)
SOURCES = {"g14-steps-s1": ("db-1", "one"), "g14-steps-s5": ("db-5", "five"), "g14-steps-s10": ("db-10", None)}


def join(name, parts):
    """The rows of several count files of one cell; they must hold the same sensitive sets, each method once."""
    sets = None
    out = []
    for what, rows in parts:
        here = {(r["stratum"], r["sensitive_set"]) for r in rows}
        if not here or (sets is not None and here != sets):
            raise Broken("%s: the count file of %s holds other sensitive sets" % (name, what))
        sets = here
        out.extend(rows)
    return out


def count_rows(root, lot, position, official, counted, ledgers):
    mining_block, deletion_block = SOURCES[lot]
    c = no_mining.source_cells(root, mining_block)[position]
    methods = campaign.G14_LOTS[lot][1].split(",")
    reference, _ = no_mining.reference_rows(root, mining_block, c, official, None, ledgers)
    own = no_mining.own_cell(mining_block, c)
    uniform = campaign.is_done(own, official if mining_block == "db-1" else counted)
    if uniform is None:
        raise LookupError("CUT-HIDE without F_sigma(D)")
    parts = [("the official comparison", [r for r in reference if r["method_key"] in methods]),
             ("CUT-HIDE without F_sigma(D)", seq.rows_of(uniform))]
    if deletion_block:
        d = deletion_release.source_cells(root, deletion_block)[position]
        if seq.label(d) != seq.label(c):
            raise Broken("%s: the lists of cells differ (%s, %s)" % (lot, seq.label(c), seq.label(d)))
        path = campaign.is_done(deletion_release.own_cell(d, "main"), counted)
        if path is None:
            raise LookupError("the methods that delete")
        parts.append(("the methods that delete", seq.rows_of(path)))
    return c, parts


def compare(root, machine, partial=False, write=print):
    timed = campaign.result_files(root, machine)
    official = campaign.result_files(root, OFFICIAL)
    counted = campaign.result_files(root, COUNTS)
    ledgers = {g: no_mining.ledger_files(root, g) for g in ("3", "8")}
    total, untimed, uncounted = Counter(), [], []
    for lot in campaign.G14_BATCHES:
        for i, z in enumerate(campaign.batch_cells(root, lot)):
            name = lot + " " + seq.label(z)
            path = campaign.is_done(z, timed)
            if path is None:
                untimed.append(name)
                continue
            try:
                c, parts = count_rows(root, lot, i, official, counted, ledgers)
            except LookupError as missing:
                uncounted.append("%s (%s)" % (name, missing.args[0]))
                continue
            if seq.label(c) != seq.label(z):
                raise Broken("%s stands where the count run has %s" % (name, seq.label(c)))
            t = seq.compare_timed(name, seq.rows_of(path), join(name, parts))
            total.update(t)
            total["cells"] += 1
            write("%-66s sets %d  rows compared %2d  stopped when timed %d, when counted %d"
                  % (name, t["sets"], t["compared"], t["stopped when timed"], t["stopped when counted"]))
    write("cells: %d compared, %d without a timed file of %s, %d without a count file"
          % (total["cells"], len(untimed), machine, len(uncounted)))
    for name in uncounted:
        write("  no count file yet: " + name)
    write("method and set pairs: %d equal to their count row, none differing; %d stopped when timed, %d when counted"
          % (total["compared"], total["stopped when timed"], total["stopped when counted"]))
    keys = sorted({m for _, methods in campaign.G14_LOTS.values() for m in methods.split(",")})
    write("per method: " + ", ".join("%s %d" % (m, total[m]) for m in keys))
    if not total["compared"]:
        raise Broken("no timed row was compared")
    if (untimed or uncounted) and not partial:
        raise Broken("%d cells without a timed file, %d without a count file, e.g. %s"
                     % (len(untimed), len(uncounted), (untimed + uncounted)[0]))
    return total


def self_test():
    results = []

    def case(name, ok):
        results.append(bool(ok))
        print("%-100s %s" % (name, "ok" if ok else "FAILED"))

    def row(key, masks=5, lost=3, s="[[1, 2]]", stratum="p50", status=""):
        return dict(method_key=key, mask_count=str(masks), lost=str(lost), sensitive_set=s, stratum=stratum, status=status)

    def refused(timed_rows, parts):
        try:
            seq.compare_timed("cell", timed_rows, join("cell", parts))
        except Broken:
            return True
        return False

    keep, free, gone = [row("hha", 7, 4)], [row("cut-hide-uniform")], [row("hha-deleting", 9, 6)]
    parts = [("a", keep), ("b", free), ("c", gone)]
    good = keep + free + gone
    case("equal rows pass, three pairs", seq.compare_timed("cell", good, join("cell", parts))["compared"] == 3)
    case("one deletion more is refused", refused(keep + free + [row("hha-deleting", 10, 6)], parts))
    case("one lost pattern more is refused", refused(keep + [row("cut-hide-uniform", 5, 4)] + gone, parts))
    case("a method without a count row is refused", refused(good + [row("dbsh")], parts))
    case("a count file with other sets is refused", refused(good, parts[:2] + [("c", [row("hha-deleting", 9, 6, s="[[7]]")])]))
    case("an empty count file is refused", refused(good, parts[:2] + [("c", [])]))
    case("a run stopped when timed is left out",
         seq.compare_timed("cell", keep + free + [row("hha-deleting", status="OT")], join("cell", parts))["compared"] == 2)
    official = campaign.result_files(campaign.REPO, OFFICIAL)
    counted = campaign.result_files(campaign.REPO, COUNTS)
    ledgers = {g: no_mining.ledger_files(campaign.REPO, g) for g in ("3", "8")}
    found = 0
    for lot in campaign.G14_BATCHES:
        cells, sources = campaign.batch_cells(campaign.REPO, lot), no_mining.source_cells(campaign.REPO, SOURCES[lot][0])
        case("%s: the cells stand in the order of their count cells" % lot,
             [seq.label(c) for c in cells] == [seq.label(c) for c in sources])
        for i in range(len(cells)):
            try:
                parts = count_rows(campaign.REPO, lot, i, official, counted, ledgers)[1]
            except LookupError:
                continue
            have = {r["method_key"] for r in join(lot, parts)}
            found += set(campaign.G14_LOTS[lot][1].split(",")) == have
    case("the real count files give a row of every timed method (%d cells)" % found, found >= 27)
    print("self-test: %d/%d" % (sum(results), len(results)))
    return 0 if all(results) else 1


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    options = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    if set(options) - {"machine"} or [a for a in argv if "=" not in a and a != "--partial"]:
        print(__doc__)
        return 2
    try:
        compare(campaign.REPO, options.get("machine", OFFICIAL), "--partial" in argv)
    except Broken as problem:
        print("FAIL " + str(problem))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

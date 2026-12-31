#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The release without mask symbols: how many events each method deletes, and what the released logs lose and gain.

    python tools/deletion_release.py plan   [--machine=dev]
    python tools/deletion_release.py run    [--machine=dev] [--workers=3] [--lot=main|sbsh]
    python tools/deletion_release.py report [--machine=dev] [--lot=main]
    python tools/deletion_release.py --self-test

The events of R are deleted instead of masked and the sequences close up (preregistration section 39). CUT-HIDE solves
that problem itself (cut-hide-deleting with the weights of F_sigma(D), cut-hide-uniform-deleting without F_sigma(D));
a baseline masks, the masked events are deleted, and it runs again on the shortened sequences until every sensitive
pattern is below sigma (<baseline>-deleting). Everything is run as SC5, whose second file SC5DEL counts hiding failure,
Lost and Ghost on the released database.

Blocks: one, the 54 one-pattern cells of g10-del; five, the 34 five-pattern cells of g3-sc3-s5. Lots: main holds
CUT-HIDE, HHA and DBSH; sbsh holds the two variants of SBSH, which mine F_sigma again before every round.

report joins each set with the official run of CUT-HIDE that keeps the symbols, and prints per block and kind of pattern
the totals of deleted events, Lost and Ghost, and the sets with fewer, as many and more. It exits with 1 when a cell is
missing, the sensitive sets of a cell differ, a released database is not hidden, or, with one pattern, CUT-HIDE deletes
fewer events than it masks, more than another method, or another number with than without F_sigma(D).
"""
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import campaign  # noqa: E402
import no_mining  # noqa: E402
import report_only  # noqa: E402
import seq_minimum as seq  # noqa: E402
from seq_minimum import Broken  # noqa: E402

REPO = HERE.parent
OURS, UNIFORM = "cut-hide-deleting", "cut-hide-uniform-deleting"
LOTS = {"main": (OURS, UNIFORM, "hha-deleting", "dbsh-deleting"), "sbsh": ("sbsh-r1-deleting", "sbsh-rmax-deleting")}
BLOCKS = ("one", "five")
MASKING = "cut-hide-rw-ls"     # with five patterns this key is cut-hide


def source_cells(root, block):
    return campaign.batch_cells(root, "g10-del" if block == "one" else "g3-sc3-s5")


def own_cell(c, lot):
    options = [(k, ",".join(LOTS[lot]) if k == "methods" else v) for k, v in c["options"]]
    if "epsilon" not in dict(options):
        at = [k for k, _ in options].index("closure")
        options = options[:at] + [("epsilon", "0.5")] + options[at:]
    return dict(c, scenario="SC5", options=options)


def deleted_rows(path):
    """The rows of SC5DEL next to a file of SC5."""
    other = path.with_name(path.name.replace("SC5_", "SC5DEL_", 1))
    if other == path or not other.is_file():
        raise Broken("no SC5DEL file next to %s" % path.name)
    return seq.rows_of(other)


def masked_rows(root, block, c, official, ledgers):
    if block == "one":
        path = campaign.is_done(c, official)
        if path is None:
            raise Broken("no official file for %s" % seq.label(c))
        return seq.rows_of(path)
    return no_mining.reference_rows(root, "db-5", c, official, None, ledgers)[0]


def gather(name, rows, masked, block, keys):
    """One record per sensitive set: masks of CUT-HIDE and, per method, (deleted, Lost, Ghost) or None when stopped."""
    own, ref = seq.by_instance(rows), seq.by_instance(masked)
    if not own or set(own) != set(ref):
        raise Broken("%s: the sensitive sets differ (%d here, %d official)" % (name, len(own), len(ref)))
    out = []
    for key in sorted(own):
        if MASKING not in ref[key] or ref[key][MASKING]["status"]:
            raise Broken("%s: set %s has no finished official row of CUT-HIDE" % (name, key))
        record = {"set": key, "masks": int(ref[key][MASKING]["mask_count"])}
        for k in keys:
            row = own[key].get(k)
            if row is None or row["status"]:
                record[k] = None        # SC5 writes no row of SC5DEL for a run stopped at the limit
                continue
            if float(row["hf_deleted"]) != 0:
                raise Broken("%s: set %s: the release of %s is not hidden" % (name, key, k))
            if row["frequent_before"] != ref[key][MASKING]["frequent_before"]:
                raise Broken("%s: set %s: another number of frequent patterns" % (name, key))
            record[k] = (int(row["mask_count"]), int(row["lost_deleted"]), int(row["ghost_deleted"]))
        for k in (OURS, UNIFORM):
            if k in keys and record[k] is None:
                raise Broken("%s: set %s: %s did not finish" % (name, key, k))
        if block == "one" and OURS in keys:
            least = record[OURS][0]
            if least != record[UNIFORM][0]:
                raise Broken("%s: set %s: two least numbers of deletions, %d and %d" % (name, key, least, record[UNIFORM][0]))
            if least < record["masks"]:
                raise Broken("%s: set %s: %d deletions, fewer than the least %d masks" % (name, key, least, record["masks"]))
            for k in keys:
                if record[k] is not None and record[k][0] < least:
                    raise Broken("%s: set %s: %s deletes %d events, the least number is %d" % (name, key, k, record[k][0], least))
        out.append(record)
    return out


def collect(root, machine, lots=("main",), counts_missing=None):
    """{(block, kind): [records]} over the blocks; the lots of one cell are joined set by set."""
    own_files, official = campaign.result_files(root, machine), campaign.result_files(root, no_mining.OFFICIAL)
    ledgers = {g: no_mining.ledger_files(root, g) for g in ("3", "8")}
    keys = [k for lot in lots for k in LOTS[lot]]
    out, missing = {}, []
    for block in BLOCKS:
        for c in report_only.cells(source_cells(root, block)):
            paths = [campaign.is_done(own_cell(c, lot), own_files) for lot in lots]
            if None in paths:
                missing.append("%s %s" % (block, seq.label(c)))
                continue
            rows = [r for p in paths for r in deleted_rows(p)]
            options = dict(c["options"])
            for record in gather(block + " " + seq.label(c), rows, masked_rows(root, block, c, official, ledgers), block, keys):
                record.update(dataset=Path(options["dataset"]).stem, sigma=options["sigma"], gmax=options["gmax"])
                out.setdefault((block, options["patternKind"]), []).append(record)
    if missing and counts_missing is None:
        raise Broken("%d cells have no complete file, e.g. %s" % (len(missing), missing[0]))
    if counts_missing is not None:
        counts_missing.extend(missing)
    return out


def tally(records, key, against):
    """Totals over the sets on which both finish: against is "masks" or a method key."""
    t = Counter()
    for r in records:
        if r[key] is None or r[against] is None:
            continue
        t["n"] += 1
        pairs = [("deleted", r[key][0], r["masks"])] if against == "masks" else [
            (what, r[key][i], r[against][i]) for i, what in enumerate(("deleted", "lost", "ghost"))]
        for what, a, b in pairs:
            t[what, "here"] += a
            t[what, "there"] += b
            t[what, "fewer" if a < b else "equal" if a == b else "more"] += 1
    return t


def report(root, machine, lots, write=print):
    groups = collect(root, machine, lots)
    keys = [k for lot in lots for k in LOTS[lot]]
    for (block, kind), records in sorted(groups.items(), reverse=True):
        write("%s, %s items: %d sets, %d datasets" % (block, kind, len(records), len({r["dataset"] for r in records})))
        for key in (OURS, UNIFORM):
            for against in ["masks"] + [k for k in keys if k != key and not (key == UNIFORM and k == OURS)]:
                t = tally(records, key, against)
                write("  %-26s against %-26s n=%4d" % (key, against, t["n"]) + "".join(
                    "  %s %d vs %d (%d, %d, %d)" % ((what,) + tuple(t[what, k] for k in ("here", "there", "fewer", "equal", "more")))
                    for what in ("deleted", "lost", "ghost") if (what, "here") in t))
    return groups


def self_test():
    results = []

    def case(name, ok):
        results.append(bool(ok))
        print("%-100s %s" % (name, "ok" if ok else "FAILED"))

    def row(key, deleted, lost=1, ghost=0, hf="0.000000", status="", frequent="50", s="[[1, 2]]"):
        return dict(method_key=key, mask_count=str(deleted), lost_deleted=str(lost), ghost_deleted=str(ghost), hf_deleted=hf,
                    status=status, frequent_before=frequent, sensitive_set=s)

    def official(masks=5, status="", frequent="50", s="[[1, 2]]"):
        return [dict(method_key=MASKING, mask_count=str(masks), status=status, frequent_before=frequent, sensitive_set=s)]

    keys = LOTS["main"]

    def rows(ours=6, uniform=6, hha=9, dbsh=6, **more):
        return [row(OURS, ours, **more), row(UNIFORM, uniform), row("hha-deleting", hha), row("dbsh-deleting", dbsh)]

    def broken(own, ref, block="one"):
        try:
            gather("cell", own, ref, block, keys)
        except Broken:
            return True
        return False

    good = gather("cell", rows(), official(), "one", keys)
    t = tally(good, OURS, "hha-deleting")
    case("a cell in order is counted", len(good) == 1 and t["n"] == 1 and t["deleted", "fewer"] == 1
         and t["lost", "equal"] == 1 and tally(good, OURS, "dbsh-deleting")["deleted", "equal"] == 1
         and tally(good, OURS, "masks")["deleted", "more"] == 1)
    case("a release that is not hidden is refused", broken(rows(hf="1.000000"), official()))
    case("fewer deletions than least masks with one pattern are refused", broken(rows(4, 4), official()))
    case("a method below the least number of deletions is refused", broken(rows(dbsh=5), official()))
    case("two different least numbers are refused", broken(rows(6, 7), official()))
    case("with five patterns none of these three is an error", not broken(rows(4, 7, dbsh=3), official(), "five"))
    case("another sensitive set is refused", broken(rows(), official(s="[[7]]")))
    case("an empty file is refused", broken([], []))
    case("another number of frequent patterns is refused", broken(rows(), official(frequent="51")))
    case("an official run that stopped is refused", broken(rows(), official(status="OT")))
    case("a run of CUT-HIDE without a row is refused", broken(rows()[1:], official()))
    left = gather("cell", rows()[:3], official(), "one", keys)
    case("a baseline without a row is left out, not counted as zero", tally(left, OURS, "dbsh-deleting")["n"] == 0
         and tally(left, OURS, "hha-deleting")["n"] == 1)
    cells = {b: source_cells(REPO, b) for b in BLOCKS}
    case("the blocks hold 54 and 34 cells", [len(cells[b]) for b in BLOCKS] == [54, 34])
    case("every cell has g- = 0 and one or five patterns", all(dict(c["options"])["gmin"] == "0" and dict(c["options"])
         ["sensitiveSize"] == {"one": "1", "five": "5"}[b] for b in BLOCKS for c in cells[b]))
    files = campaign.result_files(REPO, no_mining.OFFICIAL)
    case("no official file makes one of these cells done", all(campaign.is_done(own_cell(c, lot), files) is None
         for b in BLOCKS for c in cells[b] for lot in LOTS))
    case("every one-pattern cell has its official file", all(campaign.is_done(c, files) for c in cells["one"]))
    print("self-test: %d/%d" % (sum(results), len(results)))
    return 0 if all(results) else 1


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    options = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    words = [a for a in argv if not a.startswith("--")]
    lots = tuple(options.get("lot", "main").split(","))
    if len(words) != 1 or words[0] not in ("plan", "run", "report") or set(options) - {"machine", "workers", "lot"} \
            or set(lots) - set(LOTS):
        print(__doc__)
        return 2
    machine = options.get("machine", "dev")
    try:
        if words[0] == "report":
            report(REPO, machine, lots)
            return 0
        files = campaign.result_files(REPO, machine)
        todo = [(b, lot, [own_cell(c, lot) for c in source_cells(REPO, b)]) for lot in lots for b in BLOCKS]
        for b, lot, planned in todo:
            print("%s, lot %s: %d cells, %d to run" % (b, lot, len(planned), sum(campaign.is_done(c, files) is None for c in planned)))
        if words[0] == "plan":
            return 0
        return max([seq.run_cells(REPO, machine, int(options.get("workers", "3")), planned, "deletion_logs/%s-%s" % (b, lot))
                    for b, lot, planned in todo])
    except Broken as problem:
        print("FAIL " + str(problem))
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

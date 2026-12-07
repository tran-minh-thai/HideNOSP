# SPDX-License-Identifier: MIT
"""Check that two timed files (SC6STEPS or SC6) agree on what does not depend on the machine or on the speed
of the code: the number of masks and Lost of every method on every sensitive set.

Used when a change is meant to make a method faster without changing its output, and when timed rows are
measured again: the new rows must have the same mask_count and lost as the reference rows, exactly.

    python tools/compare_step_counts.py <reference file or directory> <new file> [<new file> ...]
    python tools/compare_step_counts.py --self-test

A directory as reference means every SC6STEPS_*.csv and SC6_*.csv file in it (both carry the key columns and
mask_count, lost, status). A row is keyed by the problem and the closure
rule of its file (the header lines "# mode" and "# closure": HIDE-DB and HIDE-SEQ with r = 1 run the same
cells with different results), the dataset (path separator normalised), gap, sigma, pattern kind, size of the
sensitive set, the set itself and the method key; rows
with a status (OT, OOM) and the mine-frequent rows are left out and counted. Within one file every
repetition of a key must agree; across files, every key present on both sides is compared.

Exit status 0 when at least one key was compared and none differs; 1 when a key differs, when the
repetitions of one file disagree, or when no key could be compared; 2 on a usage error.
"""
import csv
import io
import sys
import tempfile
from pathlib import Path

HEADER_KEY = ("mode", "closure")
KEY = ("dataset", "gap", "sigma", "pattern_kind", "sensitive_size", "sensitive_set", "method_key")


def read_counts(path):
    """{key: (mask_count, lost)} of one file, the number of rows left out, and the disagreements inside it."""
    text = Path(path).read_text(encoding="utf-8")
    header = {}
    for line in text.splitlines():
        if line.startswith("# ") and " " in line[2:]:
            name, value = line[2:].split(" ", 1)
            header.setdefault(name, value.strip())
    file_key = tuple(header.get(k, "") for k in HEADER_KEY)
    rows = csv.DictReader(io.StringIO("\n".join(l for l in text.splitlines() if not l.startswith("#"))))
    counts, skipped, inner = {}, 0, []
    for r in rows:
        if r["method_key"] == "mine-frequent" or r["status"]:
            skipped += 1
            continue
        r = dict(r, dataset=r["dataset"].replace("\\", "/"))
        key = file_key + tuple(r[k] for k in KEY)
        value = (r["mask_count"], r["lost"])
        if key in counts and counts[key] != value:
            inner.append((path, key, counts[key], value))
        counts.setdefault(key, value)
    return counts, skipped, inner


def files_of(arg):
    p = Path(arg)
    return sorted(list(p.glob("SC6STEPS_*.csv")) + list(p.glob("SC6_*.csv"))) if p.is_dir() else [p]


def compare(reference_args, new_args, out=sys.stdout):
    reference, new, skipped, inner = {}, {}, 0, []
    for side, args in ((reference, reference_args), (new, new_args)):
        for a in args:
            for f in files_of(a):
                c, s, i = read_counts(f)
                skipped += s
                inner += i
                for k, v in c.items():
                    if k in side and side[k] != v:
                        inner.append((f, k, side[k], v))
                    side.setdefault(k, v)
    common = sorted(set(reference) & set(new))
    differ = [(k, reference[k], new[k]) for k in common if reference[k] != new[k]]
    only_new = len(set(new) - set(reference))
    print("keys compared: %d (reference %d, new %d, new keys without a reference: %d); rows left out "
          "(mine-frequent or with a status): %d" % (len(common), len(reference), len(new), only_new, skipped),
          file=out)
    methods = sorted({k[-1] for k in common})
    for m in methods:
        n = sum(1 for k in common if k[-1] == m)
        d = sum(1 for k, _, _ in differ if k[-1] == m)
        print("  %-28s compared %5d  differ %d" % (m, n, d), file=out)
    for f, k, a, b in inner:
        print("REPETITIONS DISAGREE in %s: %s %s vs %s" % (f, k, a, b), file=out)
    for k, a, b in differ:
        print("DIFFER %s: reference (masks, lost) = %s, new = %s" % (k, a, b), file=out)
    if not common:
        print("NOTHING COMPARED: no key is present in both the reference and the new files", file=out)
        return 1
    return 1 if differ or inner else 0


HEADER = ("dataset,shape,gap,sigma,pattern_kind,sensitive_size,sensitive_set,stratum,method_key,repetition,step,"
          "wall_ms,total_ms,heap_before_mb,peak_heap_sampled_mb,peak_heap_pools_mb,mask_count,lost,status")


def _file(directory, name, rows, mode="HIDE_DB"):
    p = Path(directory) / name
    p.write_text("# run test\n# closure necessary\n# mode " + mode + "\n" + HEADER + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return p


def _sc6(directory, name, method, masks, lost):
    header = ("dataset,gap,sigma,pattern_kind,sensitive_size,sensitive_set,stratum,method_key,method,reads_frequent,"
              "mask_count,lost,wall_ms_mean,wall_ms_sd,cpu_ms_mean,repetitions,warmups,note,status")
    row = 'datasets/x.txt,"[0,1]",10,repeated,1,"[[1, 2]]",p50,%s,name,true,%d,%d,1.0,0.1,1.0,15,1,,' % (
        method, masks, lost)
    p = Path(directory) / name
    p.write_text("# run test\n# closure necessary\n" + header + "\n" + row + "\n", encoding="utf-8")
    return p if name.startswith("j") else p.parent


def _row(method, masks, lost, rep=1, ds="datasets/x.txt", status=""):
    return '%s,"1 sequences, 2 events","[0,1]",10,repeated,1,"[[1, 2]]",p50,%s,%d,weights,1.0,2.0,1,1,1,%s,%s,%s' % (
        ds, method, rep, masks if not status else "", lost if not status else "", status)


def self_test():
    sink = io.StringIO()
    with tempfile.TemporaryDirectory() as d:
        ref = _file(d, "SC6STEPS_ref.csv", [_row("cut-hide", 5, 2), _row("cut-hide", 5, 2, rep=2), _row("hha", 7, 3)])
        cases = {
            "identical rows pass": (_file(d, "a.csv", [_row("cut-hide", 5, 2, ds="datasets\\x.txt")]), 0),
            "a changed Lost is caught": (_file(d, "b.csv", [_row("cut-hide", 5, 1)]), 1),
            "a changed mask count is caught": (_file(d, "c.csv", [_row("cut-hide", 6, 2)]), 1),
            "repetitions that disagree are caught": (
                _file(d, "e.csv", [_row("cut-hide", 5, 2), _row("cut-hide", 5, 3, rep=2)]), 1),
            "nothing in common is not a pass": (_file(d, "f.csv", [_row("dbsh", 5, 2)]), 1),
            "the same cell under HIDE-SEQ is another key, not a disagreement": (
                [str(ref), str(_file(d, "SC6STEPS_seq.csv", [_row("cut-hide", 9, 4)], mode="HIDE_SEQ, r = 1"))],
                _file(d, "h.csv", [_row("cut-hide", 5, 2)]), 0),
            "a HIDE-SEQ row is compared with the HIDE-SEQ reference": (
                [str(ref), str(_file(d, "SC6STEPS_seq2.csv", [_row("cut-hide", 9, 4)], mode="HIDE_SEQ, r = 1"))],
                _file(d, "i.csv", [_row("cut-hide", 9, 5)], mode="HIDE_SEQ, r = 1"), 1),
            "an SC6 file in the reference directory is read": (
                [str(_sc6(d, "SC6_ref.csv", "cut-hide", 5, 2))], _sc6(d, "j.csv", "cut-hide", 5, 2), 0),
            "a row with a status is left out, not compared": (
                _file(d, "g.csv", [_row("cut-hide", 0, 0, status="OOM"), _row("hha", 7, 3)]), 0),
        }
        failed = 0
        for name, case in cases.items():
            refs, new, expected = case if len(case) == 3 else ([str(ref)], case[0], case[1])
            got = compare(refs, [str(new)], out=sink)
            ok = got == expected
            failed += not ok
            print("%s: %s (exit %d, expected %d)" % ("pass" if ok else "FAIL", name, got, expected))
    print("self-test: %d/%d cases pass" % (len(cases) - failed, len(cases)))
    return 1 if failed else 0


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    return compare([argv[0]], argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

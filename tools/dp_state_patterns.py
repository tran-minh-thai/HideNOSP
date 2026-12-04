# SPDX-License-Identifier: MIT
"""List the sensitive patterns that CUT-HIDE hid in the stored invariant runs, for the DPSTATES census.

Reads every scenario file in results-invariant/ that has the columns gap and sensitive_set, keeps the
rows of the CUT-HIDE methods (method_key starting with cut-hide; files without a method_key column
are all CUT-HIDE rows), and writes one line per distinct (dataset, format, gap, pattern):

    python tools/dp_state_patterns.py <output.tsv>
    python tools/dp_state_patterns.py self-test
"""
import csv
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def quads_of(lines):
    """Distinct (dataset, format, gap, pattern) of one result file, given its lines."""
    opt = next((l for l in lines if l.startswith("# options ")), None)
    body = [l for l in lines if not l.startswith("#")]
    if opt is None or not body:
        return set()
    o = dict(re.findall(r"(\w+)=([^,}]+)", opt[len("# options "):]))
    reader = csv.DictReader(body)
    if "sensitive_set" not in reader.fieldnames or "gap" not in reader.fieldnames:
        return set()
    has_method = "method_key" in reader.fieldnames
    out = set()
    for r in reader:
        if has_method and not r["method_key"].startswith("cut-hide"):
            continue
        for p in json.loads(r["sensitive_set"]):
            out.add((o["dataset"], o["format"], r["gap"], " ".join(map(str, p))))
    return out


def collect():
    quads, files = set(), 0
    for path in sorted(glob.glob(os.path.join(ROOT, "results-invariant", "SC*.csv"))):
        with open(path, encoding="utf-8") as h:
            q = quads_of(h.read().splitlines())
        files += bool(q)
        quads |= q
    return quads, files


def self_test():
    head = ["# options {dataset=datasets/x.txt, format=SPMF, gmin=0}",
            "dataset,gap,sensitive_set,method_key"]
    ok = []
    q = quads_of(head + ['x,"[0,1]","[[1, 2], [3]]",cut-hide-rw-ls', 'x,"[0,1]","[[9]]",hha'])
    ok.append(("CUT-HIDE rows kept, baseline rows dropped",
               q == {("datasets/x.txt", "SPMF", "[0,1]", "1 2"), ("datasets/x.txt", "SPMF", "[0,1]", "3")}))
    q = quads_of(head[:1] + ["dataset,gap,pattern", 'x,"[0,1]","1 2"'])
    ok.append(("a file without sensitive_set gives nothing", q == set()))
    q = quads_of(["dataset,gap,sensitive_set", 'x,"[0,1]","[[1]]"'])
    ok.append(("a file without options gives nothing", q == set()))
    for name, v in ok:
        print("%-4s %s" % ("OK" if v else "FAIL", name))
    print("self-test: %d/%d" % (sum(v for _, v in ok), len(ok)))
    return 0 if all(v for _, v in ok) else 1


def main(argv):
    if argv[:1] == ["self-test"]:
        return self_test()
    if len(argv) != 1:
        print(__doc__)
        return 1
    quads, files = collect()
    os.makedirs(os.path.dirname(os.path.abspath(argv[0])), exist_ok=True)
    with open(argv[0], "w", newline="", encoding="utf-8") as h:
        h.write("dataset\tformat\tgap\tpattern\n")
        for q in sorted(quads):
            h.write("\t".join(q) + "\n")
    print("%d distinct (dataset, format, gap, pattern) from %d files -> %s" % (len(quads), files, argv[0]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

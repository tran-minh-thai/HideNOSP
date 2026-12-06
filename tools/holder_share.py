# SPDX-License-Identifier: MIT
"""How much of each database the weight step of CUT-HIDE has to visit: per sensitive set of the timed step files
(SC6STEPS, one sensitive pattern), the number of sequences that hold an occurrence of the pattern under the gap of
the cell, their share of the events, and the share of the weight step in the time of CUT-HIDE with the adaptive
weight and local search on that set.

Masks go only to positions of an occurrence of the sensitive pattern, so the weights of the other sequences are
never read; this tool measured how much work computing them everywhere cost, before the weight step was restricted
to the holding sequences. The holder counts are a property of the data (exact, machine-independent); the step
shares come from the timed files given.

    python tools/holder_share.py <directory or SC6STEPS file> [...]

Prints one line per dataset (medians over its sets) and the overall median holder share.
"""
import csv
import io
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def load(dataset):
    sequences = []
    for line in (REPO / dataset).read_text(encoding="utf-8").splitlines():
        if line.startswith("@") or not line.strip():
            continue
        sequences.append([int(x) for x in line.split() if x not in ("-1", "-2")])
    return sequences


def holds(sequence, pattern, gmin, gmax):
    """True when the sequence has an occurrence of the pattern with every gap in [gmin, gmax]."""
    ends = [i for i, x in enumerate(sequence) if x == pattern[0]]
    for item in pattern[1:]:
        following = set()
        for e in ends:
            for i in range(e + 1 + gmin, min(len(sequence) - 1, e + 1 + gmax) + 1):
                if sequence[i] == item:
                    following.add(i)
        if not following:
            return False
        ends = sorted(following)
    return True


def main(argv):
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    files = []
    for a in argv:
        p = Path(a)
        files += sorted(p.glob("SC6STEPS_*.csv")) if p.is_dir() else [p]
    steps, total = defaultdict(lambda: defaultdict(float)), {}
    for f in files:
        text = f.read_text(encoding="utf-8")
        for r in csv.DictReader(io.StringIO("\n".join(l for l in text.splitlines() if not l.startswith("#")))):
            if (r["sensitive_size"] != "1" or r["method_key"] != "cut-hide-rw-ls" or r["status"]
                    or r["repetition"] != "1"):
                continue
            key = (r["dataset"].replace("\\", "/"), r["gap"], r["sigma"], r["sensitive_set"])
            steps[key][r["step"]] += float(r["wall_ms"])
            total[key] = float(r["total_ms"])
    if not steps:
        print("no set with one sensitive pattern and a timed cut-hide-rw-ls row in the files given")
        return 1
    cache, rows = {}, []
    for key in steps:
        dataset, gap, sigma, sensitive = key
        if dataset not in cache:
            cache[dataset] = load(dataset)
        sequences = cache[dataset]
        gmin, gmax = json.loads(gap)
        pattern = json.loads(sensitive)[0]
        holding = [s for s in sequences if holds(s, pattern, gmin, gmax)]
        events = sum(map(len, sequences))
        rows.append((Path(dataset).stem, len(sequences), len(holding), sum(map(len, holding)) / events,
                     steps[key]["weights"] / total[key]))
    by = defaultdict(list)
    for r in rows:
        by[r[0]].append(r)
    print("%-18s %5s %8s %14s %22s %20s" % ("dataset", "sets", "N", "holders (med)", "holder event share (med)",
                                            "weight step share (med)"))
    for name, v in sorted(by.items()):
        print("%-18s %5d %8d %14.0f %22.4f %20.2f" % (name, len(v), v[0][1], statistics.median(x[2] for x in v),
                                                     statistics.median(x[3] for x in v),
                                                     statistics.median(x[4] for x in v)))
    shares = [r[3] for r in rows]
    print("all: %d sets, median holder event share %.4f, sets with a holder share below 0.10: %d" % (
        len(rows), statistics.median(shares), sum(1 for x in shares if x < 0.10)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

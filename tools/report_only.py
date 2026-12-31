#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The datasets that are reported and never pooled, and the filters every table tool applies to its input.

    python tools/report_only.py --self-test

protein_sdb1 shares most of its sequences with protein_sdb4, so a count, a median or a test over both counts the same
sequences twice. The tests left it out from the start (preregistration section 11, point 5); every other comparison
leaves it out since preregistration section 42. It stays in the checks of correctness and in the table of the datasets.
A file or a cell that names no dataset stops the run instead of being kept.
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
NAMES = ("protein_sdb1",)


def name_of(text):
    return Path(str(text).replace("\\", "/")).stem


def pooled(dataset):
    return name_of(dataset) not in NAMES


def dataset_of(path):
    """The dataset named in the '# options {...}' line of a result file."""
    with open(path, encoding="utf-8", newline="") as handle:
        for line in handle:
            if not line.startswith("#"):
                break
            if line.startswith("# options "):
                for part in line[len("# options "):].strip().strip("{}").split(", "):
                    if part.startswith("dataset="):
                        return name_of(part[len("dataset="):])
    raise ValueError("%s: no dataset in the options line" % Path(path).name)


def files(paths):
    return [p for p in paths if pooled(dataset_of(p))]


def cells(planned):
    return [c for c in planned if pooled(dict(c["options"])["dataset"])]


def self_test():
    import tempfile
    import preregistered_analysis as pa
    results = []

    def case(name, ok):
        results.append(bool(ok))
        print("%-80s %s" % (name, "ok" if ok else "FAILED"))

    case("the same names as the locked analysis", NAMES == pa.LOCKED.REPORT_ONLY)
    case("protein_sdb1 is left out, with either separator", not pooled("datasets/protein_sdb1.txt")
         and not pooled("datasets\\protein_sdb1.txt"))
    case("protein_sdb4 and haup_sdb1 are kept", pooled("datasets/protein_sdb4.txt") and pooled("haup_sdb1.txt"))
    with tempfile.TemporaryDirectory() as folder:
        made = []
        for k, name in enumerate(("protein_sdb1", "protein_sdb4")):
            p = Path(folder) / ("SC3_%d.csv" % k)
            p.write_text("# host X\n# options {machine=X, dataset=datasets/%s.txt, sigma=1}\na\n1\n" % name, encoding="utf-8")
            made.append(p)
        case("a file of protein_sdb1 is dropped, the other kept", files(made) == [made[1]])
        made[0].write_text("# host X\na\n1\n", encoding="utf-8")
        try:
            files(made)
            case("a file without a dataset stops the run", False)
        except ValueError:
            case("a file without a dataset stops the run", True)
    case("a planned cell of protein_sdb1 is dropped",
         len(cells([{"options": [("dataset", "datasets/%s.txt" % n)]} for n in ("protein_sdb1", "bible")])) == 1)
    print("%d/%d" % (sum(results), len(results)))
    return 0 if all(results) else 1


if __name__ == "__main__":
    if sys.argv[1:] != ["--self-test"]:
        print(__doc__)
        sys.exit(1)
    sys.exit(self_test())

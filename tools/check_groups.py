# SPDX-License-Identifier: MIT
"""Check that every number and every table of the paper-number files belongs to exactly one evaluation group.

The groups and the patterns that assign keys to them are in config/experiment_groups.tsv. A key matched by no line is
an orphan; a key matched by two lines is claimed by two groups. Either makes the tool exit 1, so that no quantity is
reported in two groups and none is left without a group. Tables of the group "mixed" carry two groups' quantities and
are listed: they must be split before they enter the manuscript.

Usage:
    python tools/check_groups.py                 # the files of results-invariant/ and results/
    python tools/check_groups.py --families      # also a table: key family -> group, keys, quantity
    python tools/check_groups.py --self-test
"""
import collections
import io
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "config" / "experiment_groups.tsv"
RUNS = ROOT / "config" / "run_groups.tsv"
NUMBER_FILES = (ROOT / "results-invariant" / "paper_numbers.json", ROOT / "results" / "paper_numbers_timing.json")
GROUPS = ("setup", "correctness", "exposure", "masks", "lost", "cost", "mixed")


def read_rules(path):
    rules = []
    with io.open(path, encoding="utf-8") as handle:
        lines = [l.rstrip("\r\n") for l in handle if l.strip() and not l.startswith("#")]
    header = lines[0].split("\t")
    if header != ["kind", "pattern", "group", "quantity", "source"]:
        raise SystemExit("%s: header %s not understood" % (path, header))
    for n, line in enumerate(lines[1:], 2):
        f = line.split("\t")
        if len(f) != 5 or f[0] not in ("value", "table") or f[2] not in GROUPS:
            raise SystemExit("%s: line %d not understood: %r" % (path, n, line))
        rules.append({"kind": f[0], "pattern": re.compile(f[1]), "text": f[1], "group": f[2], "quantity": f[3]})
    return rules


def check_runs(path):
    """Problems of config/run_groups.tsv: a malformed line, an unknown group, a setting name carrying a run code."""
    problems = []
    with io.open(path, encoding="utf-8") as handle:
        lines = [l.rstrip("\r\n") for l in handle if l.strip() and not l.startswith("#")]
    if lines[0].split("\t") != ["code", "group", "quantity", "setting"]:
        return ["%s: header %r not understood" % (path.name, lines[0])]
    seen = set()
    for n, line in enumerate(lines[1:], 2):
        f = line.split("\t")
        if len(f) != 4 or f[1] not in GROUPS[:-1]:
            problems.append("%s line %d not understood: %r" % (path.name, n, line))
            continue
        if re.search(r"\bSC\d|\bH\d|\bG\d\b|\blot [A-G]\b", f[3]):
            problems.append("%s line %d: the setting name %r carries a run code" % (path.name, n, f[3]))
        if (f[0], f[1], f[2]) in seen:
            problems.append("%s line %d: duplicate %r" % (path.name, n, line))
        seen.add((f[0], f[1], f[2]))
    return problems


def read_keys(paths):
    keys = {"value": set(), "table": set()}
    for p in paths:
        if not p.is_file():
            raise SystemExit("no %s; run tools/paper_numbers.py first" % p)
        data = json.load(io.open(p, encoding="utf-8"))
        keys["value"] |= set(data["values"])
        keys["table"] |= set(data["tables"])
    return keys


def classify(rules, keys):
    """(assignment key -> rule, orphans, claimed by two or more groups, rules that match nothing)."""
    assigned, orphans, cross, used = {}, [], [], set()
    for kind in ("value", "table"):
        for k in sorted(keys[kind]):
            hits = [i for i, r in enumerate(rules) if r["kind"] == kind and r["pattern"].fullmatch(k)]
            used.update(hits)
            if not hits:
                orphans.append((kind, k))
            elif len(hits) > 1:
                cross.append((kind, k, [rules[i]["group"] + ":" + rules[i]["text"] for i in hits]))
            else:
                assigned[(kind, k)] = rules[hits[0]]
    unused = [r for i, r in enumerate(rules) if i not in used]
    return assigned, orphans, cross, unused


def report(rules, keys, families=False, out=sys.stdout):
    assigned, orphans, cross, unused = classify(rules, keys)
    total = len(keys["value"]) + len(keys["table"])
    count = collections.Counter((kind, r["group"]) for (kind, _), r in assigned.items())
    out.write("%d values and %d tables read; %d assigned to one group, %d orphans, %d claimed by two or more lines\n"
              % (len(keys["value"]), len(keys["table"]), len(assigned), len(orphans), len(cross)))
    for g in GROUPS:
        out.write("  %-12s %5d values %3d tables\n" % (g, count[("value", g)], count[("table", g)]))
    for kind, k in orphans:
        out.write("ORPHAN %s %s\n" % (kind, k))
    for kind, k, hits in cross:
        out.write("TWO GROUPS %s %s: %s\n" % (kind, k, "; ".join(hits)))
    for (kind, k), r in sorted(assigned.items()):
        if r["group"] == "mixed":
            out.write("MIXED table %s: %s (split it before it enters the manuscript)\n" % (k, r["quantity"]))
    for r in unused:
        out.write("note: line matches nothing: %s %s\n" % (r["kind"], r["text"]))
    if families:
        fam = collections.OrderedDict()
        for (kind, k), r in sorted(assigned.items(), key=lambda kv: (GROUPS.index(kv[1]["group"]), kv[0])):
            name = k.split(".")[0] if kind == "value" else "table " + k
            e = fam.setdefault((r["group"], name), [0, set()])
            e[0] += 1
            e[1].add(r["quantity"])
        out.write("\n| group | family | keys | quantity |\n|---|---|---|---|\n")
        for (g, name), (n, qs) in fam.items():
            out.write("| %s | %s | %d | %s |\n" % (g, name, n, "; ".join(sorted(qs))))
    assert total == len(assigned) + len(orphans) + len(cross)
    return 0 if not orphans and not cross else 1


def self_test():
    failures = 0
    rules_text = ("kind\tpattern\tgroup\tquantity\tsource\n"
                  "value\th2\\..*\tlost\tLost at equal masks\tSC3\n"
                  "value\th2r\\..*\tlost\tLost, repeated\tSC3\n"
                  "value\th3\\..*\tmasks\tmask ratio\tSC3\n"
                  "value\ttime\\..*\tcost\ttime\tSC6STEPS\n"
                  "table\twide\tmixed\tmasks and Lost\tSC3WIDE\n"
                  "table\th2\tlost\tLost table\tSC3\n")
    keys = {"value": {"h2.n", "h2r.n", "h3.main.max", "time.cv.median"}, "table": {"wide", "h2"}}
    cases = {
        "the table as written": (rules_text, keys, 0, (0, 0)),
        "a key no line matches": (rules_text, {"value": keys["value"] | {"lotf.x"}, "table": keys["table"]}, 1, (1, 0)),
        "a key two lines match": (rules_text + "value\th2\\.n\tmasks\tcount\tSC3\n", keys, 1, (0, 1)),
        # A pattern matched at the start only would let "h2" claim "h2r.n" too: the match must be on the whole key.
        "patterns match the whole key": (rules_text.replace("h2\\..*", "h2.*"), keys, 1, (0, 1)),
        "a table no line matches": (rules_text, {"value": keys["value"], "table": keys["table"] | {"timing"}}, 1, (1, 0)),
    }
    work = Path(tempfile.mkdtemp(prefix="check-groups"))
    for name, (text, ks, want_exit, (want_orphans, want_cross)) in cases.items():
        path = work / "rules.tsv"
        path.write_text(text, encoding="utf-8")
        rules = read_rules(path)
        _, orphans, cross, _ = classify(rules, ks)
        sink = io.StringIO()
        code = report(rules, ks, out=sink)
        ok = code == want_exit and (len(orphans), len(cross)) == (want_orphans, want_cross)
        if name == "the table as written":
            ok = ok and "MIXED table wide" in sink.getvalue()
        print("%-36s %s (exit %d, %d orphans, %d two groups)" % (name, "ok" if ok else "FAILED", code, len(orphans),
                                                                len(cross)))
        failures += 0 if ok else 1
    good = ("code\tgroup\tquantity\tsetting\nSC3\tmasks\tratio\tmain comparison\n"
            "SC4\tlost\tLost\tHIDE-SEQ, r = 2\n")
    for name, text, want in (("run map as written", good, 0),
                             ("run map: a setting carrying a run code", good.replace("main comparison", "SC3 batch"), 1),
                             ("run map: an unknown group", good.replace("\tmasks\t", "\tspeed\t"), 1)):
        path = work / "runs.tsv"
        path.write_text(text, encoding="utf-8")
        got = len(check_runs(path))
        ok = got == want
        print("%-36s %s (%d problems)" % (name, "ok" if ok else "FAILED", got))
        failures += 0 if ok else 1
    print("FAIL" if failures else "PASS")
    return 1 if failures else 0


def main(argv):
    if "--self-test" in argv:
        return self_test()
    code = report(read_rules(TABLE), read_keys(NUMBER_FILES), families="--families" in argv)
    problems = check_runs(RUNS)
    for p in problems:
        print("RUN MAP " + p)
    return 1 if code or problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

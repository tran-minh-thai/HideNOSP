# SPDX-License-Identifier: MIT
"""Every number the manuscript quotes, read back from the result files, written as data.

    python tools/paper_numbers.py [--machine=ADMIN-PC] [--closure=necessary|subsequence] [--small-machine=NAME]
                                  [--out-dir=DIR]
    python tools/paper_numbers.py --self-test

The tool runs the table tools of this repository on the result files (preregistered_analysis,
lower_bound_table, reduced_optimum_table, pareto_table, lost_optimum_table, cert_table, timing_table),
parses their output with fixed patterns, and adds the few quantities no table tool prints: the
row count and status of every SC3 file, the Lost change of the refinement, the certified sets with
a positive bound, the SC1 checks, the locked group tables, the dataset statistics and the platform.

It writes two files, one per result tree (the timing numbers depend on the machine, the counts do
not):
    results-invariant/paper_numbers.json   counts, ratios, test results, table rows
    results/paper_numbers_timing.json      running times and the measuring platform
Each value carries the tool and the output line it was read from. Values are not rounded here.

Exit code 1 when any expected line is missing, when a pattern matches more or fewer times than
expected, when a table tool exits non-zero, or when two sources of the same quantity disagree.
It never falls back to a default value.

--closure names the rule of S-plus of the files read (tools/closure_rule.py; default necessary, the corrected rule of
preregistration section 21). Every table tool that reads S-plus is run with it, and the files read here are the files
of that rule. Under the corrected rule the small instances come from the same machine (--small-machine defaults to
--machine) and the Pareto fronts, run under the earlier rule only and not quoted by the manuscript, are not read.
The running times come from the SC6STEPS files of batch g10-steps (preregistration section 34); timing_table checks
their |R| and Lost against the SC3 files of the same rule.
"""
import ast
import csv
import glob
import hashlib
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import closure_rule  # noqa: E402
import report_only  # noqa: E402

# Instance files carry window contents in one field, far beyond the default limit of 131072 characters.
# 2**31 - 1 is the largest value a C long accepts on every platform (Windows included).
csv.field_size_limit(2**31 - 1)
RULE = ["necessary"]   # set by main from --closure
# The table tools that read files of a closure rule, and the scenarios whose files carry one.
CLOSURE_TOOLS = ("preregistered_analysis.py", "lower_bound_table.py", "reduced_optimum_table.py", "lost_optimum_table.py",
                 "cert_table.py", "levels_table.py", "dataset_sensitivity.py", "timing_table.py")
# Every scenario whose methods or measures read S-plus, so that files() keeps the files of one rule.
CLOSURE_SCENARIOS = ("SC3", "SC3LOST", "SC3CERT", "SC3OPT", "SC3PARETO", "SC6STEPS", "SC4", "SC4LOST")
TOOLS = ROOT / "tools"
INV = ROOT / "results-invariant"
TIMED = ROOT / "results"
REPORT_ONLY = report_only.NAMES
BASELINES = ("hha", "dbsh", "sbsh-r1", "sbsh-rmax")
RIVALS = ("occurrence", "hha-stop")
OURS = "cut-hide-rw-ls"
REFINE = "cut-hide-refine"


class Missing(Exception):
    pass


class Numbers:
    """Key -> value, with the place each value was read from."""

    def __init__(self):
        self.values = {}
        self.tables = {}

    def put(self, key, value, source):
        if key in self.values and self.values[key]["value"] != value:
            raise Missing("%s read twice with different values: %r (%s) and %r (%s)" % (
                key, self.values[key]["value"], self.values[key]["source"], value, source))
        self.values[key] = {"value": value, "source": source}

    def table(self, name, columns, rows, source):
        self.tables[name] = {"columns": columns, "rows": rows, "source": source}


def one(pattern, text, what, flags=re.M):
    found = re.findall(pattern, text, flags)
    if len(found) != 1:
        raise Missing("%s: pattern %r matched %d times, expected 1" % (what, pattern, len(found)))
    return found[0]


def run_tool(args, what):
    """Run a table tool with this interpreter; return its output text. A non-zero exit stops here."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out.txt"
        cmd = [sys.executable, str(TOOLS / args[0])] + args[1:]
        if args[0] in CLOSURE_TOOLS:
            cmd.append("--closure=" + RULE[0])
        if "--stdout" in cmd:
            cmd.remove("--stdout")
            p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                               env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            text = p.stdout
        else:
            cmd += ["--out", str(out)]
            p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                               env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            text = out.read_text(encoding="utf-8") if out.exists() else ""
        if p.returncode != 0:
            raise Missing("%s exited %d: %s" % (what, p.returncode, (p.stderr or p.stdout)[-500:]))
        if not text.strip():
            raise Missing("%s wrote nothing" % what)
        return text


def sha12(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


def rows_of(path):
    with open(path, encoding="utf-8", newline="") as f:
        lines = [l for l in f if not l.startswith("#")]
    return list(csv.DictReader(lines))


def options_of(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("# options "):
                body = line[len("# options "):].strip().strip("{}")
                return dict(part.split("=", 1) for part in body.split(", "))
            if not line.startswith("#"):
                break
    return {}


def machine_of(path):
    m = re.search(r"_\d{8}-\d{6}(?:-\d{3})?_([^_]+)_[0-9a-f]+_s\d+\.csv$", Path(path).name)
    return m.group(1) if m else None


def files(tree, scenario, machine):
    """The files of this scenario and machine; for a scenario that reads S-plus, only those of the rule in RULE."""
    out = [p for p in sorted(glob.glob(str(tree / ("%s_*.csv" % scenario)))) if machine_of(p) == machine]
    return closure_rule.keep(out, RULE[0])[0] if scenario in CLOSURE_SCENARIOS else out


def dataset_name(path_text):
    return Path(path_text).stem


# ---------------------------------------------------------------- preregistered analysis

def parse_family(part, family, prefix, nums, scope, raw_effect=False):
    """Per-method blocks, Holm table, pairs table and equivalence lines of one H2-like family.

    raw_effect: the family must print its rank-biserial on the raw differences (H5b, H6, preregistration 22);
    otherwise on d - delta_L (H2, H4b). The label is read, so a family printed the other way stops here.
    """
    rows = []
    for name in family:
        block = one(r"^-- %s\n((?:   .*\n)+)" % re.escape(name), part, "%s block of %s" % (prefix, name))
        same = int(one(r"into Wilcoxon \(same \|R\|\)\s+(\d+) instances", block, prefix + name))
        more = int(one(r"baseline uses more masks\s+(\d+) instances", block, prefix + name))
        ours = int(one(r"CUT-HIDE uses more masks\s+(\d+) instances", block, prefix + name))
        median = float(one(r"median difference of Lost_rel\s+([+-][\d.]+)", block, prefix + name))
        rb = float(one(r"rank-biserial %s\s+([+-]?[\d.]+)" % (r"\(raw differences\)" if raw_effect else ""),
                       block, "%s rank-biserial of %s (%s)" % (prefix, name, "raw" if raw_effect else "d - delta_L")))
        holm = one(r"^  %s\s+(\S+)\s+(\S+)\s+(H0 rejected|not rejected)\s*$" % re.escape(name), part,
                   "%s Holm line of %s" % (prefix, name))
        pairs = one(r"^  %s\s+(\d+) \|\s+(\d+)\s+(\d+)\s+(\d+) \|\s+(\d+)\s+(\d+)\s+(\d+) \|\s+(\d+)\s+(\d+)/(\d+)\s*$"
                    % re.escape(name), part, "%s pairs line of %s" % (prefix, name))
        pairs = [int(x) for x in pairs]
        eq = {}
        for metric in ("lost_rel", "sup_dist"):
            sec = one(r"^-- %s, equivalence margin[^\n]*\n((?:   .*\n)+)" % metric, part, prefix + metric)
            est, lo, hi, verdict = one(r"^   %s\s+\d+\s+([+-]?[\d.]+) \[\s*([+-][\d.]+),\s+([+-][\d.]+)\]\s+(.+?)\s*$"
                                       % re.escape(name), sec, "%s %s of %s" % (prefix, metric, name))
            eq[metric] = (float(est), float(lo), float(hi), verdict)
        if pairs[0] != pairs[9] or pairs[1] + pairs[2] + pairs[3] != same or pairs[7] != ours:
            raise Missing("%s %s: pairs table %s disagrees with the test block (same %d, ours more %d)"
                          % (prefix, name, pairs, same, ours))
        rows.append({"scope": scope, "method": name, "instances": pairs[0], "same": same, "base_more": more,
                     "ours_more": ours, "median_diff": median, "p_raw": float(holm[0]), "p_holm": float(holm[1]),
                     "verdict": holm[2], "rank_biserial": rb,
                     "same_lt": pairs[1], "same_eq": pairs[2], "same_gt": pairs[3],
                     "more_lt": pairs[4], "more_eq": pairs[5], "more_gt": pairs[6], "no_worse_both": pairs[8],
                     "hl_lost": eq["lost_rel"][:3], "eq_lost": eq["lost_rel"][3],
                     "hl_supdist": eq["sup_dist"][:3], "eq_supdist": eq["sup_dist"][3]})
    return rows


def parse_h3(part, scope, what):
    out = []
    for group in ("main", "degenerate"):
        sec = one(r"^-- group %s\n   method[^\n]*\n((?:   \S.*\n)+)" % group, part, "%s group %s" % (what, group))
        for line in sec.splitlines():
            f = line.split()
            out.append({"scope": scope, "group": group, "method": f[0], "n": int(f[1]),
                        "median": float(f[2]), "max": float(f[3])})
    return out


def analysis(nums, machine):
    text = run_tool(["preregistered_analysis.py", "--sc3", "results-invariant", "--sc2", "results-invariant",
                     "--machine=%s" % machine], "preregistered_analysis")
    src = "preregistered_analysis.py --machine=%s" % machine
    i_rep = text.index("Scope: repeated-item sensitive patterns")
    i_h4 = text.index("Section 19.1, distinct-item scope")    # preregistration section 19.1
    i_h4r = text.index("Section 19.1, repeated-item scope")  # preregistration section 19.1
    dist, rep, h4, h4r = text[:i_rep], text[i_rep:i_h4], text[i_h4:i_h4r], text[i_h4r:]
    nums.put("sc3.n_rows.analysis", int(one(r"After merging the reruns by their median: (\d+) rows", text, src)), src)
    tested = []
    for part, scope, family, prefix in ((dist, "distinct", BASELINES, "H2"), (rep, "repeated", BASELINES, "H2-R"),
                                        (h4, "distinct", RIVALS, "H4b"), (h4r, "repeated", RIVALS, "H4b-R")):
        excluded = one(r"Share of instances excluded: (\d+)/(\d+)", part, prefix)
        nums.put("excluded.%s" % prefix, [int(excluded[0]), int(excluded[1])], src)
        rows = parse_family(part, family, prefix, nums, scope)
        for r in rows:
            r["test"] = prefix
        tested += rows
    for part, scope, name in ((h4, "distinct", "H4a"), (h4r, "repeated", "H4a-R")):
        sec = one(r"^%s  \|R\|\(competitor\)[^\n]*\n=+\n  competitor[^\n]*\n((?:  \S.*\n)+)" % re.escape(name),
                  part, name)
        for line in sec.splitlines():
            f = line.split()
            row = next(r for r in tested if r["test"].startswith("H4b") and r["scope"] == scope and r["method"] == f[0])
            if int(f[1]) != row["instances"]:
                raise Missing("%s %s: %s instances, the H4b pairs table has %d" % (name, f[0], f[1], row["instances"]))
            row.update({"ratio_median": float(f[2]), "ratio_max": float(f[3]), "rival_fewer": int(f[4]),
                        "ratio_verdict": " ".join(f[5:])})
    h3 = parse_h3(dist[dist.index("\nH3  r = "):], "distinct", "H3") + parse_h3(
        rep[rep.index("r = |R|/|R|* per method and group"):], "repeated", "H3-R")
    # The conclusion states that at equal masking count CUT-HIDE never loses more patterns than any
    # baseline or rival, in either scope: every '>' cell of the pairs tables must be 0.
    worse = [(r["test"], r["method"], r["same_gt"]) for r in tested if r["same_gt"] != 0]
    if worse:
        raise Missing("pairs tables: CUT-HIDE loses more patterns at equal |R| in %s; the text says never" % worse)
    nums.put("pairs.same_gt.total", 0, src)
    nums.table("h2", ["test", "scope", "method"], tested, src)
    nums.table("h3", ["scope", "group", "method"], h3, src)

    def sel(test, method=None):
        return [r for r in tested if r["test"] == test and (method is None or r["method"] == method)]

    for key, test in (("h2", "H2"), ("h2r", "H2-R"), ("h4", "H4b"), ("h4r", "H4b-R")):
        rs = sel(test)
        ns = {r["instances"] for r in rs}
        if len(ns) != 1:
            raise Missing("%s: instance counts differ across methods: %s" % (test, ns))
        nums.put(key + ".n", ns.pop(), src)
        for field, name in (("same", "same"), ("base_more", "base_more"), ("no_worse_both", "nowb")):
            nums.put("%s.%s.min" % (key, name), min(r[field] for r in rs), src)
            nums.put("%s.%s.max" % (key, name), max(r[field] for r in rs), src)
    for b in ("hha", "dbsh"):
        r = sel("H2-R", b)[0]
        nums.put("h2r.%s.p_holm" % b, r["p_holm"], src)
        nums.put("h2r.%s.median" % b, r["median_diff"], src)
        nums.put("h2r.%s.rb" % b, r["rank_biserial"], src)
    # The contributions and the conclusion say the baselines use more masks on MOST instances.
    for test in ("H2", "H2-R"):
        rs = sel(test)
        if any(2 * r["base_more"] <= r["instances"] for r in rs):
            raise Missing("%s: a baseline uses more masks on at most half of the instances; the text says most" % test)
    nums.put("h2r.ours_more.hha", sel("H2-R", "hha")[0]["ours_more"], src)
    others = {r["ours_more"] for r in sel("H2-R") if r["method"] != "hha"}
    if len(others) != 1:
        raise Missing("h2r.ours_more.others: the three other baselines differ: %s" % others)
    nums.put("h2r.ours_more.others", others.pop(), src)
    rs = sel("H4b-R")
    for field, name in (("p_holm", "p_holm"), ("rank_biserial", "rb"), ("median_diff", "median")):
        nums.put("h4r.%s.min" % name, min(r[field] for r in rs), src)
        nums.put("h4r.%s.max" % name, max(r[field] for r in rs), src)
    for scope, test in (("distinct", "H4b"), ("repeated", "H4b-R")):
        rs = sel(test)
        nums.put("h4a.ratio.%s.min" % scope, min(r["ratio_median"] for r in rs), src)
        nums.put("h4a.ratio.%s.max" % scope, max(r["ratio_median"] for r in rs), src)
        if scope == "repeated":
            nums.put("h4a.fewer.repeated.min", min(r["rival_fewer"] for r in rs), src)
            nums.put("h4a.fewer.repeated.max", max(r["rival_fewer"] for r in rs), src)
        elif any(r["rival_fewer"] for r in rs):
            raise Missing("H4a distinct: a rival uses fewer masks on some instance; the text says none")
        for r in sel(test.replace("H4b", "H2")):
            if r["ours_more"] and scope == "distinct":
                raise Missing("H2: CUT-HIDE uses more masks on some instance; the text says none")
    for scope, group, key in (("distinct", "main", "h3.main"), ("repeated", "main", "h3r.main"),
                              ("distinct", "degenerate", "h3.degen")):
        rs = [r for r in h3 if r["scope"] == scope and r["group"] == group and r["method"] in BASELINES]
        ns = {r["n"] for r in rs}
        if len(ns) != 1:
            raise Missing("%s: instance counts differ: %s" % (key, ns))
        nums.put(key + ".n", ns.pop(), src)
        nums.put(key + ".median.min", min(r["median"] for r in rs), src)
        nums.put(key + ".median.max", max(r["median"] for r in rs), src)
    for r in h3:
        if r["method"].startswith("cut-hide") and (r["median"], r["max"]) != (1.0, 1.0):
            raise Missing("H3 table: %s does not reach |R|* everywhere (%s, %s)" % (r["method"], r["scope"], r["group"]))


# ---------------------------------------------------------------- HIDE-SEQ and g- > 0 (preregistration 22.2, 22.3)

def parse_pairs_only(part, family, prefix, scope):
    """A family with no test: the per-method blocks and the pairs table only.

    With several sensitive patterns the methods almost never mask the same number of positions, so the H2
    procedure has nothing to test; the report says "not enough pairs for a test" for each baseline, and the
    evidence is the table of pairs. Each baseline must say so, so a family that does become testable is not read
    here by mistake.
    """
    rows = []
    for name in family:
        block = one(r"^-- %s\n((?:   .*\n)+)" % re.escape(name), part, "%s block of %s" % (prefix, name))
        same = int(one(r"into Wilcoxon \(same \|R\|\)\s+(\d+) instances", block, prefix + name))
        more = int(one(r"baseline uses more masks\s+(\d+) instances", block, prefix + name))
        ours = int(one(r"CUT-HIDE uses more masks\s+(\d+) instances", block, prefix + name))
        # A test run on pairs whose differences are all zero (rank-biserial undefined) carries no information, so the
        # family stays descriptive; any other test means the family is testable and is read with parse_family.
        if "not enough pairs for a test" not in block and \
                not re.search(r"^   rank-biserial \(raw differences\)\s+[+-]?nan\s*$", block, re.M):
            raise Missing("%s %s: a test was run on %d pairs; read this family with parse_family" % (prefix, name, same))
        pairs = one(r"^  %s\s+(\d+) \|\s+(\d+)\s+(\d+)\s+(\d+) \|\s+(\d+)\s+(\d+)\s+(\d+) \|\s+(\d+)\s+(\d+)/(\d+)\s*$"
                    % re.escape(name), part, "%s pairs line of %s" % (prefix, name))
        pairs = [int(x) for x in pairs]
        if pairs[0] != pairs[9] or pairs[1] + pairs[2] + pairs[3] != same or pairs[7] != ours \
                or pairs[4] + pairs[5] + pairs[6] != more:
            raise Missing("%s %s: pairs table %s disagrees with the block (same %d, baseline more %d, ours more %d)"
                          % (prefix, name, pairs, same, more, ours))
        rows.append({"scope": scope, "method": name, "instances": pairs[0], "same": same, "base_more": more,
                     "ours_more": ours, "same_lt": pairs[1], "same_eq": pairs[2], "same_gt": pairs[3],
                     "more_lt": pairs[4], "more_eq": pairs[5], "more_gt": pairs[6], "no_worse_both": pairs[8]})
    return rows


def parse_ratio_block(part, scope):
    """The |R|/|R|* block (H3, H5a, the H3 part of H6): per group and method, n, median, max and the verdict."""
    out = []
    for group in ("main", "degenerate"):
        sec = one(r"^-- group %s\n((?:   .*\n)+)" % group, part, "ratio block, group %s" % group)
        if sec.strip() == "no rows":
            continue
        for line in sec.splitlines()[1:]:
            m = re.match(r"^   (\S+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)(?:\s+(.*?))?\s*$", line)
            if not m:
                raise Missing("ratio block: line not understood: %r" % line)
            out.append({"scope": scope, "group": group, "method": m.group(1), "n": int(m.group(2)),
                        "median": float(m.group(3)), "max": float(m.group(4)), "verdict": m.group(5) or ""})
    return out


# The four readings of the new problems, each one call of preregistered_analysis.py.
# (key, scenario, gaps, sizes, a test is expected, the label of the scopes)
NEW_MODES = (("h5", "SC4", "zero", "1", True, ("H5b", "H5b-R")),
             ("h5s5", "SC4", "zero", "5", False, ("H5b", "H5b-R")),
             ("h6", "SC3", "positive", "1", True, ("H6", "H6-R")),
             ("h6sev", "SC3", "positive", "several", False, ("H6", "H6-R")),
             # Lot G (preregistration section 23.7): HIDE-SEQ at r = 3, read as SC4.
             ("h5r3", "SC4R", "zero", "1", True, ("H5b (r = 3)", "H5b-R (r = 3)")),
             ("h5r3s5", "SC4R", "zero", "5", False, ("H5b (r = 3)", "H5b-R (r = 3)")))


def mode_report(machine, key, scenario, gaps, sizes):
    text = run_tool(["preregistered_analysis.py", "--sc3", "results-invariant", "--sc2", "results-invariant",
                     "--machine=%s" % machine, "--scenario=%s" % scenario, "--gaps=%s" % gaps, "--sizes=%s" % sizes],
                    "preregistered_analysis %s" % key)
    return text, "preregistered_analysis.py --machine=%s --scenario=%s --gaps=%s --sizes=%s" % (
        machine, scenario, gaps, sizes)


def analysis_mode(nums, machine, key, scenario, gaps, sizes, tested, labels):
    text, src = mode_report(machine, key, scenario, gaps, sizes)
    parse_mode(nums, text, src, key, scenario, sizes, tested, labels)


def parse_mode(nums, text, src, key, scenario, sizes, tested, labels):
    i_dist = text.index("Scope: distinct-item sensitive patterns")
    i_rep = text.index("Scope: repeated-item sensitive patterns")
    i_check = text.index("The method under test masks exactly |R|* on every one-pattern instance")
    parts = {"distinct": text[i_dist:i_rep], "repeated": text[i_rep:i_check]}
    # The groups: the measuring machine's SC2 files must give the locked tables (twice: pool, repeated).
    locked = [int(x) for x in re.findall(r"^  (\d+) configurations, all as locked\.$", text, re.M)]
    if len(locked) != 2:
        raise Missing("%s: %d group checks passed, expected 2" % (key, len(locked)))
    nums.put("%s.groups.pool" % key, locked[0], src)
    nums.put("%s.groups.repeated" % key, locked[1], src)
    if scenario == "SC4":
        m = re.search(r"^Instances that need no mask \(no sequence reaches r\)[^\n]*: distinct items (\d+), "
                      r"repeated items (\d+)$", text, re.M)
        nums.put("%s.nomask.distinct" % key, int(m.group(1)) if m else 0, src)
        nums.put("%s.nomask.repeated" % key, int(m.group(2)) if m else 0, src)
    rows, ratios = [], []
    for scope, label in zip(("distinct", "repeated"), labels):
        part = parts[scope]
        excluded = one(r"Share of instances excluded: (\d+)/(\d+)", part, "%s %s" % (key, label))
        nums.put("%s.%s.excluded" % (key, scope), [int(excluded[0]), int(excluded[1])], src)
        family = parse_family(part, BASELINES, label, Numbers(), scope, raw_effect=True) if tested else \
            parse_pairs_only(part, BASELINES, label, scope)
        for r in family:
            r["test"] = label
            # On the raw differences the effect is +1 exactly when no equal-mask instance has CUT-HIDE losing more
            # (Lost and Lost_rel share the denominator of an instance, so they have the same sign).
            if tested and r["same"] and (r["rank_biserial"] == 1.0) != (r["same_gt"] == 0 and r["same_lt"] > 0):
                raise Missing("%s %s %s: rank-biserial %+.3f disagrees with the pairs table (< %d, > %d)"
                              % (key, label, r["method"], r["rank_biserial"], r["same_lt"], r["same_gt"]))
        rows += family
        if sizes == "1":
            start = part.index("|R|/|R|*")
            ratios += parse_ratio_block(part[start:], scope)
    # The method under test masks exactly |R|* on every one-pattern instance; with one pattern this is checked.
    for scope in ("distinct", "repeated"):
        m = re.search(r"^  %s scope: (\d+) rows compared, (\d+) mask another count" % scope, text, re.M)
        if sizes == "1":
            if not m:
                raise Missing("%s %s: the |R|* check compared no row" % (key, scope))
            if int(m.group(2)):
                raise Missing("%s %s: %s rows mask another count than |R|*" % (key, scope, m.group(2)))
            nums.put("%s.rstar.%s" % (key, scope), int(m.group(1)), src)
    nums.table(key, ["test", "scope", "method"], rows, src)
    if ratios:
        nums.table(key + "_ratio", ["scope", "group", "method"], ratios, src)
    for scope in ("distinct", "repeated"):
        rs = [r for r in rows if r["scope"] == scope]
        ns = {r["instances"] for r in rs}
        if len(ns) != 1:
            raise Missing("%s %s: instance counts differ across methods: %s" % (key, scope, ns))
        k = "%s.%s" % (key, scope)
        nums.put(k + ".n", ns.pop(), src)
        for field, name in (("same", "same"), ("base_more", "base_more"), ("ours_more", "ours_more"),
                            ("no_worse_both", "nowb"), ("same_gt", "same_gt")):
            nums.put("%s.%s.min" % (k, name), min(r[field] for r in rs), src)
            nums.put("%s.%s.max" % (k, name), max(r[field] for r in rs), src)
        for r in rs:
            for field in ("same", "base_more", "ours_more", "no_worse_both", "same_gt"):
                nums.put("%s.%s.%s" % (k, r["method"], field), r[field], src)
        if tested:
            nums.put(k + ".rejected", sum(r["verdict"] == "H0 rejected" for r in rs), src)
            nums.put(k + ".equivalent_lost", sum(r["eq_lost"] == "equivalent" for r in rs), src)
            nums.put(k + ".equivalent_supdist", sum(r["eq_supdist"] == "equivalent" for r in rs), src)
            nums.put(k + ".p_holm.min", min(r["p_holm"] for r in rs), src)
    for r in ratios:
        if r["group"] == "main" and r["method"] in BASELINES + ("hha-emb",):
            nums.put("%s.ratio.%s.%s" % (key, r["scope"], r["method"]), r["median"], src)
        if r["method"].startswith("cut-hide") and (r["median"], r["max"]) != (1.0, 1.0):
            raise Missing("%s: %s does not reach |R|* everywhere (%s, %s)" % (key, r["method"], r["scope"], r["group"]))
    for scope in ("distinct", "repeated"):
        main = [r for r in ratios if r["scope"] == scope and r["group"] == "main" and r["method"] in BASELINES]
        if main:
            nums.put("%s.ratio.%s.n" % (key, scope), main[0]["n"], src)
            nums.put("%s.ratio.%s.median.min" % (key, scope), min(r["median"] for r in main), src)
            nums.put("%s.ratio.%s.median.max" % (key, scope), max(r["median"] for r in main), src)
            if any(r["verdict"] for r in main):  # a descriptive block carries no verdict
                nums.put("%s.ratio.%s.above" % (key, scope), sum(r["verdict"] == "above 1" for r in main), src)


def lot_c(nums, machine):
    """Lot C (preregistration section 23.3), BIKE: the report exits 1 by design when H2 has no main group (BIKE is
    degenerate in the distinct-item scope), so it is run here and that exit is accepted only with its stated cause."""
    cmd = [sys.executable, str(TOOLS / "preregistered_analysis.py"), "--sc3", "results-invariant", "--sc2",
           "results-invariant", "--machine=%s" % machine, "--scenario=SC3REP", "--closure=" + RULE[0]]
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    text, src = p.stdout, "preregistered_analysis.py --machine=%s --scenario=SC3REP" % machine
    if p.returncode not in (0, 1) or not text.strip():
        raise Missing("lot C: preregistered_analysis exited %d: %s" % (p.returncode, (p.stderr or text)[-500:]))
    if p.returncode == 1 and "H2 (replication) NOT TESTED: the exit code is 1." not in text:
        raise Missing("lot C: exit 1 without the stated cause (no main group for H2 on BIKE)")
    locked = re.findall(r"^  (\d+) configurations, all as locked\.$", text, re.M)
    if len(locked) != 2:
        raise Missing("lot C: %d group checks passed, expected 2" % len(locked))
    i_rep = text.index("Scope: repeated-item sensitive patterns")
    i_stop = text.index(", distinct-item scope: competitors that stop at the threshold")
    distinct, repeated, stop = text[:i_rep], text[i_rep:i_stop], text[i_stop:]
    # H3 (replication) on the degenerate distinct-item group, and |R|/|R|* in the repeated-item scope (descriptive).
    ratios = parse_ratio_block(distinct[distinct.index("H3 (replication)"):], "distinct")
    ratios += parse_ratio_block(repeated[repeated.index("r = |R|/|R|* per method"):], "repeated")
    for r in ratios:
        if r["method"] in BASELINES:
            k = "lotc.ratio.%s.%s.%s" % (r["scope"], r["group"], r["method"])
            nums.put(k + ".median", r["median"], src)
            nums.put(k + ".max", r["max"], src)
            nums.put("lotc.ratio.%s.%s.n" % (r["scope"], r["group"]), r["n"], src)
        if r["method"] == OURS and (r["median"], r["max"]) != (1.0, 1.0):
            raise Missing("lot C: CUT-HIDE not at |R|* (%s, %s)" % (r["scope"], r["group"]))
    nums.table("lotc_ratio", ["scope", "group", "method"], ratios, src)
    # The pairs (|R|, Lost) of the repeated-item scope against the four baselines, and the testable n.
    rows = []
    for name in BASELINES:
        line = one(r"^  %s\s+(\d+) \|\s+(\d+)\s+(\d+)\s+(\d+) \|\s+(\d+)\s+(\d+)\s+(\d+) \|\s+(\d+)\s+(\d+)/(\d+)\s*$"
                   % re.escape(name), repeated, "lot C pairs line of %s" % name)
        v = [int(x) for x in line]
        rows.append({"method": name, "instances": v[0], "same": v[1] + v[2] + v[3], "same_lt": v[1], "same_eq": v[2],
                     "same_gt": v[3], "base_more": v[4] + v[5] + v[6], "more_lt": v[4], "more_eq": v[5], "more_gt": v[6],
                     "ours_more": v[7], "no_worse_both": v[8]})
        for f in ("instances", "same", "base_more", "ours_more", "no_worse_both"):
            nums.put("lotc.pairs.%s.%s" % (name, f), rows[-1][f], src)
    nums.table("lotc_pairs", ["method"], rows, src)
    # H4a-R (replication): the stop-at-threshold competitors.
    rows = []
    for name in RIVALS:
        m = re.search(r"^H4a-R \(replication\).*?^  %s\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+(\d+)\s+(.+?)\s*$" % re.escape(name),
                      stop, re.M | re.S)
        if not m:
            raise Missing("lot C: no H4a-R line of %s" % name)
        rows.append({"method": name, "n": int(m.group(1)), "median": float(m.group(2)), "max": float(m.group(3)),
                     "fewer": int(m.group(4)), "verdict": m.group(5)})
        for f in ("n", "median", "fewer", "verdict"):
            nums.put("lotc.h4ar.%s.%s" % (name, f), rows[-1][f], src)
    nums.table("lotc_h4ar", ["method"], rows, src)


SEQ_SAME = ("hha", "occurrence", "hha-stop")
SEQ_KEY = ("dataset", "gap", "sigma", "pattern_kind", "sensitive_set", "stratum", "drop", "r", "instance_sigma", "sequences",
           "carrying_windows")


def seq_three_same(nums, machine):
    """HIDE-SEQ with r = 1 on the small instances: HHA, OCC and HHA-stop give the same masks and the same Lost on every
    instance, which the text states as one shared row. Read per instance from the SC4LOST files, not from the totals."""
    by = defaultdict(dict)
    for path in files(INV, "SC4LOST", machine):
        for r in rows_of(path):
            if r["method_key"] in SEQ_SAME:
                k = tuple(r[c] for c in SEQ_KEY)
                if r["method_key"] in by[k]:
                    raise Missing("SC4LOST: two rows of %s on %s" % (r["method_key"], k))
                by[k][r["method_key"]] = (r["mask_count"], r["lost"], r["status"], r["r"])
    compared = [m for m in by.values() if len(m) == len(SEQ_SAME)]
    differ = [m for m in compared if len(set(m.values())) != 1]
    if not compared or differ or any(v[3] != "1" for m in compared for v in m.values()):
        raise Missing("SC4LOST: HHA, OCC and HHA-stop compared on %d instances, %d differ (or r is not 1); the text gives one "
                      "row" % (len(compared), len(differ)))
    nums.put("seqlost.three_same.n", len(compared), "SC4LOST files of %s, per instance" % machine)


DIAGNOSTIC = INV / "hha-mask-diagnostic-2026-11-23" / "instances.tsv"


def hha_diagnostic(nums):
    """Follow-up run (tools/hha_mask_diagnostic.py, commit f8e721b6): the greedy with w = 0 (cut-hide-uniform) on the
    HIDE-SEQ instances with five sensitive patterns where HHA uses fewer masks than CUT-HIDE. Read per instance."""
    if not DIAGNOSTIC.exists():
        raise Missing("no %s; run tools/hha_mask_diagnostic.py report on its directory" % DIAGNOSTIC)
    count = Counter()
    for r in rows_tsv(DIAGNOSTIC):
        k = "diag.r%s.%s" % (r["r"], r["scope"])
        u, h, o = int(r["masks_w0"]), int(r["masks_hha"]), int(r["masks_cut_hide"])
        if h >= o:
            raise Missing("%s: an instance where HHA does not use fewer masks than CUT-HIDE" % DIAGNOSTIC.name)
        count[k + ".n"] += 1
        count[k + ".w0_more_hha"] += u > h
        count[k + ".w0_more_ours"] += u > o
    for k, v in sorted(count.items()):
        nums.put(k, v, "results-invariant/hha-mask-diagnostic-2026-11-23/instances.tsv")


def seq_lost(nums, machine):
    """SC4LOST: the exact Lost optimum under HIDE-SEQ on small instances (preregistration 22.2), descriptive."""
    text = run_tool(["lost_optimum_table.py", "--machine=%s" % machine, "--scenario=SC4LOST"], "lost_optimum_table SC4LOST")
    parse_seq_lost(nums, text, "lost_optimum_table.py --machine=%s --scenario=SC4LOST" % machine)


def parse_seq_lost(nums, text, src):
    rows = []
    for scope in ("distinct", "repeated"):
        head = one(r"^== tested datasets, %s scope: (\d+) instances solved; skipped (.*)$" % scope, text, src)
        skipped = sum(int(x) for x in re.findall(r"(\d+)", head[1])) if head[1] != "none" else 0
        nums.put("seqlost.n.%s" % scope, int(head[0]), src)
        nums.put("seqlost.skipped.%s" % scope, skipped, src)
        body = one(r"^== tested datasets, %s scope:[^\n]*\n   method[^\n]*\n((?:   \S.*\n)+)" % scope, text, src)
        for line in body.splitlines():
            if line.strip().startswith("empty B_eps"):
                continue
            m = re.match(r"^   (\S+)\s+(\d+)\s+(\d+)/(\d+)\s+(\d+)/(\d+)\s+(\d+)\s+(\S+)\s+(\S+)\s+(\d+)\s+(\d+)/(\d+)", line)
            if not m:
                raise Missing("lost_optimum_table SC4LOST: line not understood: %r" % line)
            g = m.groups()
            rows.append({"scope": scope, "method": g[0], "n": int(g[1]), "at_R": int(g[2]), "opt": int(g[4]),
                         "excess": int(g[6]), "above": int(g[9]), "opt_no_worse": int(g[10])})
    if "No problem:" not in text:
        raise Missing("lost_optimum_table SC4LOST reports a problem")
    nums.table("seqlost", ["scope", "method"], rows, src)
    for scope in ("distinct", "repeated"):
        rs = {r["method"]: r for r in rows if r["scope"] == scope}
        if rs[OURS]["at_R"] != rs[OURS]["n"]:
            raise Missing("SC4LOST %s: CUT-HIDE not at |R|*_SEQ on every instance" % scope)
        nums.put("seqlost.ours.opt.%s" % scope, rs[OURS]["opt"], src)
        nums.put("seqlost.ours.excess.%s" % scope, rs[OURS]["excess"], src)
        nums.put("seqlost.chaw.opt.%s" % scope, rs["cut-hide-rw"]["opt"], src)
        nums.put("seqlost.chfw.opt.%s" % scope, rs["cut-hide"]["opt"], src)
        others = [r for m, r in rs.items() if m in BASELINES + RIVALS]
        nums.put("seqlost.base.opt.min.%s" % scope, min(r["opt"] for r in others), src)
        nums.put("seqlost.base.opt.max.%s" % scope, max(r["opt"] for r in others), src)
        nums.put("seqlost.base.excess.min.%s" % scope, min(r["excess"] for r in others), src)
        nums.put("seqlost.base.above.max.%s" % scope, max(r["above"] for r in others), src)
        if not min(r["excess"] for r in others) > rs[OURS]["excess"]:
            raise Missing("SC4LOST %s: some method loses fewer patterns in excess than CUT-HIDE" % scope)


def sc4_rows(nums, machine):
    """SC4 (HIDE-SEQ): rows, rows of an instance that needs no mask, Ghost and HF, the three CUT-HIDE keys."""
    paths = files(INV, "SC4", machine)
    total, method_rows, nomask = 0, 0, 0
    several = defaultdict(dict)
    for path in paths:
        for r in rows_of(path):
            total += 1
            if not r.get("method_key"):
                if r.get("status") != "no sequence reaches r":
                    raise Missing("SC4 row without a method and with status %r (%s)" % (r.get("status"), Path(path).name))
                nomask += 1
                continue
            method_rows += 1
            if r.get("status"):
                raise Missing("SC4 method row with status %r (%s)" % (r["status"], Path(path).name))
            if float(r.get("ghost") or 0) != 0 or float(r.get("hf") or 0) != 0:
                raise Missing("SC4 row with Ghost or HF above 0 (%s, %s)" % (Path(path).name, r["method_key"]))
            if r["method_key"] in ("cut-hide-rw-ls", "cut-hide-rw", "cut-hide") and r["sensitive_set"].count("[") > 2:
                k = (dataset_name(r["dataset"]), r["gap"], r["sigma"], r["sensitive_set"])
                several[k][r["method_key"]] = (r["mask_count"], r["lost"], r["lost_rel"], r["sup_dist"], r["dist_r"])
    src = "SC4 files of %s" % machine
    complete = {k: v for k, v in several.items() if len(v) == 3}
    if not complete or any(len(set(v.values())) != 1 for v in complete.values()):
        raise Missing("SC4 |S| >= 2: the three CUT-HIDE keys differ on some set, or no set has all three")
    nums.put("sc4.n_rows", total, src)
    nums.put("sc4.method_rows", method_rows, src)
    nums.put("sc4.nomask_rows", nomask, src)
    nums.put("sc4.several.same.n", len(complete), src)


def sc1gap(nums, machine):
    """SC1GAP: the exact program for g- > 0 against exhaustive search (preregistration 22.3)."""
    paths = [p for p in sorted(glob.glob(str(INV / "SC1GAP_*.csv"))) if machine_of(p) == machine]
    if len(paths) != 1:
        raise Missing("SC1GAP files of %s: %d, expected 1" % (machine, len(paths)))
    check_sc1gap(nums, rows_of(paths[0]), Path(paths[0]).name)


def check_sc1gap(nums, rows, src):
    if not rows:
        raise Missing("SC1GAP %s: no row" % src)
    total = Counter()
    for r in rows:
        if int(r["mismatches"]):
            raise Missing("SC1GAP %s %s: %s mismatches" % (r["gap"], r["items"], r["mismatches"]))
        for c in ("instances", "targets", "targets_needing_a_mask"):
            total[c] += int(r[c])
    nums.put("sc1gap.gaps", len({r["gap"] for r in rows}), src)
    nums.put("sc1gap.instances", total["instances"], src)
    nums.put("sc1gap.targets", total["targets"], src)
    nums.put("sc1gap.targets_needing", total["targets_needing_a_mask"], src)
    nums.put("sc1gap.mismatches", 0, src)
    for scope in ("distinct", "repeated"):
        nums.put("sc1gap.instances.%s" % scope, sum(int(r["instances"]) for r in rows if r["items"] == scope), src)


# ---------------------------------------------------------------- lower bounds

def lower_bounds(nums, machine):
    text = run_tool(["lower_bound_table.py", "--machine=%s" % machine, "--bound-machine=%s" % machine], "lower_bound_table")
    src = "lower_bound_table.py --machine=%s" % machine
    rows = []
    fewer = {}
    for scope, size, body in re.findall(r"^== (distinct|repeated) scope, \|S\| = (\d+): \d+ sets\n((?:   .*\n)+)", text, re.M):
        for m in re.finditer(r"^   (\S+)\s+(\d+)\s+(\d+)/(\d+)\s+([\d.]+)\s+([\d.]+)\s*$", body, re.M):
            rows.append({"scope": scope, "size": int(size), "method": m.group(1), "sets": int(m.group(2)),
                         "at_bound": int(m.group(3)), "median": float(m.group(5)), "max": float(m.group(6))})
        for which in (OURS, REFINE):
            f = re.search(r"sets where hha uses fewer masks than %s: (\d+)" % re.escape(which), body)
            if f:
                fewer[(scope, int(size), which)] = int(f.group(1))
    # Every block holds the three CUT-HIDE keys, the four baselines and the two rivals; |S| > 1 adds REFINE.
    for scope in ("distinct", "repeated"):
        for size in (1, 5, 10, 20):
            have = {r["method"] for r in rows if r["scope"] == scope and r["size"] == size}
            want = {OURS, "cut-hide-rw", "cut-hide"} | set(BASELINES) | set(RIVALS) | ({REFINE} if size > 1 else set())
            if have != want:
                raise Missing("lower_bound_table %s |S|=%d: methods %s, expected %s" % (scope, size, sorted(have), sorted(want)))
    nums.table("bound", ["scope", "size", "method"], rows, src)
    for r in rows:
        if r["size"] == 1 and r["method"] == OURS:
            if r["at_bound"] != r["sets"]:
                raise Missing("lower_bound_table: %s not at |R|* on every single-pattern set" % OURS)
            nums.put("exact.%s.n" % r["scope"], r["sets"], src)
    for scope in ("distinct", "repeated"):
        several = [r for r in rows if r["scope"] == scope and r["size"] > 1]
        ours = [r["median"] for r in several if r["method"] == OURS]
        base = [r["median"] for r in several if r["method"] in BASELINES]
        if len(ours) != 3 or len(base) != 12:
            raise Missing("lower_bound_table %s: %d CUT-HIDE and %d baseline medians" % (scope, len(ours), len(base)))
        nums.put("lb.ours.%s.min" % scope, min(ours), src)
        nums.put("lb.ours.%s.max" % scope, max(ours), src)
        nums.put("lb.base.%s.min" % scope, min(base), src)
        nums.put("lb.base.%s.max" % scope, max(base), src)
        for size in (5, 10, 20):
            o = next(r["median"] for r in several if r["size"] == size and r["method"] == OURS)
            if any(r["median"] <= o for r in several if r["size"] == size and r["method"] in BASELINES):
                raise Missing("lower_bound_table %s |S|=%d: a baseline median is not above CUT-HIDE" % (scope, size))
    # The figure of the bound ratios leaves the counts of sets at the bound to the text: CUT-HIDE and
    # CUT-HIDE+REFINE by size, and no baseline or rival on any set.
    for r in rows:
        if r["size"] > 1 and r["method"] in (OURS, REFINE):
            nums.put("lb.at_bound.%s.%d.%s" % (r["scope"], r["size"], "ours" if r["method"] == OURS else "refine"),
                     r["at_bound"], src)
    reached = [(r["scope"], r["size"], r["method"], r["at_bound"]) for r in rows
               if r["size"] > 1 and r["method"] in BASELINES + RIVALS and r["at_bound"]]
    if reached:
        raise Missing("lower_bound_table: a baseline or rival reaches LB_U on some set %s; the text says none" % reached)
    nums.put("lb.at_bound.rivals.total", 0, src)
    ours = [v for (s, z, w), v in fewer.items() if s == "repeated" and w == OURS]
    ref = [v for (s, z, w), v in fewer.items() if s == "repeated" and w == REFINE]
    if len(ours) != 3 or len(ref) != 3:
        raise Missing("lower_bound_table: hha-fewer lines read %d and %d, expected 3 and 3" % (len(ours), len(ref)))
    nums.put("lb.hha_fewer.ours", sum(ours), src)
    nums.put("lb.hha_fewer.refine", sum(ref), src)


# ---------------------------------------------------------------- reduced optimum

def reduced_optimum(nums, machine):
    text = run_tool(["reduced_optimum_table.py", "--machine=%s" % machine], "reduced_optimum_table")
    src = "reduced_optimum_table.py --machine=%s" % machine
    rows = []
    for scope, size, seqs, solved, body in re.findall(
            r"^== (distinct|repeated) scope, \|S\| = (\d+), instances of (\d+) sequences: (\d+) solved[^\n]*\n((?:   .*\n)+)",
            text, re.M):
        solved = int(solved)
        b = one(r"median ratio to the bound: greedy ([\d.]+), refined ([\d.]+), optimum ([\d.]+)", body, src)
        o = one(r"median ratio to the optimum: greedy ([\d.]+), refined ([\d.]+)", body, src)
        share = one(r"due to the bound, over (\d+) instances with refined > bound: ([\d.]+)", body, src)
        rows.append({"scope": scope, "size": int(size), "sequences": int(seqs), "solved": solved,
                     "greedy_bound": float(b[0]), "refined_bound": float(b[1]), "opt_bound": float(b[2]),
                     "greedy_opt": float(o[0]), "refined_opt": float(o[1]), "bound_share": float(share[1])})
    if len(rows) != 12:
        raise Missing("reduced_optimum_table: %d blocks, expected 12" % len(rows))
    # The text states LB_U <= |R|*(S) <= |R|(refined) <= |R|(greedy) on every instance: read every SC3OPT row.
    solved, holds = 0, 0
    for path in report_only.files(files(INV, "SC3OPT", machine)):
        for r in rows_of(path):
            if r.get("status") or r.get("optimum", "") == "":
                continue
            solved += 1
            lb, opt, ref, gr = (int(r[k]) for k in ("conflict_bound", "optimum", "refined", "greedy"))
            holds += lb <= opt <= ref <= gr
    if solved != sum(r["solved"] for r in rows):
        raise Missing("SC3OPT rows: %d solved, the table blocks %d" % (solved, sum(r["solved"] for r in rows)))
    if holds != solved:
        raise Missing("SC3OPT: the order LB_U <= OPT <= refined <= greedy fails on %d of %d instances" % (solved - holds, solved))
    nums.put("opt.order.n", solved, "SC3OPT files of %s" % machine)
    nums.table("optimum", ["scope", "size", "sequences"], rows, src)
    for scope in ("distinct", "repeated"):
        rs = [r for r in rows if r["scope"] == scope]
        nums.put("opt.bound_share.%s.min" % scope, min(r["bound_share"] for r in rs), src)
        nums.put("opt.bound_share.%s.max" % scope, max(r["bound_share"] for r in rs), src)
        nums.put("opt.refined_vs_opt.%s.max" % scope, max(r["refined_opt"] for r in rs), src)
        nums.put("opt.greedy_vs_opt.%s.max" % scope, max(r["greedy_opt"] for r in rs), src)
        for size in (5, 10, 20):
            s8 = next(r for r in rs if r["size"] == size and r["sequences"] == 8)
            s16 = next(r for r in rs if r["size"] == size and r["sequences"] == 16)
            if scope == "repeated" and not s16["bound_share"] < s8["bound_share"]:
                raise Missing("reduced_optimum %s |S|=%d: method share not larger on 16 sequences" % (scope, size))


# ---------------------------------------------------------------- Pareto fronts

def pareto(nums, machine):
    text = run_tool(["pareto_table.py", "--machine=%s" % machine, "results-invariant", "--stdout"], "pareto_table")
    src = "pareto_table.py --machine=%s" % machine
    rows = re.findall(r"^\| (\S+) \| (\[\d+,\d+\]) \| (\d+) \| (\d+) \|", text, re.M)
    if not rows:
        raise Missing("pareto_table: no configuration row")
    nums.put("pareto.n_config", len(rows), src)
    nums.put("pareto.n_sets", sum(int(r[3]) for r in rows), src)
    for scope in ("distinct", "repeated"):
        p = one(r"^%s-item sets: (\d+) pairs of a Holm-family baseline and a set: (\d+) dominated, (\d+) tied, (\d+) not dominated"
                % scope, text, src)
        p = [int(x) for x in p]
        if p[1] + p[2] + p[3] != p[0]:
            raise Missing("pareto %s: %s does not add up" % (scope, p))
        for k, v in zip(("pairs", "dominated", "tied", "neither"), p):
            nums.put("pareto.%s.%s" % (scope, k), v, src)


# ---------------------------------------------------------------- exact Lost optimum (SC3LOST)

def lost_optimum(nums, small_machine):
    text = run_tool(["lost_optimum_table.py", "--machine=%s" % small_machine], "lost_optimum_table")
    src = "lost_optimum_table.py --machine=%s" % small_machine
    rows = []
    for scope in ("distinct", "repeated"):
        head = one(r"^== tested datasets, %s scope: (\d+) instances solved; skipped (.*)$" % scope, text, src)
        skipped = re.findall(r"(\d+)", head[1]) if head[1] != "none" else ["0"]
        nums.put("lostopt.n.%s" % scope, int(head[0]), src)
        nums.put("lostopt.skipped.%s" % scope, sum(int(x) for x in skipped), src)
        body = one(r"^== tested datasets, %s scope:[^\n]*\n   method[^\n]*\n((?:   \S.*\n)+)" % scope, text, src)
        for line in body.splitlines():
            if line.strip().startswith("empty B_eps"):
                continue
            m = re.match(r"^   (\S+)\s+(\d+)\s+(\d+)/(\d+)\s+(\d+)/(\d+)\s+(\d+)\s+(\S+)\s+(\S+)\s+(\d+)\s+(\d+)/(\d+)", line)
            if not m:
                raise Missing("lost_optimum_table: line not understood: %r" % line)
            g = m.groups()
            rows.append({"scope": scope, "method": g[0], "n": int(g[1]), "at_R": int(g[2]), "opt": int(g[4]),
                         "excess": int(g[6]), "above": int(g[9]), "opt_no_worse": int(g[10])})
        empty = one(r"^   empty B_eps, CUT-HIDE with uniform weights: (.*)$", body, src)
        if scope == "distinct" and empty.strip() != "none":
            raise Missing("lost_optimum_table: empty band in the distinct scope: %r" % empty)
        if scope == "repeated":
            counts = re.findall(r"cut-hide(?:-rw)?(?:-ls)? (\d+) \(Lost = OPT (\d+)\)", empty)
            if len(counts) != 3 or len({c for c in counts}) != 1 or counts[0][0] != counts[0][1]:
                raise Missing("lost_optimum_table: empty-band line %r" % empty)
            nums.put("lostopt.emptyband.n", int(counts[0][0]), src)
    nums.table("lostopt", ["scope", "method"], rows, src)
    for scope in ("distinct", "repeated"):
        rs = {r["method"]: r for r in rows if r["scope"] == scope}
        if rs[OURS]["at_R"] != rs[OURS]["n"]:
            raise Missing("SC3LOST %s: CUT-HIDE not at |R|* on every instance" % scope)
        nums.put("lostopt.ours.opt.%s" % scope, rs[OURS]["opt"], src)
        if 2 * rs[OURS]["opt"] <= rs[OURS]["n"]:
            raise Missing("SC3LOST %s: CUT-HIDE optimal on at most half of the instances; the text says most" % scope)
        nums.put("lostopt.chaw.opt.%s" % scope, rs["cut-hide-rw"]["opt"], src)
        nums.put("lostopt.chfw.opt.%s" % scope, rs["cut-hide"]["opt"], src)
        if not rs["cut-hide"]["opt"] < rs["cut-hide-rw"]["opt"] < rs[OURS]["opt"]:
            raise Missing("SC3LOST %s: the order CH-FW < CH-AW < CUT-HIDE does not hold" % scope)
        others = [r for m, r in rs.items() if m in BASELINES + RIVALS]
        if len(others) != 6:
            raise Missing("SC3LOST %s: %d other methods, expected 6" % (scope, len(others)))
        # The text names the methods at |R|* on every instance as exceptions, and gives the range of the rest.
        everywhere = sorted(m for m, r in rs.items() if m in BASELINES + RIVALS and r["at_R"] == r["n"])
        expected = ["hha-stop"] if scope == "distinct" else []
        if everywhere != expected:
            raise Missing("SC3LOST %s: methods at |R|* on every instance %s, the text names %s" % (scope, everywhere, expected))
        rest = [r for r in others if r["at_R"] < r["n"]]
        nums.put("lostopt.base.atR.min.%s" % scope, min(r["at_R"] for r in rest), src)
        nums.put("lostopt.base.atR.max.%s" % scope, max(r["at_R"] for r in rest), src)
        nums.put("lostopt.base.opt.min.%s" % scope, min(r["opt"] for r in others), src)
        nums.put("lostopt.base.opt.max.%s" % scope, max(r["opt"] for r in others), src)
        nums.put("lostopt.excess.ours.%s" % scope, rs[OURS]["excess"], src)
        nums.put("lostopt.excess.base.min.%s" % scope, min(r["excess"] for r in others), src)
        if not min(r["excess"] for r in others) > 10 * rs[OURS]["excess"]:
            raise Missing("SC3LOST %s: excess of CUT-HIDE not an order of magnitude below the others" % scope)
        above = [r for r in others if r["above"]]
        if scope == "distinct" and any(r["opt_no_worse"] != r["above"] for r in above):
            raise Missing("SC3LOST distinct: the optimum is worse than some method above |R|*; the text says never")
        if scope == "repeated":
            # Per method, the instances above |R|* where the optimum at |R|* loses MORE patterns.
            worse = [r["above"] - r["opt_no_worse"] for r in above]
            if min(worse) == 0:
                raise Missing("SC3LOST repeated: a method has no exception; the text says every method has some")
            nums.put("lostopt.optworse.repeated.min", min(worse), src)
            nums.put("lostopt.optworse.repeated.max", max(worse), src)


# ---------------------------------------------------------------- certified bound (SC3CERT)

def certified(nums, machine, small_machine):
    # The small instances of one machine need no second machine: cert_table reads them from the same files.
    extra = ["--small-machine=%s" % small_machine] if small_machine != machine else []
    text = run_tool(["cert_table.py", "--machine=%s" % machine] + extra, "cert_table")
    src = "cert_table.py --machine=%s%s" % (machine, (" " + extra[0]) if extra else "")
    for scope in ("distinct", "repeated"):
        body = text.split("== tested datasets, %s scope" % scope)[1].split("\n\n")[0]
        full = one(r"full data: (\d+) sets; certified optimal \(Lost = B\) (\d+)/\d+; B > 0 (\d+)/\d+", body, src)
        pos = one(r"with OPT_Lost > 0 \(where B <= OPT_Lost can fail\): (\d+); B = OPT_Lost (\d+)/\d+", body, src)
        nums.put("cert.full.n.%s" % scope, int(full[0]), src)
        nums.put("cert.full.certified.%s" % scope, int(full[1]), src)
        nums.put("cert.full.bpos.%s" % scope, int(full[2]), src)
        nums.put("cert.small.pos.n.%s" % scope, int(pos[0]), src)
        nums.put("cert.small.pos.hit.%s" % scope, int(pos[1]), src)
    # Not printed by cert_table: certified sets whose bound is positive, on the tested datasets.
    count = Counter()
    for path in files(INV, "SC3CERT", machine):
        for r in rows_of(path):
            if r["instance"] != "full" or r.get("status") or r.get("bound", "") == "":
                continue
            if dataset_name(r["dataset"]) in REPORT_ONLY:
                continue
            lost, bound = int(r["lost"]), int(r["bound"])
            count[(r["pattern_kind"], "n")] += 1
            count[(r["pattern_kind"], "cert")] += lost == bound
            count[(r["pattern_kind"], "cert_pos")] += lost == bound and bound > 0
            count[(r["pattern_kind"], "cert_zero")] += lost == bound and lost == 0
    src2 = "SC3CERT files of %s, full rows of the tested datasets" % machine
    for scope in ("distinct", "repeated"):
        if count[(scope, "n")] != nums.values["cert.full.n.%s" % scope]["value"]:
            raise Missing("SC3CERT %s: %d full rows read here, cert_table reports %d"
                          % (scope, count[(scope, "n")], nums.values["cert.full.n.%s" % scope]["value"]))
        if count[(scope, "cert")] != nums.values["cert.full.certified.%s" % scope]["value"]:
            raise Missing("SC3CERT %s: certified count differs from cert_table" % scope)
        nums.put("cert.full.certified_pos.%s" % scope, count[(scope, "cert_pos")], src2)
    if count[("distinct", "cert_pos")] != 0:
        raise Missing("SC3CERT distinct: a certified set has a positive bound; the text says the bound is zero")


# ---------------------------------------------------------------- SC3 rows, refinement

def positive_gap(gap):
    """g- > 0: the lower end of the gap "[a,b]" is above 0 (the definition of preregistered_analysis.py)."""
    return int(re.match(r"\[\s*(\d+)", gap).group(1)) > 0


def has_single_component(sensitive_set):
    """True when some pattern of a set of two or more shares no item with any other pattern of the set
    (a one-pattern component of the shared-item graph, where the refinement substitutes the single-pattern optimum)."""
    pats = [set(p) for p in ast.literal_eval(sensitive_set)]
    return len(pats) >= 2 and any(all(not (p & q) for j, q in enumerate(pats) if j != i) for i, p in enumerate(pats))


def check_equal_counts(masks):
    """With g- = 0, every instance where a baseline masks as many positions as CUT-HIDE has one sensitive pattern.

    masks: instance key -> method key -> set of mask counts. Every group is read, so the check is stronger than the
    sentence about the main group. Returns the number of equal-count pairs (all single-pattern)."""
    equal, several = 0, []
    for key, ms in masks.items():
        if positive_gap(key[1]) or OURS not in ms:
            continue
        for b in BASELINES:
            if b in ms and ms[b] == ms[OURS]:
                equal += 1
                if len(ast.literal_eval(key[4])) >= 2:
                    several.append((key, b))
    if several:
        raise Missing("%d equal-count pairs with |S| >= 2 (first %s); the text says every equal-count instance has one pattern"
                      % (len(several), several[0]))
    if not equal:
        raise Missing("no equal-count pair at g- = 0: the one-pattern check compared nothing")
    return equal


def check_refine_up(refine, ours, masks):
    """Every set where the refinement raises Lost has fewer masks after it and a one-pattern component.

    refine, ours: instance key -> set of Lost values; masks as in check_equal_counts. Returns the number of sets."""
    up, bad = 0, []
    for key, lost in refine.items():
        if next(iter(lost)) <= next(iter(ours[key])):
            continue
        up += 1
        before, after = masks[key].get(OURS, set()), masks[key].get(REFINE, set())
        if len(before) != 1 or len(after) != 1 or not next(iter(after)) < next(iter(before)) \
                or not has_single_component(key[4]):
            bad.append((key, sorted(before), sorted(after)))
    if bad:
        raise Missing("refinement raises Lost on %d sets without fewer masks or a one-pattern component (first %s)"
                      % (len(bad), bad[0]))
    return up


def sc3_rows(nums, machine):
    total, status = 0, Counter()
    by_gap = Counter()
    ours, refine = {}, {}
    masks = defaultdict(lambda: defaultdict(set))
    ghost_rows, params = 0, defaultdict(set)
    several = defaultdict(dict)
    for path in files(INV, "SC3", machine):
        opts = options_of(path)
        kind = opts.get("patternKind", "")
        for name in ("maxPatternLength", "timeLimit"):
            params[name].add(opts.get(name))
        for r in rows_of(path):
            total += 1
            status[r.get("status", "")] += 1
            g = "gpos" if positive_gap(r["gap"]) else "gzero"
            by_gap[("rows", g)] += 1
            by_gap[("method", g)] += bool(r.get("method_key"))
            if r.get("method_key") in ("cut-hide-rw-ls", "cut-hide-rw", "cut-hide") and r["sensitive_set"].count("[") > 2:
                k = (dataset_name(r["dataset"]), r["gap"], r["sigma"], r["sensitive_set"])
                several[k][r["method_key"]] = (r["mask_count"], r["lost"], r["lost_rel"], r["sup_dist"], r["dist_r"])
            if r.get("method_key"):
                ghost_rows += 1
                if float(r.get("ghost") or 0) != 0:
                    raise Missing("SC3 row with Ghost > 0 (%s, %s): masking cannot create a frequent pattern"
                                  % (Path(path).name, r["method_key"]))
            if r.get("method_key") and float(r.get("hf") or 0) != 0:
                raise Missing("SC3 row with HF > 0 (%s, %s): the text says every method hides on every row"
                              % (Path(path).name, r["method_key"]))
            key = (dataset_name(r["dataset"]), r["gap"], r["sigma"], kind, r["sensitive_set"])
            if r.get("method_key") and opts.get("methods", "") not in ("none",):
                masks[key][r["method_key"]].add(int(r["mask_count"]))
            if r["method_key"] == OURS and opts.get("methods", "") not in ("none",):
                ours.setdefault(key, set()).add(int(r["lost"]))
            elif r["method_key"] == REFINE and report_only.pooled(r["dataset"]):    # a comparison; the row counts keep every dataset
                refine.setdefault(key, set()).add(int(r["lost"]))
    src = "SC3 files of %s (every batch)" % machine
    nums.put("sc3.n_rows", total, src)
    nums.put("sc3.ghost.rows", ghost_rows, src)
    nums.put("sc3.ghost.max", 0, src)
    # The text says CUT-HIDE, CH-AW and CH-FW return the same solution on every set with |S| >= 2 (they run the
    # same greedy). The rows hold measures, not positions: count the sets where all five measures agree.
    complete = {k: v for k, v in several.items() if len(v) == 3}
    differ = [k for k, v in complete.items() if len(set(v.values())) != 1]
    if not complete or differ:
        raise Missing("|S| >= 2: %d sets with the three CUT-HIDE keys, %d with different measures" % (len(complete), len(differ)))
    nums.put("several.same.n", len(complete), src)
    # The positive-gap batch (preregistration 22.3) added rows with g- > 0 to SC3; a sentence may count one part only.
    for g in ("gzero", "gpos"):
        nums.put("sc3.n_rows.%s" % g, by_gap[("rows", g)], src)
        nums.put("sc3.ghost.rows.%s" % g, by_gap[("method", g)], src)
        nums.put("several.same.n.%s" % g, sum(1 for k in complete if positive_gap(k[1]) == (g == "gpos")), src)
    for name, key in (("maxPatternLength", "params.l_max"), ("timeLimit", "params.time_limit_s")):
        if len(params[name]) != 1 or None in params[name]:
            raise Missing("SC3 files of %s run with %s = %s; the text states one value" % (machine, name, sorted(map(str, params[name]))))
        nums.put(key, int(params[name].pop()), src)
    nums.put("sc3.status", dict(status), src)
    nums.put("sc3.n_excluded", sum(v for k, v in status.items() if k), src)
    up = down = same = 0
    changes = []
    for key, lost in refine.items():
        if key not in ours:
            raise Missing("refinement row without a method-batch row: %s" % (key,))
        if len(lost) != 1 or len(ours[key]) != 1:
            raise Missing("several Lost values for one set: %s" % (key,))
        d = next(iter(lost)) - next(iter(ours[key]))
        changes.append(d)
        up += d > 0
        down += d < 0
    if not changes:
        raise Missing("no refinement row joined")
    nums.put("refine.n", len(changes), src)
    nums.put("refine.lost_up", up, src)
    nums.put("refine.lost_down", down, src)
    nums.put("refine.lost_median", statistics.median(changes), src)
    if check_refine_up(refine, ours, masks) != up:
        raise Missing("refinement: two counts of the sets where Lost rises differ")
    nums.put("sc3.equal_count.pairs", check_equal_counts(masks), src)


# ---------------------------------------------------------------- levels at each method's own solution

LEVEL_METHODS = (OURS,) + BASELINES + RIVALS


def parse_levels(text, src):
    rows = []
    for scope, size, n, body in re.findall(r"^== (distinct|repeated) scope, \|S\| = (1|5-20): (\d+) instances\n   method[^\n]*\n((?:   .*\n)+)",
                                           text, re.M):
        for line in body.splitlines():
            f = line.split()
            if len(f) != 13 or f[2] != "|" or f[10] != "|":
                raise Missing("levels_table: line not understood: %r" % line)
            if int(f[1]) != int(n):
                raise Missing("levels_table %s |S|=%s: %s has %s instances, the block %s" % (scope, size, f[0], f[1], n))
            rows.append({"scope": scope, "size": size, "method": f[0], "n": int(f[1]),
                         "lo": float(f[3]), "q1": float(f[4]), "median": float(f[5]), "q3": float(f[6]),
                         "hi": float(f[7]), "max": float(f[8]), "beyond": int(f[9]),
                         "dist_r": float(f[11]), "sup_dist": float(f[12])})
    for scope in ("distinct", "repeated"):
        for size in ("1", "5-20"):
            have = sorted(r["method"] for r in rows if (r["scope"], r["size"]) == (scope, size))
            if have != sorted(LEVEL_METHODS):
                raise Missing("levels_table %s |S|=%s: methods %s, expected %s" % (scope, size, have, sorted(LEVEL_METHODS)))
    return rows


def levels(nums, machine):
    text = run_tool(["levels_table.py", "--machine=%s" % machine], "levels_table")
    src = "levels_table.py --machine=%s" % machine
    rows = parse_levels(text, src)
    nums.table("levels", ["scope", "size", "method"], rows, src)
    for scope in ("distinct", "repeated"):
        nums.put("levels.n.%s" % scope, sum(r["n"] for r in rows if r["scope"] == scope and r["method"] == OURS), src)
        for size in ("1", "5-20"):
            block = {r["method"]: r for r in rows if (r["scope"], r["size"]) == (scope, size)}
            ours = block[OURS]
            others = [block[m] for m in LEVEL_METHODS if m != OURS]
            tag = "levels.%s.%s" % (scope, size.replace("-", "_"))
            # The text states that CUT-HIDE has the lowest median Lost_rel and SupDist in every block,
            # and with several sensitive patterns also the lowest median distortion rate.
            measures = ("median", "sup_dist") + (("dist_r",) if size != "1" else ())
            for field in measures:
                if any(o[field] <= ours[field] for o in others):
                    raise Missing("%s: a rival has a median %s not above CUT-HIDE; the text says lowest" % (tag, field))
            for field, name in (("median", "lost_rel"), ("dist_r", "dist_r"), ("sup_dist", "sup_dist")):
                nums.put("%s.ours.%s" % (tag, name), ours[field], src)
                nums.put("%s.rivals.%s.min" % (tag, name), min(o[field] for o in others), src)
                nums.put("%s.rivals.%s.max" % (tag, name), max(o[field] for o in others), src)


# ---------------------------------------------------------------- dataset-level sensitivity analysis

def parse_sensitivity(text, src):
    rows = []
    for test, scope, body in re.findall(r"^== (H2|H2-R|H4b|H4b-R) \((distinct|repeated) scope\), dataset as the unit[^\n]*\n   method[^\n]*\n((?:   .*\n)+)",
                                        text, re.M):
        for line in body.splitlines():
            f = line.split("|")[0].split()
            if len(f) != 8:
                raise Missing("dataset_sensitivity: line not understood: %r" % line)
            rows.append({"test": test, "scope": scope, "method": f[0], "datasets": int(f[1]), "above": int(f[2]),
                         "positive": int(f[3]), "n": int(f[4]), "p": float(f[5]), "p_holm": float(f[6]),
                         "min_p": float(f[7])})
    have = sorted({r["test"] for r in rows})
    if have != ["H2", "H2-R", "H4b", "H4b-R"]:
        raise Missing("dataset_sensitivity: tests %s" % have)
    return rows


def sensitivity(nums, machine):
    text = run_tool(["dataset_sensitivity.py", "--machine=%s" % machine], "dataset_sensitivity")
    src = "dataset_sensitivity.py --machine=%s" % machine
    rows = parse_sensitivity(text, src)
    nums.table("sensitivity", ["test", "method"], rows, src)
    for test in ("H2", "H2-R", "H4b", "H4b-R"):
        rs = [r for r in rows if r["test"] == test]
        k = "sens.%s" % test.lower().replace("-", "")
        nums.put(k + ".datasets.min", min(r["datasets"] for r in rs), src)
        nums.put(k + ".datasets.max", max(r["datasets"] for r in rs), src)
        nums.put(k + ".p_holm.min", min(r["p_holm"] for r in rs), src)
        nums.put(k + ".p.min", min(r["p"] for r in rs), src)
        nums.put(k + ".positive.min", min(r["positive"] for r in rs), src)
        nums.put(k + ".positive.max", max(r["positive"] for r in rs), src)
        nums.put(k + ".min_attainable_p", min(r["min_p"] for r in rs), src)
    # The text states one dataset count for H2-R and H4b-R together.
    counts = {test: sorted({r["datasets"] for r in rows if r["test"] == test}) for test in ("H2-R", "H4b-R")}
    if counts["H2-R"] != counts["H4b-R"]:
        raise Missing("dataset counts differ between H2-R %s and H4b-R %s; the text states one count" % (counts["H2-R"], counts["H4b-R"]))


# ---------------------------------------------------------------- lots D and E (preregistration section 23)

# The intervals that give a verdict: H3 and the H3 part of H6 judge the distinct-item scope (main and degenerate
# groups; the repeated-item ratios are descriptive), H5a and H4a judge the main group of both scopes.
JUDGED_INTERVALS = {("H3", "distinct"), ("H6", "distinct"), ("H5a", "distinct"), ("H5a", "repeated"), ("H4a", "distinct"),
                    ("H4a", "repeated")}


def judged(r):
    return (r["test"], r["scope"]) in JUDGED_INTERVALS and (r["group"] == "main" or r["test"] in ("H3", "H6"))


def reopened(nums, machine):
    """Lots D and E from tools/reopened_analysis.py, run on the tables built above so that its reproduction check
    compares with this build, not with an earlier export."""
    with tempfile.TemporaryDirectory() as tmp:
        tables = Path(tmp) / "tables.json"
        tables.write_text(json.dumps({"tables": nums.tables}), encoding="utf-8")
        report = Path(tmp) / "report.json"
        run_tool(["reopened_analysis.py", "--machine=%s" % machine, "--numbers", str(tables), "--json", str(report),
                  "--stdout"], "reopened_analysis")
        data = json.loads(report.read_text(encoding="utf-8"))
    src = "reopened_analysis.py --machine=%s" % machine
    # Lot D: the non-inferiority test without the equal-mask filter.
    rows = []
    for scope in ("distinct", "repeated"):
        by_method = data["lot_d"][scope]
        if sorted(by_method) != sorted(("hha", "dbsh", "sbsh-r1", "sbsh-rmax")):
            raise Missing("lot D %s: baselines %s" % (scope, sorted(by_method)))
        for m, v in by_method.items():
            c = v["cross"]
            rows.append({"scope": scope, "method": m, "n": v["n"], "median": v["median"], "p_holm": v["p_holm"],
                         "verdict": v["verdict"], "rb_shifted": v["rb_shifted"], "excluded": v["excluded"],
                         **{"cross_" + k.replace("/", "_"): c.get(k, 0) for k in
                            ("fewer/fewer", "fewer/same", "fewer/more", "same/fewer", "same/same", "same/more",
                             "more/fewer", "more/same", "more/more")}})
        ns = {v["n"] for v in by_method.values()}
        if len(ns) != 1:
            raise Missing("lot D %s: the baselines have different n %s; the text states one" % (scope, sorted(ns)))
        nums.put("noninf.%s.n" % scope, ns.pop(), src)
        rs = [r for r in rows if r["scope"] == scope]
        nums.put("noninf.%s.fewer_more.min" % scope, min(r["cross_fewer_more"] for r in rs), src)
        nums.put("noninf.%s.fewer_more.max" % scope, max(r["cross_fewer_more"] for r in rs), src)
        nums.put("noninf.%s.median.min" % scope, min(r["median"] for r in rs), src)
        nums.put("noninf.%s.median.max" % scope, max(r["median"] for r in rs), src)
        nums.put("noninf.%s.p_holm.max" % scope, max(r["p_holm"] for r in rs), src)
    nums.put("noninf.repeated.hha.more_more",
             next(r["cross_more_more"] for r in rows if r["scope"] == "repeated" and r["method"] == "hha"), src)
    nums.table("noninf", ["scope", "method"], rows, src)
    e = data["lot_e"]
    # Lot E (1): intervals.
    for r in e["intervals"]:
        base = "ci.%s.%s.%s.%s" % (r["test"].lower(), r["scope"], r["group"], r["method"])
        nums.put(base + ".lo", r["lo"], src)
        nums.put(base + ".hi", r["hi"], src)
    nums.table("ci", ["test", "scope", "group", "method"], e["intervals"], src)
    # Lot E (4): H4a by size.
    for r in e["h4a_size"]:
        nums.put("h4a.size.%s.%s.s%d" % (r["scope"], r["method"], r["size"]), r["median"], src)
    nums.table("h4a_size", ["scope", "method", "size"], e["h4a_size"], src)
    # Lot E (2): the datasets with equal-count instances in H2-R, the same for every baseline.
    sets = {}
    for r in e["per_dataset"]:
        if r["test"] == "H2-R" and r["n_diff"] > 0:
            sets.setdefault(r["method"], set()).add(r["dataset"])
    if len({tuple(sorted(s)) for s in sets.values()}) != 1 or len(sets) != 4:
        raise Missing("H2-R: the datasets with equal-count instances differ between baselines: %s; the text names one set"
                      % {k: sorted(v) for k, v in sets.items()})
    names = sorted(next(iter(sets.values())))
    nums.put("h2r.equal.datasets", len(names), src)
    nums.put("names.h2r.equal", ", ".join(names[:-1]) + " and " + names[-1], src)
    nums.table("per_dataset", ["test", "method", "dataset"], e["per_dataset"], src)
    nums.table("rb_raw", ["test", "method"], e["rb_raw"], src)
    # Lot E (5): tests, Holm families and equivalence verdicts of the tables of this build.
    nums.put("tests.total", sum(f["tests"] for f in e["families"]), src)
    nums.put("tests.families", len(e["families"]), src)
    nums.put("tests.equivalence", sum(f["equivalence"] for f in e["families"]), src)
    reopened_lots(nums, data, src)
    pairs_split(nums, data, src)


def no_mining_numbers(nums):
    """CUT-HIDE without F_sigma(D) (tools/no_mining.py report, whose checks stop on a missing or unhidden set)."""
    import no_mining
    try:
        totals = no_mining.report(ROOT, "dev", write=lambda line: None)
    except no_mining.Broken as e:
        raise Missing("no mining: %s" % e)
    put_no_mining(nums, totals, "no_mining.py report --machine=dev")


def put_no_mining(nums, totals, src):
    """Totals of masks and Lost of the run without F_sigma(D) against every other method, on the sets both finish, and
    the relations the text states: with one pattern the masks are those of CUT-HIDE; with several, fewer masks and
    fewer lost patterns in total than each baseline; more lost patterns than with F_sigma(D) in every block."""
    extra = []
    for block, t in totals.items():
        several = block in ("db-5", "db-10", "db-20")
        nums.put("nomine.%s.sets" % block, t["sets"], src)
        for tag in sorted({k[0] for k in t if isinstance(k, tuple) and k[1] == "n"}):
            for what in ("masks", "lost"):
                here, there = t[tag, what, "here"], t[tag, what, "there"]
                for name, value in (("ours", here), ("other", there), ("fewer", t[tag, what, "fewer"]),
                                    ("more", t[tag, what, "more"])):
                    nums.put("nomine.%s.%s.%s.%s" % (block, tag, what, name), value, src)
                if several and tag != "with" and not here < there:
                    raise Missing("no mining, %s: %s of %s not above those of CUT-HIDE without mining" % (block, what, tag))
        if not t["with", "lost", "here"] > t["with", "lost", "there"]:
            raise Missing("no mining, %s: Lost is not higher without the frequent patterns" % block)
        if block in ("db-1", "seq-1") and t["with", "masks", "equal"] != t["sets"]:
            raise Missing("no mining, %s: the masks differ with one pattern" % block)
        if several:
            extra.append(t["with", "masks", "here"] / t["with", "masks", "there"] - 1)
    if len(extra) != 3:
        raise Missing("no mining: %d blocks with several patterns" % len(extra))
    nums.put("nomine.extra_masks.min", min(extra), src)
    nums.put("nomine.extra_masks.max", max(extra), src)


def deletion_numbers(nums):
    """The release without mask symbols (tools/deletion_release.py, whose checks stop on a missing or unhidden set)."""
    import deletion_release
    try:
        groups = deletion_release.collect(ROOT, "dev", tuple(deletion_release.LOTS))
    except deletion_release.Broken as e:
        raise Missing("deletion: %s" % e)
    put_deletion(nums, groups, "deletion_release.py report --machine=dev --lot=main,sbsh")


def put_deletion(nums, groups, src):
    """Totals per number of patterns and scope of CUT-HIDE (with and without F_sigma(D)) against the masks it needs when
    the symbols stay and against each repeated baseline, and the relations the text states: with one pattern never more
    deletions than a baseline; in every group fewer deletions in total than each."""
    import deletion_release as dr
    baselines = [k for lot in dr.LOTS.values() for k in lot if k not in (dr.OURS, dr.UNIFORM)]
    if set(groups) != {(b, k) for b in dr.BLOCKS for k in ("distinct", "repeated")}:
        raise Missing("deletion: groups %s" % sorted(groups))
    surplus, ratios = {}, {}
    for (block, kind), records in groups.items():
        name = "delete.%s.%s" % (kind, "s1" if block == "one" else "s5")
        t = dr.tally(records, dr.OURS, "masks")
        if t["n"] != len(records):
            raise Missing("deletion, %s: a set without its masks" % name)
        nums.put(name + ".sets", len(records), src)
        nums.put(name + ".deleted", t["deleted", "here"], src)
        nums.put(name + ".masks", t["deleted", "there"], src)
        nums.put(name + ".as_masks", t["deleted", "equal"], src)
        if (block, kind) == ("one", "distinct") and t["deleted", "equal"] != len(records):
            raise Missing("deletion: with one distinct-item pattern the deletions differ from the masks on some set; the text says never")
        surplus[block, kind] = t["deleted", "here"] / t["deleted", "there"] - 1
        nums.put(name + ".surplus", surplus[block, kind], src)
        plain = dr.tally(records, dr.UNIFORM, dr.OURS)
        for what in ("deleted", "lost", "ghost"):
            nums.put("%s.unweighted.%s" % (name, what), plain[what, "here"], src)
            nums.put("%s.%s" % (name, "ours." + what), plain[what, "there"], src)
        for k in baselines:
            t = dr.tally(records, dr.OURS, k)
            label = "%s.%s" % (name, k.replace("-deleting", ""))
            nums.put(label + ".n", t["n"], src)
            for what in ("deleted", "lost", "ghost"):
                nums.put("%s.%s.ours" % (label, what), t[what, "here"], src)
                nums.put("%s.%s.other" % (label, what), t[what, "there"], src)
                nums.put("%s.%s.ours_more" % (label, what), t[what, "more"], src)
                nums.put("%s.%s.ours_fewer" % (label, what), t[what, "fewer"], src)
            if not t["n"] or not t["deleted", "here"] < t["deleted", "there"]:
                raise Missing("deletion, %s: CUT-HIDE does not delete fewer events in total" % label)
            if block == "one" and t["deleted", "more"]:
                raise Missing("deletion, %s: more deletions than a baseline on %d sets" % (label, t["deleted", "more"]))
            ratios[block, kind, k] = t["deleted", "there"] / t["deleted", "here"]
            nums.put(label + ".ratio", ratios[block, kind, k], src)
    for block, size in (("one", "s1"), ("five", "s5")):
        for kind in ("distinct", "repeated"):
            values = [ratios[block, kind, k] for k in baselines]
            nums.put("delete.%s.%s.ratio.min" % (kind, size), min(values), src)
            nums.put("delete.%s.%s.ratio.max" % (kind, size), max(values), src)
    # The two kinds of patterns together, and per dataset the least saving, for the sentences of the text.
    for block, size in (("one", "s1"), ("five", "s5")):
        records = [r for (b, _), rows in sorted(groups.items()) for r in rows if b == block]
        name = "delete.both.%s" % size
        t = dr.tally(records, dr.OURS, "masks")
        nums.put(name + ".sets", len(records), src)
        nums.put(name + ".surplus", t["deleted", "here"] / t["deleted", "there"] - 1, src)
        plain = dr.tally(records, dr.UNIFORM, dr.OURS)
        nums.put(name + ".unweighted.surplus", plain["deleted", "here"] / plain["deleted", "there"] - 1, src)
        nums.put(name + ".unweighted.lost_ratio", plain["lost", "here"] / plain["lost", "there"], src)
        savings = {}
        for k in baselines:
            t = dr.tally(records, dr.OURS, k)
            label = "%s.%s" % (name, k.replace("-deleting", ""))
            if t["n"] != len(records):
                raise Missing("deletion, %s: %d of %d sets finished" % (label, t["n"], len(records)))
            if t["deleted", "more"]:
                raise Missing("deletion, %s: more deletions on %d sets; the text says never" % (label, t["deleted", "more"]))
            for what in ("deleted", "lost", "ghost"):
                if t[what, "here"] >= t[what, "there"]:
                    raise Missing("deletion, %s: CUT-HIDE does not have the smaller total of %s" % (label, what))
                savings[what, k] = 1 - t[what, "here"] / t[what, "there"]
                nums.put("%s.%s.saving" % (label, what), savings[what, k], src)
                nums.put("%s.%s.fewer_share" % (label, what), t[what, "fewer"] / t["n"], src)
                nums.put("%s.%s.more_share" % (label, what), t[what, "more"] / t["n"], src)
        for what in ("deleted", "lost", "ghost"):
            values = [savings[what, k] for k in baselines]
            nums.put("%s.%s.saving.min" % (name, what), min(values), src)
            nums.put("%s.%s.saving.max" % (name, what), max(values), src)
            more = [dr.tally(records, dr.OURS, k)[what, "more"] / len(records) for k in baselines]
            nums.put("%s.%s.more_share.max" % (name, what), max(more), src)
        rows = [{"size": size, "method": k.replace("-deleting", ""),
                 "deleted": sum(r[k][0] for r in records), "lost": sum(r[k][1] for r in records),
                 "ghost": sum(r[k][2] for r in records), "n": len(records)}
                for k in [dr.OURS, dr.UNIFORM] + baselines]
        nums.table("deletion_%s" % size, ["method"], rows, src)
    # Where the least number of deletions saves little: one pattern, per dataset and baseline.
    weakest = {}
    for name in sorted({r["dataset"] for (b, _), rows in groups.items() if b == "one" for r in rows}):
        records = [r for (b, _), rows in groups.items() if b == "one" for r in rows if r["dataset"] == name]
        weakest[name] = max(1 - sum(r[dr.OURS][0] for r in records) / sum(r[k][0] for r in records) for k in baselines)
    small = sorted(d for d, v in weakest.items() if v < 0.05)
    if small != ["bpi2012", "fifa"]:
        raise Missing("deletion: the datasets with a saving below 5 %% are %s; the text names bpi2012 and fifa" % small)
    nums.put("delete.both.s1.small_saving.max", max(weakest[d] for d in small), src)


def seq_one_numbers(nums, machine):
    """HIDE-SEQ with r = 1: CUT-HIDE against the methods of Zhao et al. (tools/zhao_comparison.py) and the share of the
    sequences whose number of masks is proven least (tools/seq_minimum.py check)."""
    import seq_minimum
    import zhao_comparison
    try:
        data = zhao_comparison.report(ROOT, machine, "dev", write=lambda line: None)
        minimum = seq_minimum.check(ROOT, "dev", machine, write=lambda line: None)
    except seq_minimum.Broken as e:
        raise Missing("HIDE-SEQ with r = 1: %s" % e)
    put_seq_one(nums, data, minimum, "zhao_comparison.py report --machine=%s" % machine)
    put_added(nums, data["info"], lambda name: sum(1 for l in open(ROOT / "datasets" / (name + ".txt"), encoding="utf-8")
                                                   if l.strip() and l[0] not in "#@"),
              "zhao_comparison.py report --machine=%s" % machine)


# The datasets that only the comparison with FPH, DBPH and SSPH uses; the text describes each of them.
ADDED = ("bpi2017", "foursquare_nyc", "hospital_billing", "road_fines")


def put_added(nums, info, sequences, src):
    """The datasets outside the dataset table that the comparison with r = 1 pools: their sequences and their instances."""
    found = {k: n for k, n in info.items() if isinstance(k, tuple) and k[0] == "added"}
    if sorted({k[1] for k in found}) != sorted(ADDED):
        raise Missing("HIDE-SEQ with r = 1: added datasets %s; the text describes %s" % (sorted({k[1] for k in found}), ADDED))
    for name in ADDED:
        nums.put("seqone.added.%s.sequences" % name, sequences(name), "datasets/%s.txt" % name)
    for size in (1, 5):
        nums.put("seqone.added.s%d.instances" % size, sum(n for k, n in found.items() if k[2] == size), src)


def put_seq_one(nums, data, minimum, src):
    """Counts with the scopes together, and the relations the text states: never more masks than FPH, DBPH or SSPH; fewer
    lost patterns on most instances and in total; non-inferior in Lost in every family; never more masks than the greedy rule."""
    methods = ("fph", "dbph", "ssph")
    for size in (1, 5):
        cells = {m: data["table"][size, "both", m] for m in methods}
        if len({t["instances"] for t in cells.values()}) != 1:
            raise Missing("HIDE-SEQ with r = 1: the methods have different instances with |S| = %d" % size)
        for what in ("masks", "lost"):      # one key per evaluation group, for the sentences of both
            nums.put("seqone.%s.s%d.instances" % (what, size), cells["fph"]["instances"], src)
        for m, t in cells.items():
            if t["masks", "more"]:
                raise Missing("HIDE-SEQ with r = 1: CUT-HIDE uses more masks than %s on %d instances; the text says never"
                              % (m, t["masks", "more"]))
            if not (2 * t["lost", "fewer"] > t["n"] and t["lost", "ours"] < t["lost", "other"]):
                raise Missing("HIDE-SEQ with r = 1: CUT-HIDE does not lose fewer patterns than %s on most instances and in total" % m)
            for what in ("masks", "lost"):
                base = "seqone.%s.s%d.%s" % (what, size, m)
                nums.put(base + ".fewer", t[what, "fewer"], src)
                nums.put(base + ".more", t[what, "more"], src)
                nums.put(base + ".saving", 1 - t[what, "ours"] / t[what, "other"], src)
            nums.put("seqone.masks.s%d.%s.n" % (size, m), t["n"], src)
    rows = [dict(v, group=g, scope=s, method=m) for (g, s), family in sorted(data["tests"].items()) for m, v in family.items()]
    bad = [(r["group"], r["scope"], r["method"], r["verdict"]) for r in rows if r["verdict"] != "non-inferior"]
    if bad or len(data["tests"]) != 4:
        raise Missing("HIDE-SEQ with r = 1: non-inferior in every family, says the text; %d families, not so: %s" % (len(data["tests"]), bad))
    nums.put("seqone.lost.p_holm.max", max(r["p_holm"] for r in rows), src)
    nums.table("seqone_test", ["group", "scope", "method"], rows, src)
    check = "seq_minimum.py check --machine=dev"
    if minimum["masks"] >= minimum["masks earlier"]:
        raise Missing("HIDE-SEQ with r = 1: the search per sequence does not lower the masks of the greedy rule")
    nums.put("seqone.masks.proven.share", minimum["sequences proven"] / minimum["sequences"], check)
    nums.put("seqone.masks.proven.sets", minimum["all proven"], check)
    nums.put("seqone.masks.greedy.fewer", minimum["fewer than earlier"], check)
    nums.put("seqone.masks.greedy.saving", 1 - minimum["masks"] / minimum["masks earlier"], check)


def revision_numbers(nums, machine):
    """The distance to the least number of masks on small instances, and the running time on generated data."""
    import revision_summary as rs
    quiet = lambda line: None  # noqa: E731
    try:
        put_ilp(nums, rs.gap_of(machine, quiet), "revision_summary.py --machine=%s, gap" % machine)
        put_scale(nums, rs.scale_of(machine, quiet), "revision_summary.py --machine=%s, scale" % machine)
        put_planted(nums, rs.planted_of(machine, quiet), "revision_summary.py --machine=%s, planted" % machine)
    except rs.Bad as e:
        raise Missing("revision summary: %s" % e)


def put_ilp(nums, gap, src):
    """The relations the text states: the least number of masks on every instance with one pattern; with several, CUT-HIDE
    reaches it more often and stays closer in total than every baseline, among which SBSH-min is the closest."""
    ours, near, groups = "cut-hide", "sbsh-r1", gap["groups"]
    if sorted(groups) != [(s, z) for s in ("distinct", "repeated") for z in (1, 5)]:
        raise Missing("integer program: groups %s" % sorted(groups))
    nums.put("ilp.compared", gap["compared"], src)
    nums.put("ilp.unproven", sum(g[None]["all"] - g[None]["solved"] for g in groups.values()), src)
    nums.put("ilp.s1.n", sum(groups[s, 1][ours]["n"] for s in ("distinct", "repeated")), src)
    for (scope, size), g in sorted(groups.items()):
        rivals = {m: v for m, v in g.items() if m and not m.startswith("cut-hide")}
        if any(v["n"] != g[None]["solved"] for m, v in g.items() if m) or len(rivals) != 4:
            raise Missing("integer program: %s, %d pattern(s): methods with other instances" % (scope, size))
        if size == 1:
            if g[ours]["optimal"] != g[ours]["n"]:
                raise Missing("integer program: CUT-HIDE is above the minimum with one %s pattern" % scope)
            continue
        if max(v["optimal"] for v in rivals.values()) >= g[ours]["optimal"] or min(v["masks"] for v in rivals.values()) <= g[ours]["masks"]:
            raise Missing("integer program: a baseline is as close to the minimum as CUT-HIDE, %s" % scope)
        if (max(v["optimal"] for v in rivals.values()), min(v["masks"] for v in rivals.values())) != (g[near]["optimal"], g[near]["masks"]):
            raise Missing("integer program: SBSH-min is not the closest baseline, %s" % scope)
        nums.put("ilp.%s.n" % scope, g[ours]["n"], src)
        for name, m in (("ours", ours), ("near", near)):
            nums.put("ilp.%s.%s.optimal" % (scope, name), g[m]["optimal"], src)
            nums.put("ilp.%s.%s.excess" % (scope, name), g[m]["masks"] / g[m]["least"] - 1, src)
        nums.put("ilp.%s.ours.largest" % scope, g[ours]["largest"], src)
    put_ilp_lost(nums, groups, src)


def put_ilp_lost(nums, groups, src):
    """The least Lost among the solutions with the fewest masks. The relations the text states: with one pattern the number
    of instances at the optimum grows from cut-hide to cut-hide-rw to cut-hide-rw-ls; with five the three are equal and miss
    the least Lost on over a third of the instances where they use the fewest masks; no baseline attains it half as often."""
    rows = []
    for (scope, size), g in sorted(groups.items(), key=lambda x: (x[0][1], x[0][0])):
        opt = {m: v["lost_optimal"] for m, v in g.items() if m}
        fw, aw, full = (opt[m] for m in ("cut-hide", "cut-hide-rw", OURS))
        if size == 1 and not fw < aw < full:
            raise Missing("integer program, least Lost: %s, one pattern: not growing over the variants: %s" % (scope, opt))
        if size > 1 and (len({tuple(sorted(g[m].items())) for m in ("cut-hide", "cut-hide-rw", OURS)}) != 1
                         or 3 * (g[OURS]["optimal"] - full) <= g[OURS]["optimal"]):
            raise Missing("integer program, least Lost: %s, %d patterns: the variants differ, or rarely miss it" % (scope, size))
        if 2 * max(n for m, n in opt.items() if not m.startswith("cut-hide")) >= fw:
            raise Missing("integer program, least Lost: %s, %d pattern(s): a baseline attains it half as often: %s" % (scope, size, opt))
        if any(not v["optimal"] >= v["lost_n"] >= max(1, v["lost_optimal"]) for m, v in g.items() if m):
            raise Missing("integer program, least Lost: %s, %d pattern(s): no instance to average over, or too many" % (scope, size))
        rows += [dict(scope=scope, size=size, method=m, n=v["n"], at_R=v["optimal"], opt=v["lost_optimal"], excess=v["lost_excess"], excess_n=v["lost_n"],
                      mean_excess=v["lost_excess"] / v["lost_n"])
                 for m, v in g.items() if m]
    nums.put("ilp.lost.n", sum(g[None]["solved"] for g in groups.values()), src)
    nums.put("ilp.lost.unproven", sum(g[None]["solved"] - g[None]["lost_solved"] for g in groups.values()), src)
    nums.table("ilplost", ["scope", "size", "method"], rows, src)


SEPSIS_PATH = ("ER Registration", "ER Sepsis Triage", "LacticAcid", "IV Antibiotics")


def sepsis_case(machine):
    """part -> {"rows": method -> (masks, lost, non-sensitive patterns), "lost": method -> lost patterns, "items"} of the first
    sensitive set of five patterns drawn on the sepsis log at sigma 300. The counts come from the SC3 files of the machine;
    the lost patterns, which SC3 does not write, from the case files, whose set and counts must be the same."""
    out, folder = {}, INV / "sepsis-case-20261231"
    with open(ROOT / "datasets" / "sepsis.txt", encoding="utf-8") as f:
        items = {int(l.split("=")[1]): l.rstrip("\n").split("=", 2)[2] for l in f if l.startswith("@ITEM=")}
    for part, gmax in (("narrow", "1"), ("wide", "3")):
        rows = [r for p in files(INV, "SC3", machine) for o in [options_of(p)]
                if dataset_name(o["dataset"]) == "sepsis" and (o["sigma"], o["gmin"], o["gmax"], o["sensitiveSize"], o["patternKind"])
                == ("300", "0", gmax, "5", "repeated") for r in rows_of(p)]
        case = [l.rstrip("\n").split("\t") for l in open(folder / ("sepsis_0_%s_sigma300.tsv" % gmax), encoding="utf-8")]
        chosen = one_value({f[1] for f in case if f[0] == "SENS"})
        first = next((r["sensitive_set"] for r in rows if r["stratum"] == "p10"), None)
        if chosen != first:
            raise Missing("sepsis case: the set of the case file is not the first set drawn at [0,%s]" % gmax)
        counts = {}
        for r in rows:
            if r["sensitive_set"] == chosen:
                if r["status"] or r["method_key"] in counts:
                    raise Missing("sepsis case: %s twice, or with a status" % r["method_key"])
                counts[r["method_key"]] = (int(r["mask_count"]), int(r["lost"]), int(r["nonsensitive_before"]))
        lost = {f[1]: set() for f in case if f[0] == "M"}
        for f in case:
            if f[0] == "L":
                lost[f[1]].add(f[2])
        for f in case:
            if f[0] == "M" and (counts.get(f[1]) != tuple(int(x) for x in f[2:5]) or len(lost[f[1]]) != int(f[3])):
                raise Missing("sepsis case: %s, [0,%s]: the case file and the machine differ" % (f[1], gmax))
        out[part] = {"rows": counts, "lost": lost, "items": items}
    return out


def put_sepsis(nums, case, src):
    """The relations the text states: under [0,3] CUT-HIDE masks and loses less than every baseline, keeps the named path and
    HHA loses it; under [0,1] CUT-HIDE and both SBSH lose nothing, and the two SBSH use the same number of masks."""
    wide, narrow = case["wide"]["rows"], case["narrow"]["rows"]
    if not {OURS, *BASELINES} <= set(wide) & set(narrow):
        raise Missing("sepsis case: methods %s, %s" % (sorted(wide), sorted(narrow)))
    if any(wide[m][0] <= wide[OURS][0] or wide[m][1] <= wide[OURS][1] for m in BASELINES):
        raise Missing("sepsis case: a baseline masks or loses no more than CUT-HIDE under [0,3]")
    code = {v: k for k, v in case["wide"]["items"].items()}
    path = str([code.get(x) for x in SEPSIS_PATH])
    if path in case["wide"]["lost"][OURS] or path not in case["wide"]["lost"]["hha"]:
        raise Missing("sepsis case: the path %s is not kept by CUT-HIDE and lost by HHA" % path)
    if any(narrow[m][1] for m in (OURS, "sbsh-r1", "sbsh-rmax")) or narrow["sbsh-r1"] != narrow["sbsh-rmax"]:
        raise Missing("sepsis case: CUT-HIDE or SBSH loses a pattern under [0,1], or the two SBSH differ")
    if not all(narrow[m][1] for m in ("hha", "dbsh")):
        raise Missing("sepsis case: HHA or DBSH also loses nothing under [0,1]")
    nums.put("sepsis.wide.n", one_value({v[2] for v in wide.values()}), src)
    for i, what in enumerate(("masks", "lost")):
        nums.put("sepsis.wide.ours.%s" % what, wide[OURS][i], src)
        nums.put("sepsis.wide.base.%s.min" % what, min(wide[m][i] for m in BASELINES), src)
        nums.put("sepsis.wide.base.%s.max" % what, max(wide[m][i] for m in BASELINES), src)
    nums.put("sepsis.narrow.ours.masks", narrow[OURS][0], src)
    nums.put("sepsis.narrow.sbsh.masks", narrow["sbsh-r1"][0], src)


DEV = "dev"            # the label of the development machine; its files hold counts, never times
REFINED = {"occ": ("occurrence", "occurrence-refine"), "hhastop": ("hha-stop", "hha-stop-refine")}


def refined_rivals(machine):
    """The instances of preregistration section 41.2: key -> {method: (masks, Lost)} of the refined rivals (development
    machine) and, from the main comparison, of the same rivals, CUT-HIDE and CUT-HIDE followed by the refinement."""
    new = {k for _, k in REFINED.values()}
    out, cells = defaultdict(dict), 0
    for where, wanted in ((DEV, new), (machine, {OURS, REFINE} | {k for k, _ in REFINED.values()})):
        for p in report_only.files(files(INV, "SC3", where)):
            options = options_of(p)
            if not wanted & set(options.get("methods", "").split(",")):
                continue
            cells += where == DEV
            for r in rows_of(p):
                if r["method_key"] not in wanted or r["sensitive_set"].count("[") <= 2:
                    continue
                key = (dataset_name(r["dataset"]), r["gap"], r["sigma"], options.get("patternKind", ""), r["sensitive_set"])
                value = (int(r["mask_count"]), int(r["lost"]), float(r["lost_rel"])) if not r["status"] else r["status"]
                if out[key].setdefault(r["method_key"], value) != value:
                    raise Missing("refined rivals: two different rows of %s on %s" % (r["method_key"], key))
    return cells, {k: v for k, v in out.items() if set(v) & new or REFINE in v}


def put_refined_rivals(nums, data, src):
    """The masks of each refined rival over those of the refined CUT-HIDE on the same set, and what the rule fixed in
    preregistration section 41.2 says. The refinement never adds a mask to the solution it starts from."""
    cells, sets = data
    methods = {OURS, REFINE} | {k for pair in REFINED.values() for k in pair}
    odd = [(k, sorted(methods - set(v))) for k, v in sets.items() if set(v) != methods or any(isinstance(x, str) for x in v.values())]
    if cells != 69 or odd:          # the 82 planned cells without the 13 of protein_sdb1
        raise Missing("refined rivals: %d cells, expected 69; %d sets incomplete or not finished, first %s" % (cells, len(odd), odd[:1]))
    nums.put("refine.rivals.n", len(sets), src)
    rows = []
    for label, (plain, refined) in REFINED.items():
        if any(v[refined][0] > v[plain][0] for v in sets.values()):
            raise Missing("refined rivals: %s uses more masks than %s on some set" % (refined, plain))
        group = defaultdict(list)
        for k, v in sets.items():
            for cell in (("all", "all"), (k[3], str(len(re.findall(r"\[[^\[\]]+\]", k[4]))))):
                group[cell].append(v)
        for (scope, size), part in sorted(group.items()):
            ratio = [v[refined][0] / v[REFINE][0] for v in part]
            rows.append({"scope": scope, "size": size, "method": refined, "n": len(part), "median_ratio": statistics.median(ratio),
                         "median_ratio_unrefined_ours": statistics.median(v[refined][0] / v[OURS][0] for v in part),
                         "fewer": sum(x < 1 for x in ratio), "equal": sum(x == 1 for x in ratio), "more": sum(x > 1 for x in ratio),
                         "median_lost_rel_difference": statistics.median(v[refined][2] - v[REFINE][2] for v in part),
                         "lost_lower": sum(v[refined][1] < v[REFINE][1] for v in part),
                         "lost_higher": sum(v[refined][1] > v[REFINE][1] for v in part)})
        whole = next(r for r in rows if (r["scope"], r["method"]) == ("all", refined))
        if whole["median_ratio"] <= 1.05 and whole["median_lost_rel_difference"] <= 0:
            raise Missing("refined rivals: %s is within 5%% of the refined CUT-HIDE without losing more; the text credits the "
                          "greedy rule with the masks saved" % refined)
        nums.put("refine.%s.ratio" % label, whole["median_ratio"], src)
        nums.put("refine.%s.fewer" % label, whole["fewer"], src)
    nums.table("refined_rivals", ["scope", "size", "method"], rows, src)


def per_user_rows():
    """The rows of the check-ins with a limit per user (preregistration section 41.1), from the development machine."""
    found = files(INV, "EXPOSESEQ", DEV)
    if len(found) != 1 or options_of(found[0]).get("r") != "2":
        raise Missing("EXPOSESEQ: one file with r = 2 expected, found %s" % [Path(p).name for p in found])
    return rows_of(found[0])


def put_per_user(nums, rows, src):
    mine = [r for r in rows if r["method_key"] == "cut-hide"]
    twice = [r for r in mine if r["pattern"] == "[141, 141]"]
    if len(twice) != 1 or len(mine) != nums.values["expose.items.patterns"]["value"]:
        raise Missing("EXPOSESEQ: %d patterns of CUT-HIDE, %d rows of [141, 141]" % (len(mine), len(twice)))
    if any(int(r["max_after"]) >= int(r["r"]) or int(r["max_before"]) < int(r["max_after"]) for r in rows):
        raise Missing("EXPOSESEQ: a pattern still reaches r in some sequence")
    nums.put("expose.items.seq.masks", int(one_value(r["mask_count"] for r in mine)), src)
    nums.put("expose.items.seq.lost", int(one_value(r["lost"] for r in mine)), src)
    nums.put("expose.items.twice.max.before", int(twice[0]["max_before"]), src)
    nums.put("expose.items.twice.max.after", int(twice[0]["max_after"]), src)


def alone(machine):
    """dataset -> method -> rows of the runs with one method per process (results/alone), kept apart from the timed batches."""
    out = {}
    for p in files(TIMED / "alone", "SC6STEPS", machine):
        options = options_of(p)
        cell = out.setdefault(dataset_name(options["dataset"]), {})
        if options["methods"] in cell:
            raise Missing("results/alone: two files of %s on %s" % (options["methods"], options["dataset"]))
        cell[options["methods"]] = [r for r in rows_of(p) if r["method_key"] != "mine-frequent"]
    return out


def put_alone(nums, runs, src):
    """Memory on the road traffic fines log, one method per process: CUT-HIDE runs out of memory on exactly one set, and
    every baseline finishes on every set."""
    cell = runs.get("road_fines", {})
    if set(cell) != {OURS} | set(BASELINES):
        raise Missing("results/alone, road_fines: methods %s" % sorted(cell))
    if any({r["method_key"] for r in rows} != {m} for m, rows in cell.items()):
        raise Missing("results/alone, road_fines: a file holds another method than its options name")
    failed = {r["sensitive_set"] for r in cell[OURS] if r["status"]}
    if len(failed) != 1 or {r["status"] for r in cell[OURS] if r["status"]} != {"OOM"}:
        raise Missing("road_fines: CUT-HIDE alone fails on %d sets; the text says it runs out of memory on one" % len(failed))
    sets = {r["sensitive_set"] for r in cell[OURS]}
    for m in BASELINES:
        if any(r["status"] for r in cell[m]) or {r["sensitive_set"] for r in cell[m]} != sets:
            raise Missing("road_fines: %s alone does not finish on every set" % m)
        nums.put("oom.road_fines.%s.peak" % m, max(float(r["peak_heap_pools_mb"]) for r in cell[m] if r["sensitive_set"] in failed), src)
    nums.put("oom.road_fines.sets", len(sets), src)


def put_planted(nums, planted, src):
    """The sweep of the number of copies: CUT-HIDE at the minimum everywhere, the largest excess of any baseline, and the
    published methods, which leave no planted pattern frequent at one copy and every one from two copies on."""
    sizes, gaps = {1, 2, 3, 4, 6}, {"[0,1]", "[0,3]"}
    grid = {(g, c) for g in gaps for c in sizes}
    ours = {k: v for k, v in planted["excess"].items() if k[2].startswith("cut-hide")}
    base = {k: v for k, v in planted["excess"].items() if k[2] in BASELINES}
    for what, d, methods in (("CUT-HIDE", {k: v for k, v in ours.items() if k[2] == OURS}, 1), ("baselines", base, len(BASELINES)),
                             ("published methods", planted["exposed"], 4)):
        if {k[:2] for k in d} != grid or len(d) != methods * len(grid):
            raise Missing("planted: %s on %d cells, expected %d" % (what, len(d), methods * len(grid)))
    if any(ours.values()):
        raise Missing("planted: CUT-HIDE is above the minimum in some cell")
    for (gap, c, m), (left, n) in planted["exposed"].items():
        if n != 10 or left != (0 if c == 1 else n):
            raise Missing("planted: %s leaves %d of %d frequent at %d copies, %s; the text says none at one copy and all "
                          "from two on" % (m, left, n, c, gap))
    nums.put("planted.excess.max", max(base.values()), src)


def leave_one_out(nums, machine):
    """The tests of Lost at equal masking count with one dataset left out, on the tables of this build."""
    import lost_robustness as lr
    numbers = {"tables": nums.tables, "values": nums.values}
    loaded = lr.ra.reproduce(machine, numbers, lambda line: None)[("SC3", "zero")]
    lr.check_full(loaded, numbers)
    put_leave_one_out(nums, lr.leave_one_out(loaded), "lost_robustness.py --machine=%s, leave one out" % machine)
    put_dominance(nums, lr.dominance(loaded), lr.dominance(loaded, by_dataset=True),
                  "lost_robustness.py --machine=%s, dominance" % machine)


def threshold_numbers(nums, machine):
    """The sensitivity of the verdicts to the thresholds (preregistration section 43), on the tables of this build."""
    import threshold_sensitivity as ts
    numbers = {"tables": nums.tables}
    try:
        data = ts.Data(machine, numbers, lambda line: None)
        ts.check_base(data, numbers)
        parts = ts.compute(data, numbers)
    except ts.ra.Failed as e:
        raise Missing("threshold_sensitivity: %s" % e)
    put_thresholds(nums, ts.summarize(*parts), parts, "threshold_sensitivity.py --machine=%s" % machine)


def put_thresholds(nums, summary, parts, src):
    whole = [r for r in parts[1] if r["value"] == 0.20]
    want = {(r["scope"], r["method"]): (r["instances"], r["same_lt"] + r["more_lt"] + r["more_eq"]) for r in nums.tables["h2"]["rows"]}
    if {(r["scope"], r["method"]): (r["instances"], r["dominates"]) for r in whole} != want:
        raise Missing("threshold sensitivity: the dominance counts at the thresholds in use differ from table h2")
    for k in ("group.n", "group.changed", "group.without_file", "dom.share.min", "ratio.n", "ratio.changed",
              "ratio.crossing_changed", "equiv.n", "equiv.changed"):
        nums.put("sens." + k, summary[k], src)
    for k, v in summary["dom.share"].items():
        nums.put("sens.dom.share.%s" % k, v, src)
    for r in parts[2]:
        if (r["threshold"], r["value"], r["scope"]) == ("rho_high", 0.30, "distinct") and r["method"].startswith("sbsh"):
            nums.put("sens.ratio_one.0.3.%s" % r["method"], r["median"], src)
    check_threshold_sentences(summary)
    # Preregistration section 43.3: a stop means that a verdict changes on the grid; the manuscript then says which.
    nums.put("sens.stopped", int(summary["stopped"]), src)
    names = ("groups", "dominance", "ratio_one", "superiority", "ratio_verdicts", "equivalence")
    for name, rows in zip(names, parts):
        nums.table("threshold_" + name, list(rows[0]), rows, src)


def check_threshold_sentences(summary):
    """What the paragraph on the thresholds and the conclusion say in words; anything else on the grid stops the build."""
    share, stop = summary["dom.share"], summary["stop"]
    used = ["repeated " + m for m in ("hha", "hha-stop", "occurrence")]
    for holds, what in (
            (summary["dom.share.used"] == share["0.2"], "the share in use is the one at 0.20"),
            (share["0.3"] < 0.90 <= share["0.2"] <= share["0.25"], "only 0.30 lowers the smallest share, below 90%"),
            (stop["c_ratio_one_pattern"] == {"rho_high=0.3": ["distinct sbsh-r1: same -> no conclusion",
                                                             "distinct sbsh-rmax: same -> no conclusion"]},
             "with one pattern only the two SBSH variants change, at 0.30"),
            (sorted(summary["superiority.used"]) == used, "the methods supported at the values in use"),
            (stop["b_superiority_list"] == {"delta_L=0.01": {"gained": ["repeated dbsh"], "lost": []},
                                            "delta_L=0.03": {"gained": [], "lost": used}},
             "the margin 0.01 adds DBSH, 0.03 leaves no method, and no group threshold changes the list")):
        if not holds:
            raise Missing("threshold sensitivity: not true any more: " + what)


def put_dominance(nums, by_size, by_dataset, src):
    """The dominance of CUT-HIDE on the main group per size, with the masks saved, and per dataset, as registered
    before counting. Both splits must add up to the counts of table h2, method by method."""
    by_size = [r for r in by_size if r["group"] == "main"]
    whole = {(r["scope"], r["method"]): (r["instances"], r["same_lt"] + r["more_lt"] + r["more_eq"])
             for r in nums.tables["h2"]["rows"]}
    for name, rows in (("size", by_size), ("dataset", by_dataset)):
        got = defaultdict(lambda: [0, 0])
        for r in rows:
            if r["excluded"]:
                raise Missing("dominance by %s: %s has excluded instances" % (name, r))
            got[r["scope"], r["method"]][0] += r["instances"]
            got[r["scope"], r["method"]][1] += r["dominates"]
        if {k: tuple(v) for k, v in got.items()} != whole:
            raise Missing("dominance by %s does not add up to table h2: %s against %s" % (name, dict(got), whole))
        nums.table("dominance_%s" % name, ["scope", name, "method"],
                   [{k: v for k, v in r.items() if k not in ("group", "excluded")} for r in rows], src)


def put_leave_one_out(nums, rows, src):
    """The text: superiority is supported against HHA, OCC and HHA-stop, on the instances counted here; without bpi2012
    against no method; without any other dataset still against these three."""
    named, rejected = {"hha", "occurrence", "hha-stop"}, "H0 rejected"
    full = {r["method"]: r for r in rows if r["left_out"] == "(none)"}
    if set(full) != set(BASELINES + RIVALS) or {m for m, r in full.items() if r["verdict"] == rejected} != named:
        raise Missing("leave one out: on all datasets superiority is supported against %s"
                      % sorted(m for m, r in full.items() if r["verdict"] == rejected))
    out = {}
    for r in rows:
        out.setdefault(r["left_out"], {})[r["method"]] = r
    if len(out) < 3 or any(set(v) != set(full) for v in out.values()):
        raise Missing("leave one out: methods missing for some dataset")
    if any(r["verdict"] == rejected for r in out["bpi2012"].values()):
        raise Missing("leave one out: without bpi2012 superiority is still supported against some method")
    for name, v in out.items():
        if name != "bpi2012" and any(v[m]["verdict"] != rejected for m in named):
            raise Missing("leave one out: without %s a verdict against HHA, OCC or HHA-stop is lost" % name)
    for family, m in (("h2r", "hha"), ("h4r", "occurrence"), ("h4r", "hha-stop")):
        nums.put("%s.same.%s" % (family, m), int(full[m]["n"]), src)
    nums.put("lodo.bpi2012.p.min", min(float(r["p_holm"]) for r in out["bpi2012"].values()), src)


def put_scale(nums, scale, src):
    """The points the text names, for the full CUT-HIDE; it is slower than SBSH-max with 50 patterns and faster at the base."""
    ours, rival, mine = "cut-hide-rw-ls", "sbsh-rmax", "mine-frequent"
    if any(v is None for point in scale.values() for v in point.values()):
        raise Missing("generated data: a method did not finish at some point; the text reports none")
    try:
        points = {("n_small", "ours"): scale["N", "1000"][ours], ("n_large", "ours"): scale["N", "100000"][ours],
                  ("n_large", "mining"): scale["N", "100000"][mine], ("s_one", "ours"): scale["size", "1"][ours],
                  ("s_most", "ours"): scale["size", "50"][ours], ("s_most", "sbsh"): scale["size", "50"][rival]}
        if not (points["s_most", "ours"] > points["s_most", "sbsh"] and scale["N", "100000"][ours] < scale["N", "100000"][rival]):
            raise Missing("generated data: CUT-HIDE against SBSH-max is not as the text says")
    except KeyError as e:
        raise Missing("generated data: no point %s" % e)
    for (where, what), ms in points.items():
        nums.put("time.scale.%s.%s_ms" % (where, what), ms, src)


def exposure_numbers(nums, machine):
    """Group 1 (preregistration sections 24.1, 24.2 and 29) from tools/exposure.py."""
    sys.path.insert(0, str(TOOLS))
    import exposure
    try:
        data = exposure.run(ROOT, machine)
    except exposure.Broken as e:
        raise Missing("exposure: %s" % e)
    put_exposure(nums, data, "exposure.py --machine=%s" % machine)
    put_per_user(nums, per_user_rows(), "EXPOSESEQ file of the development machine")
    # The number of users of the check-ins, one sequence each, as the timed runs on the same file print it.
    shapes = {r["shape"] for p in files(TIMED, "SC6STEPS", machine) if dataset_name(options_of(p)["dataset"]) == "foursquare_nyc"
              for r in rows_of(p)}
    nums.put("expose.items.sequences", int(one(r"^(\d+) sequences, \d+ events$", one_value(shapes), "shape of the check-ins")),
             "shape in the SC6STEPS files of foursquare_nyc")


def put_exposure(nums, data, src):
    """Tables, keys and the relations the text states: with one pattern the published methods leave the same patterns
    exposed; with several, HHA leaves the fewest; the exposed supports are mostly below 2 sigma; CUT-HIDE leaves the
    patterns of the check-in scenario hidden."""
    for name in ("compared", "own count"):
        nums.put("expose.checks.%s" % name.replace(" ", "_"), data["checks"][name], src)
    main = {(r["scope"], r["size"], r["method"]): r for r in data["published"] if r["part"] == "main"}
    methods = sorted({m for _, _, m in main})
    others = [m for m in methods if m != "hha-original"]
    if len(methods) != 4 or len(others) != 3:
        raise Missing("exposure: published methods %s" % methods)
    if any(r["excluded"] for r in data["published"]):
        raise Missing("exposure: excluded rows; the text states none")
    for scope in ("distinct", "repeated"):
        one_set = [main[scope, "1", m] for m in methods]
        for field in ("patterns", "exposed", "reached", "reached_exposed"):
            if len({r[field] for r in one_set}) != 1:
                raise Missing("exposure, one pattern, %s: the methods differ in %s; the text gives one number" % (scope, field))
            nums.put("expose.%s.s1.%s" % (scope, field), one_set[0][field], src)
        for size in ("5", "10", "20"):
            if min(methods, key=lambda m: main[scope, size, m]["exposed"]) != "hha-original":
                raise Missing("exposure, %s, |S| = %s: HHA does not leave the fewest patterns exposed" % (scope, size))
    for who, keys in (("hha", ["hha-original"]), ("rest", others)):
        rows = [main[s, z, m] for s in ("distinct", "repeated") for z in ("5", "10", "20") for m in keys]
        for field in ("share", "reached_share"):
            nums.put("expose.several.%s.%s.min" % (who, field), min(r[field] for r in rows), src)
            nums.put("expose.several.%s.%s.max" % (who, field), max(r[field] for r in rows), src)
    above2 = [r["curve"]["2"] / r["share"] for r in main.values() if r["size"] != "all"]
    if max(above2) >= 0.5:
        raise Missing("exposure: at least half of the exposed patterns reach 2 sigma in some group (%.2f); the text says "
                      "most stay below" % max(above2))
    amp = [r for r in data["amplification"] if r["part"] == "main"]
    nums.put("expose.amplify.min", min(r["median"] for r in amp), src)
    nums.put("expose.amplify.max", max(r["median"] for r in amp), src)
    deleted = {(r["hide"], r["scope"], r["method"]): r for r in data["deletion"]}
    for (hide, scope, m), r in deleted.items():
        if m == "cut-hide" and r["back"] != deleted[hide, scope, OURS]["back"]:
            raise Missing("exposure after deletion: the two forms of CUT-HIDE differ (%s, %s)" % (hide, scope))
        nums.put("expose.deleted.%s.%s.%s" % (hide, scope, m), r["share"], src)
    for hide in ("declared", "2x", "4x"):
        rows = [r["share"] for (h, _, m), r in deleted.items() if h == hide and m in BASELINES]
        ours = [deleted[hide, s, OURS]["share"] for s in ("distinct", "repeated")]
        for who, v in (("ours", ours), ("base", rows)):
            nums.put("expose.deleted.%s.%s.min" % (hide, who), min(v), src)
            nums.put("expose.deleted.%s.%s.max" % (hide, who), max(v), src)
    # The check-ins: the patterns with a pharmacy or a medical center, at the smaller gap.
    items = [r for r in data["items"] if r["gap"] == "[0,1]"]
    left = Counter(r["method"] for r in items if r["after"] >= r["sigma"])
    count = Counter(r["method"] for r in items)
    if len(set(count.values())) != 1 or left[OURS] or any(r["after"] >= r["sigma"] for r in data["items"] if r["method"] == OURS):
        raise Missing("exposure, check-ins: patterns per method %s, left frequent %s" % (dict(count), dict(left)))
    nums.put("expose.items.patterns", count[OURS], src)
    nums.put("expose.items.sigma", one_value(r["sigma"] for r in items), src)
    for m in ("hha-original", OURS):
        name = "hha" if m == "hha-original" else "ours"
        mine = [r for r in items if r["method"] == m]
        nums.put("expose.items.%s.left" % name, left[m], src)
        nums.put("expose.items.%s.masks" % name, one_value(r["masks"] for r in mine), src)
        twice = [r for r in mine if r["pattern"] == "[141, 141]"]
        if len(twice) != 1 or twice[0]["seqs"] >= twice[0]["sigma"]:
            raise Missing("exposure, check-ins: two visits to a medical center: %s" % twice)
        nums.put("expose.items.twice.%s.after" % name, twice[0]["after"], src)
        nums.put("expose.items.twice.before", twice[0]["before"], src)
        nums.put("expose.items.twice.users", twice[0]["seqs"], src)
    nums.table("exposure", ["part", "scope", "size", "method"], data["published"], src)
    nums.table("exposure_amplification", ["part", "scope", "dataset"], data["amplification"], src)
    nums.table("exposure_deletion", ["hide", "scope", "method"], data["deletion"], src)
    nums.table("exposure_items", ["gap", "method", "pattern"], data["items"], src)


def one_value(values):
    found = set(values)
    if len(found) != 1:
        raise Missing("one value expected, found %s" % sorted(found))
    return found.pop()


LOT_A_PAIRS = {"cut-hide-uniform - cut-hide": "uniform_fw", "cut-hide - cut-hide-rw": "fw_aw",
               "cut-hide-rw - cut-hide-rw-ls": "aw_ls"}
TAU_LABELS = {OURS + "@tau2": "d2", OURS: "d4", OURS + "@tau8": "d8", OURS + "@tau16": "d16", OURS + "@tau64": "d64",
              OURS + "@tau1000000000": "tau1"}


def variant_name(label):
    """The key part of a lot B variant: krw3, passes25, eps025, d16, tau1, ..."""
    if label in TAU_LABELS:
        return TAU_LABELS[label]
    name = label.split("@", 1)[1]
    return name.replace(".", "")


def gap_name(gap):
    """[0,1] -> g1, [0,inf] -> ginf: a key part without brackets."""
    m = re.match(r"^\[(\d+),(\d+|inf)\]$", gap)
    if not m or m.group(1) != "0":
        raise Missing("lot F: gap %r not of the form [0,g]" % gap)
    return "g" + m.group(2)


def pairs_split(nums, data, src):
    """The split of "CUT-HIDE more" in the pairs table, checked cell by cell against that table (two loadings)."""
    h2 = {(r["scope"], r["method"]): r for r in nums.tables["h2"]["rows"]}
    rows = []
    for scope, by_method in sorted((data.get("pairs_cross") or {}).items()):
        for m, v in by_method.items():
            c = v["cross"]
            g = lambda k: c.get(k, 0)
            t = h2.get((scope, m))
            if t is None:
                raise Missing("pairs split: no pairs-table row for %s %s" % (scope, m))
            want = {"same_lt": g("same/fewer"), "same_eq": g("same/same"), "same_gt": g("same/more"),
                    "more_lt": g("fewer/fewer"), "more_eq": g("fewer/same"), "more_gt": g("fewer/more"),
                    "ours_more": g("more/fewer") + g("more/same") + g("more/more"), "instances": v["n"]}
            off = {k: (t[k], w) for k, w in want.items() if t[k] != w}
            if off:
                raise Missing("pairs split %s %s disagrees with the pairs table: %s" % (scope, m, off))
            rows.append({"scope": scope, "method": m, "ours_more_lt": g("more/fewer"), "ours_more_eq": g("more/same"),
                         "ours_more_gt": g("more/more")})
    if len(rows) != 2 * (len(BASELINES) + len(RIVALS)):
        raise Missing("pairs split: %d rows, expected %d" % (len(rows), 2 * (len(BASELINES) + len(RIVALS))))
    nums.table("pairs_split", ["scope", "method"], rows, src)


def reopened_lots(nums, data, src):
    """Lots A, B (with the tau grid of preregistration section 23.11), F and SC3WIDE, from the same report as lots D and E."""
    for name in ("lot_a", "lot_b", "lot_f", "lot_wide"):
        if not data.get(name):
            raise Missing("reopened_analysis: %s has no files of the measuring machine" % name)
    # Lot A: the three stage pairs per scope.
    rows = []
    for scope, v in sorted(data["lot_a"].items()):
        nums.put("lota.%s.n" % scope, v["instances"], src)
        nums.put("lota.%s.excluded" % scope, v["excluded"], src)
        if sorted(v["pairs"]) != sorted(LOT_A_PAIRS):
            raise Missing("lot A %s: pairs %s" % (scope, sorted(v["pairs"])))
        for pair, r in v["pairs"].items():
            k = "lota.%s.%s" % (scope, LOT_A_PAIRS[pair])
            for field in ("pos", "zero", "neg"):
                nums.put("%s.%s" % (k, field), r[field], src)
            nums.put(k + ".p_holm", r["p_holm"], src)
            rows.append(dict(r, scope=scope, pair=LOT_A_PAIRS[pair]))
        for m, x in v["sup_dist"].items():
            nums.put("lota.%s.supdist.%s" % (scope, m), x, src)
    nums.table("lota", ["scope", "pair"], rows, src)
    # Lot B: every variant per scope, and the tau grid.
    rows = []
    for r in data["lot_b"]:
        k = "lotb.%s.%s" % (r["scope"], variant_name(r["variant"]))
        for field in ("n", "lost_more", "lost_fewer", "masks_differ", "lost_total", "lost_total_default"):
            nums.put("%s.%s" % (k, field), r[field], src)
        nums.put(k + ".median", r["median"], src)
        if r["outside_lot_a"] or r["lot_a_absent"]:
            raise Missing("lot B %s: not the lot A instances (%d outside, %d absent)" % (k, r["outside_lot_a"],
                                                                                          r["lot_a_absent"]))
        rows.append(dict(r, key=variant_name(r["variant"])))
    for scope in ("distinct", "repeated"):
        rs = [r for r in rows if r["scope"] == scope]
        nums.put("lotb.%s.masks_differ.max" % scope, max(r["masks_differ"] for r in rs), src)
        defaults = {r["lost_total_default"] for r in rs}
        if len(defaults) != 1:
            raise Missing("lot B %s: the variants are summed over different instances (%s)" % (scope, sorted(defaults)))
        nums.put("lotb.%s.d4.lost_total" % scope, defaults.pop(), src)
    nums.table("lotb", ["scope", "key"], rows, src)
    # Lot F: the share of sensitive patterns back at or above sigma, per method, scope, gap and wider constraint.
    rows = []
    for r in data["lot_f"]:
        k = "lotf.%s.%s.%s.%s" % (r["method"], r["scope"], gap_name(r["gap"]), gap_name(r["constraint"]))
        nums.put(k + ".share", r["share"], src)
        nums.put(k + ".patterns", r["patterns"], src)
        rows.append(r)
    nums.table("lotf", ["method", "scope", "gap", "constraint"], rows, src)
    # SC3WIDE: |R| over that of SC3, the change of Lost_rel, and CUT-HIDE against each baseline.
    rows = []
    for r in data["lot_wide"]:
        k = "wide.%s.%s.%s" % (r["scope"], r["constraint"], r["method"])
        nums.put(k + ".n", r["n"], src)
        nums.put(k + ".ratio.median", r["ratio_median"], src)
        nums.put(k + ".lost_rel.median", r["lost_rel_median"], src)
        nums.put(k + ".lost_rel_change.median", r["lost_rel_change_median"], src)
        flat = dict(r)
        if "cross" in r:
            c = r["cross"]
            nums.put(k + ".ours_fewer_masks", sum(v for x, v in c.items() if x.startswith("fewer/")), src)
            nums.put(k + ".ours_more_masks", sum(v for x, v in c.items() if x.startswith("more/")), src)
            nums.put(k + ".ours_fewer_lost", sum(v for x, v in c.items() if x.endswith("/fewer")), src)
            nums.put(k + ".ours_more_lost", sum(v for x, v in c.items() if x.endswith("/more")), src)
            del flat["cross"]
            flat.update({"cross_" + x.replace("/", "_"): c.get(x, 0) for x in
                         ("fewer/fewer", "fewer/same", "fewer/more", "same/fewer", "same/same", "same/more",
                          "more/fewer", "more/same", "more/more")})
        rows.append(flat)
    if any(r.get("cross_more_fewer", 0) + r.get("cross_more_same", 0) + r.get("cross_more_more", 0) for r in rows):
        raise Missing("SC3WIDE: CUT-HIDE uses more masks than a baseline on some instance, while it is at |R|*")
    nums.table("wide", ["scope", "constraint", "method"], rows, src)
    # Lot D on BIKE (lot C): the non-inferiority test without the equal-mask filter, repeated-item scope.
    rows = []
    by_method = data.get("lot_c_d") or {}
    if sorted(by_method) != sorted(BASELINES):
        raise Missing("lot D on BIKE: baselines %s" % sorted(by_method))
    for m, v in by_method.items():
        c = v["cross"]
        k = "lotc.noninf.%s" % m
        for f in ("n", "median", "p_holm", "verdict"):
            nums.put("%s.%s" % (k, f), v[f], src)
        nums.put(k + ".ours_more_lost", sum(x for y, x in c.items() if y.endswith("/more")), src)
        rows.append({"method": m, "n": v["n"], "median": v["median"], "p_holm": v["p_holm"], "verdict": v["verdict"],
                     **{"cross_" + y.replace("/", "_"): c.get(y, 0) for y in
                        ("fewer/fewer", "fewer/same", "fewer/more", "same/fewer", "same/same", "same/more",
                         "more/fewer", "more/same", "more/more")}})
    nums.table("lotc_noninf", ["method"], rows, src)


# ---------------------------------------------------------------- SC1, SC2, datasets

def sc1(nums, machine):
    paths = files(INV, "SC1", machine)
    if len(paths) != 1:
        raise Missing("SC1 files of %s: %d, expected 1" % (machine, len(paths)))
    seen, checks, instances = set(), 0, 0
    src = "SC1 file %s" % Path(paths[0]).name
    for r in rows_of(paths[0]):
        if r["check"] in seen:
            continue                                # the file repeats the second half of its rows
        seen.add(r["check"])
        if r["kind"] == "check":
            if int(r["mismatches"]) != 0:
                raise Missing("SC1 check %r has %s mismatches" % (r["check"], r["mismatches"]))
            checks += 1
            instances += int(r["instances"])
        elif r["kind"] == "observation" and "deletion raised" in r["check"]:
            nums.put("sc1.ghost.n", int(r["mismatches"]), src)
            nums.put("sc1.ghost.of", int(r["instances"]), src)
    sc1_named(seen)
    nums.put("sc1.n_checks", checks, src)
    nums.put("sc1.n_instances", instances, src)


# The SC1 sentence names these checks; each must be in the file (a renamed or dropped check would leave the text unsupported).
SC1_NAMED = ("P5a masking never raises sup_NO", "incremental update equals rebuild", "F_sigma pruning equals enumeration",
             "L0 flow equals brute force")


def sc1_named(seen):
    absent = [c for c in SC1_NAMED if c not in seen]
    if absent:
        raise Missing("SC1: the checks %s named by the text are not in the file" % absent)


def sc2(nums):
    for scope, name in (("distinct", "configuration_groups.tsv"), ("repeated", "configuration_groups_repeated.tsv")):
        path = ROOT / "config" / name
        rows = rows_tsv(path)
        groups = Counter(r["group"] for r in rows)
        src = "config/%s" % name
        nums.put("sc2.n_config.%s" % scope, len(rows), src)
        for g in ("main", "intermediate", "degenerate"):
            nums.put("sc2.%s.%s" % (g, scope), groups.get(g, 0), src)


def rows_tsv(path):
    with open(path, encoding="utf-8") as f:
        lines = [l for l in f if not l.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def datasets_table(nums):
    groups = defaultdict(lambda: {"distinct": Counter(), "repeated": Counter(), "configs": set(), "role": set()})
    # The main study, and lot C (preregistration section 23.3): BIKE, a dataset used for the replication only.
    for role, scope, name in (("main", "distinct", "configuration_groups.tsv"),
                              ("main", "repeated", "configuration_groups_repeated.tsv"),
                              ("replication", "distinct", "configuration_groups_rep.tsv"),
                              ("replication", "repeated", "configuration_groups_rep_repeated.tsv")):
        for r in rows_tsv(ROOT / "config" / name):
            groups[r["dataset"]][scope][r["group"]] += 1
            groups[r["dataset"]]["configs"].add((r["gap"], r["sigma"]))
            groups[r["dataset"]]["role"].add(role)
    both = [d for d, g in groups.items() if len(g["role"]) != 1]
    if both:
        raise Missing("datasets in both the main study and the replication: %s" % both)
    rows = []
    for name in sorted(groups):
        path = ROOT / "datasets" / ("%s.txt" % name)
        if not path.exists():
            raise Missing("dataset file %s is missing (fetch it with tools/fetch_datasets.py)" % path)
        seqs, events, items = 0, 0, set()
        with open(path, encoding="utf-8") as f:
            for line in f:
                toks = [t for t in line.split() if t not in ("-1", "-2")]
                if not toks or line.startswith(("#", "@")):
                    continue
                seqs += 1
                events += len(toks)
                items.update(toks)
        g = groups[name]
        rows.append({"dataset": name, "sequences": seqs, "mean_length": events / seqs, "items": len(items),
                     "gaps": sorted({c[0] for c in g["configs"]}), "sigmas": sorted({int(c[1]) for c in g["configs"]}),
                     "distinct": dict(g["distinct"]), "repeated": dict(g["repeated"]),
                     "role": next(iter(g["role"])), "file_sha256": sha12(path)})
    nums.table("datasets", ["dataset"], rows, "datasets/*.txt and the two locked group tables")


# ---------------------------------------------------------------- timing and platform

def put_unmined(nums, block, src):
    """Generation 14: CUT-HIDE without F_sigma(D) against HHA and DBSH, which read the same input, with the symbols kept
    and with the events deleted. The relations the text states: slower than both in every group when the symbols stay."""
    import timing_table as tt
    if block is None or sorted(block["groups"]) != [(s, z) for s in ("distinct", "repeated") for z in (1, 5, 10)]:
        raise Missing("timing without F_sigma(D): groups %s" % (sorted(block["groups"]) if block else None))
    nums.put("time.unmined.n_cells", block["cells"], src)
    groups, gone = block["groups"], "cut-hide-uniform-deleting"
    for label, sizes in (("s1", (1,)), ("several", (5, 10))):
        here = [groups[s, z] for s in ("distinct", "repeated") for z in sizes]
        for m in ("hha", "dbsh"):
            values = [g["ratio"][m] for g in here]
            if min(values) <= 1:
                raise Missing("timing without F_sigma(D): not slower than %s in some group: %s" % (m, values))
            nums.put("time.unmined.%s.%s.min" % (label, m), min(values), src)
            nums.put("time.unmined.%s.%s.max" % (label, m), max(values), src)
    for label, size in (("s1", 1), ("s5", 5)):
        here = [groups[s, size]["paired"] for s in ("distinct", "repeated")]
        for m in ("hha", "dbsh"):
            values = [g[gone, m + "-deleting"]["ratio"] for g in here]
            nums.put("time.deleting.%s.%s.min" % (label, m), min(values), src)
            nums.put("time.deleting.%s.%s.max" % (label, m), max(values), src)
        values = [g[gone, tt.UNMINED]["ratio"] for g in here]
        nums.put("time.deleting.%s.keeping.min" % label, min(values), src)
        nums.put("time.deleting.%s.keeping.max" % label, max(values), src)
    nums.put("time.unmined.longest_ms", max(g["methods"][m]["ms_max"] for g in groups.values() for m in (tt.UNMINED, gone)
                                            if m in g["methods"]), src)
    nums.table("timing_unmined", ["scope", "size", "method"],
               [{"scope": s, "size": z, "method": m, "n": g["methods"][m]["n"], "median_ms": g["methods"][m]["ms"]}
                for (s, z), g in sorted(groups.items()) for m in tt.METHODS if m in g["methods"]], src)


def timing(nums, machine):
    """The running times of batch g10-steps. Block main gives the timing table; the steps are those of CUT-HIDE."""
    import timing_table as tt
    src = "timing_table.py --machine=%s" % machine
    try:
        data = tt.compute(ROOT, machine, RULE[0])
    except tt.Broken as e:
        raise Missing("timing_table: %s" % e)
    main = data["blocks"]["main"]
    if sorted(main["groups"]) != [(s, z) for s in ("distinct", "repeated") for z in (1, 10)]:
        raise Missing("timing_table: blocks %s" % sorted(main["groups"]))
    repeats = set(data["info"]["repeats"])
    if len(repeats) != 1:
        raise Missing("timing_table: the number of timed runs varies: %s" % sorted(repeats))
    nums.put("time.n_cells", main["cells"], src)
    nums.put("time.n_joined", data["info"]["joined"], src)
    nums.put("time.repetitions", repeats.pop(), src)
    nums.put("time.cv.median", main["cv_median"], src)
    rows, step_rows = [], []
    for (scope, size), g in sorted(main["groups"].items()):
        for m in tt.METHODS:
            if m in g["methods"]:
                v = g["methods"][m]
                rows.append({"scope": scope, "size": size, "method": m, "reads_frequent": m in tt.READS, "n": v["n"],
                             "median_ms": v["ms"], "max_ms": v["ms_max"], "heap_sampled_mb": v["heap_low"]})
        # The time of CUT-HIDE on a set plus the median mining time of its cell, then the median over the sets.
        rows.append({"scope": scope, "size": size, "method": "ours with mining", "reads_frequent": True,
                     "n": g["methods"][OURS]["n"], "median_ms": g["methods"][OURS]["ms_mined"]})
        rows.append({"scope": scope, "size": size, "method": "mine F_sigma", "reads_frequent": False, "n": g["cells"],
                     "median_ms": g["mine_ms"]})
        for step, v in sorted(g["steps"].items(), key=lambda e: -e[1]["share"]):
            step_rows.append({"scope": scope, "size": size, "step": step, "share": v["share"], "median_ms": v["ms"]})
    nums.table("timing", ["scope", "size", "method"], rows, src)
    nums.table("timing_steps", ["scope", "size", "step"], step_rows, src)
    at = {(r["scope"], r["size"], r["method"]): r for r in rows}
    blocks = sorted(main["groups"])
    # CUT-HIDE over each other method, in two readings: the methods alone, and with the mining time of the cell added to
    # each side that reads F_sigma(D). Both are the median over the sets of the ratio on one set (timing_table).
    for reading, field in (("ratio", "ratio"), ("mined", "ratio_mined")):
        for label, methods in (("hha", ("hha",)), ("dbsh", ("dbsh",)), ("sbsh", ("sbsh-r1", "sbsh-rmax"))):
            values = [main["groups"][b][field][m] for b in blocks for m in methods]
            nums.put("time.%s.ours_%s.min" % (reading, label), min(values), src)
            nums.put("time.%s.ours_%s.max" % (reading, label), max(values), src)
        for m in ("hha", "dbsh"):
            if min(main["groups"][b][field][m] for b in blocks) <= 1:
                raise Missing("timing: CUT-HIDE is not slower than %s in some block; the text says it is" % m)
    if any(main["groups"][b]["ratio_mined"][m] <= main["groups"][b]["ratio"][m] for b in blocks for m in ("hha", "dbsh")):
        raise Missing("timing: adding the mining time does not raise a ratio against HHA or DBSH")
    # HIDE-SEQ with r = 1: the same two readings against the methods of Zhao et al., SSPH with one pattern only.
    one_seq = [(data["blocks"][b]["groups"][s, z], key) for b, z, key in (("seq1", 1, OURS), ("seq5", 5, "cut-hide"))
               for s in ("distinct", "repeated")]
    for reading, field in (("ratio", "ratio"), ("mined", "ratio_mined")):
        for m in ("fph", "dbph", "ssph"):
            values = [g[field][m] for g, _ in one_seq if m in g["methods"]]
            # Without the mining time SSPH is close to CUT-HIDE, on either side of it; the text gives the two ends and no order.
            if len(values) != (2 if m == "ssph" else 4) or (min(values) <= 1 and (m, reading) != ("ssph", "ratio")):
                raise Missing("timing, HIDE-SEQ with r = 1: %s of CUT-HIDE to %s is %s; the text says longer in each group"
                              % (reading, m, values))
            nums.put("time.%s.seqone_%s.min" % (reading, m), min(values), src)
            nums.put("time.%s.seqone_%s.max" % (reading, m), max(values), src)
    put_unmined(nums, data["blocks"].get("unmined"), src)
    # The two fastest earlier methods of the abstract are HHA and DBSH: no other method has a lower median in any block.
    fast = ("hha", "dbsh")
    if any(max(at[b + (m,)]["median_ms"] for m in fast) >= min(at[b + (m,)]["median_ms"] for m in ("sbsh-r1", "sbsh-rmax"))
           for b in blocks):
        raise Missing("timing: HHA and DBSH are not the two fastest earlier methods in some block")
    for end, f in (("min", min), ("max", max)):
        nums.put("time.ratio.ours_fast.%s" % end, f(main["groups"][b]["ratio"][m] for b in blocks for m in fast), src)
        nums.put("time.mined.ours_fast.%s" % end, f(main["groups"][b]["ratio_mined"][m] for b in blocks for m in fast), src)
    # The text names the two datasets at the ends of the ratio to HHA with one repeated-item pattern and mining.
    each = main["groups"]["repeated", 1]["mined_hha_dataset"]
    ends = (min(each, key=each.get), max(each, key=each.get))
    if ends != ("dna_mt745584", "bible"):
        raise Missing("timing: the ratio to HHA per dataset is smallest and largest on %s and %s" % ends)
    nums.put("time.ds.hha.min", each[ends[0]], src)
    nums.put("time.ds.hha.max", each[ends[1]], src)
    margin = min(at[(s, z, "mine F_sigma")]["median_ms"] / at[(s, z, OURS)]["median_ms"] for (s, z) in blocks)
    if margin <= 1:
        raise Missing("timing: the median mining time is not longer than the median time of CUT-HIDE in some block")
    nums.put("time.mine_over_ours.min", margin, src)
    nums.put("time.ours.longest_ms", max(at[(s, z, OURS)]["max_ms"] for (s, z) in blocks), src)
    # Steps: for one pattern the four steps the text names; for several patterns the greedy selection alone.
    share = {(r["scope"], r["size"], r["step"]): r["share"] for r in step_rows}
    named = ("allocate", "exact-curve", "lost-evaluation", "index")
    four = []
    for scope in ("distinct", "repeated"):
        top = [r["step"] for r in step_rows if (r["scope"], r["size"]) == (scope, 1)][:4]
        if set(top) != set(named):
            raise Missing("timing: the four longest steps of CUT-HIDE (%s, one pattern) are %s" % (scope, top))
        four.append(sum(share[(scope, 1, s)] for s in named))
        for s in named:
            nums.put("time.step.%s.%s" % (scope, s), share[(scope, 1, s)], src)
    nums.put("time.step.four.min", min(four), src)
    nums.put("time.step.greedy.min", min(share[(s, 10, "multi-pattern-greedy")] for s in ("distinct", "repeated")), src)


MACHINE_KEYS = ("cpu", "logical_processors", "ram_bytes", "os", "java_vendor", "java_runtime_version", "hostname")


def locks(machine):
    """The environment lock of every generation of this machine, oldest first."""
    first = sorted(INV.glob("campaign_%s/ENV_LOCK.json" % machine))
    later = sorted(INV.glob("campaign_%s_g*/ENV_LOCK.json" % machine),
                   key=lambda p: int(re.search(r"_g(\d+)$", p.parent.name).group(1)))
    return first + later


def one_platform(read, machine):
    """The newest of the locks, once every lock agrees on the machine it describes.

    The paper states one measuring environment. Each generation locks its own copy, so a key that
    differs between two generations means the environment moved under the campaign and the sentence
    would describe only part of the numbers.
    """
    if not read:
        raise Missing("no environment lock of %s" % machine)
    for k in MACHINE_KEYS:
        seen = {d.get(k) for _, d in read}
        if len(seen) != 1:
            raise Missing("the %d environment locks of %s disagree on %s: %s; the paper states one platform"
                          % (len(read), machine, k, sorted(map(str, seen))))
    return read[-1]


def platform(nums, machine):
    read = [(p, json.loads(p.read_text(encoding="utf-8"))) for p in locks(machine)]
    path, lock = one_platform(read, machine)
    src = path.relative_to(ROOT).as_posix()
    nums.put("platform.n_locks", len(read), "%s/campaign_%s*/ENV_LOCK.json" % (INV.name, machine))
    nums.put("platform.lock", "%s/%s" % (path.parent.name, path.name), src)
    for k in MACHINE_KEYS:
        nums.put("platform.%s" % k, lock[k], src)
    heaps = Counter()
    for tree, scenario in ((TIMED, "SC6STEPS"), (INV, "SC3")):
        for path in files(tree, scenario, machine):
            # The Pareto-front batch (methods=none) runs apart, without a time limit and with its own heap.
            kind = "SC3PARETO" if scenario == "SC3" and options_of(path).get("methods") == "none" else scenario
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if line.startswith("# heap_max_bytes "):
                        heaps[(kind, int(line.split()[2]))] += 1
                        break
    timed = {h for (s, h) in heaps if s == "SC6STEPS"}
    if len(timed) != 1:
        raise Missing("SC6STEPS files run with %d heap sizes: %s" % (len(timed), heaps))
    nums.put("platform.heap_bytes.time", timed.pop(), "heap_max_bytes of the SC6STEPS files")
    # The Pareto fronts exist under the earlier rule only (see build); their heap is read with them.
    kinds = [("SC3", "platform.heap_bytes.sc3")]
    if RULE[0] == "subsequence":
        kinds.append(("SC3PARETO", "platform.heap_bytes.pareto"))
    elif any(s == "SC3PARETO" for (s, h) in heaps):
        raise Missing("Pareto-front files under closure rule %s: %s; the fronts are read under the earlier rule only"
                      % (RULE[0], heaps))
    for kind, key in kinds:
        sizes = {h for (s, h) in heaps if s == kind}
        if len(sizes) != 1:
            raise Missing("%s files run with %d heap sizes: %s; the text states one" % (kind, len(sizes), heaps))
        nums.put(key, sizes.pop(), "heap_max_bytes of the %s files" % kind)


# ---------------------------------------------------------------- main

TIMING_PREFIXES = ("time.", "platform.", "oom.")
TIMING_TABLES = ("timing", "timing_steps", "timing_unmined")


def build(machine, small_machine):
    nums = Numbers()
    # Without files of the rule asked for, every later step would fail on a symptom; say the cause first.
    for scenario, who in (("SC3", machine), ("SC3LOST", small_machine), ("SC3CERT", machine), ("SC3OPT", machine),
                          ) + ((("SC4", machine), ("SC4LOST", small_machine)) if RULE[0] == "necessary" else ()):
        if not files(INV, scenario, who):
            every = [q for q in glob.glob(str(INV / ("%s_*.csv" % scenario))) if machine_of(q) == who]
            raise Missing("no %s file of %s under closure rule %s (rules found: %s)%s" % (
                scenario, who, RULE[0], closure_rule.keep(every, RULE[0])[1] or "none",
                "; the files of the corrected rule come from generation 3 of the campaign" if RULE[0] == "necessary" else ""))
    for step in [lambda: sc1(nums, machine), lambda: sc2(nums), lambda: datasets_table(nums),
                 lambda: sc3_rows(nums, machine), lambda: analysis(nums, machine), lambda: levels(nums, machine),
                 lambda: sensitivity(nums, machine),
                 lambda: lower_bounds(nums, machine),
                 lambda: reduced_optimum(nums, machine),
                 # The fronts exist under the earlier rule only, and the manuscript quotes none of their numbers.
                 lambda: pareto(nums, machine) if RULE[0] == "subsequence" else None,
                 lambda: lost_optimum(nums, small_machine), lambda: certified(nums, machine, small_machine),
                 lambda: timing(nums, machine), lambda: platform(nums, machine),
                 # HIDE-SEQ and g- > 0 were run under the corrected rule only (preregistration 22).
                 ] + ([lambda: seq_lost(nums, small_machine), lambda: seq_three_same(nums, small_machine), lambda: sc1gap(nums, machine),
                       lambda: hha_diagnostic(nums),
                       lambda: sc4_rows(nums, machine)] + [
                     (lambda m=m: analysis_mode(nums, machine, *m)) for m in NEW_MODES] +
                    [lambda: reopened(nums, machine), lambda: lot_c(nums, machine),
                     lambda: leave_one_out(nums, machine),
                     lambda: threshold_numbers(nums, machine),
                     lambda: exposure_numbers(nums, machine), lambda: no_mining_numbers(nums),
                     lambda: seq_one_numbers(nums, machine), lambda: deletion_numbers(nums),
                     lambda: revision_numbers(nums, machine),
                     lambda: put_sepsis(nums, sepsis_case(machine), "SC3 files of %s, results-invariant/sepsis-case-20261231" % machine),
                     lambda: put_refined_rivals(nums, refined_rivals(machine),
                                                "SC3 files of %s; the refined rivals of the development machine" % machine),
                     lambda: put_alone(nums, alone(machine), "results/alone, SC6STEPS files of %s" % machine)] if RULE[0] == "necessary" else []):
        step()
    # The same quantity read from two tools must agree.
    for scope, key in (("distinct", "h2.n"), ("repeated", "h2r.n")):
        if nums.values["levels.n.%s" % scope]["value"] != nums.values[key]["value"]:
            raise Missing("levels_table %s: %d instances, the pairs table %d" % (
                scope, nums.values["levels.n.%s" % scope]["value"], nums.values[key]["value"]))
    if RULE[0] == "necessary" and nums.values["sc4.nomask_rows"]["value"] != \
            nums.values["h5.nomask.distinct"]["value"] + nums.values["h5.nomask.repeated"]["value"]:
        raise Missing("SC4: %d no-mask rows read here, the analysis counts %d + %d" % (
            nums.values["sc4.nomask_rows"]["value"], nums.values["h5.nomask.distinct"]["value"],
            nums.values["h5.nomask.repeated"]["value"]))
    if RULE[0] == "necessary":
        sentence_checks(nums)
    a, b = nums.values["sc3.n_excluded"]["value"], sum(v["value"][0] for k, v in nums.values.items()
                                                        if k.startswith("excluded."))
    if b != 0 and a == 0:
        raise Missing("the analysis excluded %d instances while no SC3 row carries a status" % b)
    return nums


# The thresholds of H3 and the margin of H2, as locked in tools/preregistered_analysis.py (read, not copied).
def locked_constants():
    sys.path.insert(0, str(TOOLS))
    import preregistered_analysis as pa
    return pa.LOCKED.R_ABOVE_1, pa.LOCKED.R_NEAR_1, pa.LOCKED.DELTA_L


def sentence_checks(nums):
    """Sentences of the manuscript that state a relation between numbers rather than a number.

    Each check reads values already exported and stops when the relation does not hold, so that a new
    result file cannot silently contradict the wording. Under the corrected closure rule only (HIDE-SEQ and
    g- > 0 exist under it only)."""
    v = lambda k: nums.values[k]["value"]
    tab = lambda name: nums.tables[name]["rows"]
    above, near, delta = locked_constants()
    # At equal masking count CUT-HIDE loses more patterns than a baseline on exactly one instance, against HHA
    # in the distinct-item scope of HIDE-SEQ; no such instance elsewhere (HIDE-DB with g- = 0 and g- > 0, the
    # rivals, several patterns).
    worse = [(name, r["scope"], r["method"], r["same_gt"]) for name in ("h2", "h5", "h6", "h5s5", "h6sev")
             for r in tab(name) if r["same_gt"]]
    if worse != [("h5", "distinct", "hha", 1)] or v("h5.distinct.hha.same_gt") != 1:
        raise Missing("equal masking count, CUT-HIDE losing more: %s; the text names one instance, HHA, HIDE-SEQ, "
                      "distinct-item scope" % worse)
    # HIDE-SEQ, one pattern: no baseline uses fewer masks than CUT-HIDE on any instance.
    if any(r["ours_more"] for r in tab("h5")):
        raise Missing("HIDE-SEQ, one pattern: a baseline uses fewer masks than CUT-HIDE; the text says none")
    # g- > 0, several distinct-item patterns: every baseline uses more masks on every instance.
    if any(r["base_more"] != r["instances"] for r in tab("h6sev") if r["scope"] == "distinct"):
        raise Missing("g- > 0, several distinct-item patterns: a baseline does not use more masks everywhere")
    # HIDE-SEQ, five patterns: no instance has equal counts in either scope (the text gives this as the reason no test
    # applies); in the repeated-item scope HHA is the only baseline that uses fewer masks than CUT-HIDE on some instance;
    # some baseline uses fewer somewhere (the limitation).
    same = max(r["same"] for r in tab("h5s5"))
    if same != 0 or v("h5s5.repeated.same.max") != 0:
        raise Missing("HIDE-SEQ, five patterns: %d equal-count instances; the text says no instance has equal counts" % same)
    fewer = sorted(r["method"] for r in tab("h5s5") if r["scope"] == "repeated" and r["ours_more"])
    if fewer != ["hha"]:
        raise Missing("HIDE-SEQ, five repeated-item patterns: baselines with fewer masks than CUT-HIDE on some instance %s; "
                      "the text names HHA only" % fewer)
    if not any(r["ours_more"] for r in tab("h5s5")):
        raise Missing("HIDE-SEQ, five patterns: no baseline uses fewer masks than CUT-HIDE; the limitation says some does")
    # The abstract names that baseline once and then times CUT-HIDE against it: it must be HHA, the key of the ratio.
    rep5 = {r["method"]: r["ours_more"] for r in tab("h5s5") if r["scope"] == "repeated"}
    if max(rep5, key=rep5.get) != "hha" or sorted(rep5.values())[-2] == rep5["hha"]:
        raise Missing("HIDE-SEQ, five repeated-item patterns: the baseline with most instances of fewer masks is not HHA "
                      "alone (%s); the abstract times CUT-HIDE against HHA as that baseline" % rep5)
    # Ratios |R|/|R|*: one distinct-item pattern is near the minimum under HIDE-DB (at most the near-1 threshold of
    # H3) and below the more-masks threshold under HIDE-SEQ and with g- > 0; in the repeated-item scope of HIDE-SEQ,
    # DBSH and both SBSH variants reach that threshold while HHA stays below it.
    # One distinct-item pattern, both problems: every baseline uses few masks beyond the minimum (all three scenarios
    # below the more-masks threshold of H3).
    few = {k: v(k) for k in ("h3.main.median.max", "h5.ratio.distinct.median.max", "h6.ratio.distinct.median.max")}
    if not max(few.values()) < above:
        raise Missing("one distinct-item pattern: median ratios %s, not all below %.2f; the abstract says few masks beyond "
                      "the minimum" % (few, above))
    if not v("h3.main.median.max") <= near:
        raise Missing("H3, one distinct-item pattern: median ratio %.4f above %.2f; the text says close to the minimum"
                      % (v("h3.main.median.max"), near))
    for key in ("h5.ratio.distinct.median.max", "h6.ratio.distinct.median.max"):
        if not v(key) < above:
            raise Missing("%s = %.4f, not below the threshold %.2f of H3" % (key, v(key), above))
    reach = {m: v("h5.ratio.repeated.%s" % m) >= above for m in BASELINES}
    if reach != {"hha": False, "dbsh": True, "sbsh-r1": True, "sbsh-rmax": True}:
        raise Missing("HIDE-SEQ, repeated-item: methods reaching %.2f: %s; the text names DBSH and both SBSH" % (above, reach))
    # Exact optimum: CUT-HIDE is optimal on more instances than every other method under HIDE-SEQ, and its share of
    # optimal instances is lowest under HIDE-SEQ in the repeated-item scope ("its least favorable setting").
    for scope in ("distinct", "repeated"):
        rs = {r["method"]: r for r in tab("seqlost") if r["scope"] == scope}
        if any(r["opt"] >= rs[OURS]["opt"] for m, r in rs.items() if m != OURS):
            raise Missing("SC4LOST %s: a method is optimal on as many instances as CUT-HIDE; the text says more" % scope)
    # The excess of CUT-HIDE in tab_lostopt is summed over at least as many instances as that of any other method.
    for scope in ("distinct", "repeated"):
        rs = {r["method"]: r for r in tab("lostopt") if r["scope"] == scope}
        if any(r["at_R"] > rs[OURS]["at_R"] for r in rs.values()):
            raise Missing("SC3LOST %s: a method is at |R|* on more instances than CUT-HIDE; the text says at least as many" % scope)
    share = {(t, s): v("%s.ours.opt.%s" % (t, s)) / v("%s.n.%s" % (t, s))
             for t in ("lostopt", "seqlost") for s in ("distinct", "repeated")}
    if min(share, key=share.get) != ("seqlost", "repeated"):
        raise Missing("the lowest share of exact optima of CUT-HIDE is %s, not HIDE-SEQ repeated-item" % (min(share, key=share.get),))
    # Medians of Lost_rel of the other methods with one sensitive pattern are of the order of the margin: at most twice.
    for scope in ("distinct", "repeated"):
        key = "levels.%s.1.rivals.lost_rel.max" % scope
        if not v(key) <= 2 * delta:
            raise Missing("%s = %.4f, above twice the margin %.2f; the text says the same order" % (key, v(key), delta))
    # Tests: across HIDE-DB (g- = 0, g- > 0) and HIDE-SEQ, the null hypothesis is rejected exactly for H2-R against
    # HHA and for H4b-R against both rivals.
    rejected = sorted((r["test"], r["method"]) for name in ("h2", "h5", "h6") for r in tab(name)
                      if r["verdict"] == "H0 rejected")
    if rejected != [("H2-R", "hha"), ("H4b-R", "hha-stop"), ("H4b-R", "occurrence")]:
        raise Missing("rejected null hypotheses %s; the text names H2-R against HHA and H4b-R against both rivals" % rejected)
    # The conclusion names these rejections "against HHA and OCC": the HHA-stop row of H4b-R must coincide with the HHA
    # row of H2-R on every column of the test except the Holm-adjusted p, which is taken within another family.
    h2r = {r["method"]: r for r in tab("h2") if r["scope"] == "repeated"}
    cols = ("same", "median_diff", "p_raw", "rank_biserial", "hl_lost", "eq_lost", "hl_supdist", "eq_supdist",
            "same_lt", "same_eq", "same_gt")
    apart = [c for c in cols if h2r["hha-stop"][c] != h2r["hha"][c]]
    if apart:
        raise Missing("H4b-R HHA-stop and H2-R HHA differ on %s; the conclusion counts them as one result" % apart)
    # Under HIDE-DB the baselines exceed the minimum count once patterns repeat items: every median ratio of the
    # repeated-item scope at or above the more-masks threshold of H3.
    if not v("h3r.main.median.min") >= above:
        raise Missing("H3, repeated-item: median ratio %.4f below %.2f; the conclusion says the baselines exceed the "
                      "minimum" % (v("h3r.main.median.min"), above))
    # ... or several patterns are hidden: at every |S| >= 2 and in both scopes, the median ratio to LB_U of every
    # baseline is above that of CUT-HIDE, whose count is itself at least the minimum.
    for scope in ("distinct", "repeated"):
        for size in sorted({r["size"] for r in tab("bound") if r["size"] > 1}):
            rs = {r["method"]: r["median"] for r in tab("bound") if r["scope"] == scope and r["size"] == size}
            low = [m for m in BASELINES if not rs[m] > rs[OURS]]
            if low:
                raise Missing("several patterns, %s |S|=%d: %s not above CUT-HIDE in median ratio to LB_U; the conclusion "
                              "says the baselines exceed the minimum" % (scope, size, low))
    # Lot E (3): at equal masks CUT-HIDE never loses more in SC3, so the rank-biserial on the raw differences is 1 in
    # every row of table h2; the text says so instead of a column.
    off = [(r["test"], r["method"], r["rb_raw"]) for r in tab("rb_raw") if r["rb_raw"] != 1.0]
    if off or any(r["same_gt"] for r in tab("h2")):
        raise Missing("raw rank-biserial not 1 in %s, or an SC3 instance where CUT-HIDE loses more at equal masks; the "
                      "text says it never does" % off)
    # Lot E (1): exactly four intervals of a verdict cross a threshold of H3 (1.05 or 1.10).
    def zone(x):
        return 2 if x >= above else (0 if x <= near else 1)
    crossing = sorted((r["test"], r["scope"], r["method"]) for r in tab("ci") if judged(r)
                      and len({zone(r["lo"]), zone(r["median"]), zone(r["hi"])}) > 1)
    wanted = [("H4a", "distinct", "occurrence"), ("H5a", "distinct", "hha-emb"), ("H5a", "distinct", "sbsh-r1"),
              ("H5a", "distinct", "sbsh-rmax")]
    if crossing != wanted:
        raise Missing("intervals crossing a threshold: %s; the text names %s" % (crossing, wanted))
    # Which threshold: the three of H5a cross the lower one (1.05) only, that of OCC the upper one (1.10) only.
    for r in tab("ci"):
        key = (r["test"], r["scope"], r["method"])
        if judged(r) and key in wanted:
            zones = {zone(r["lo"]), zone(r["hi"])}
            if zones != ({1, 2} if key[0] == "H4a" else {0, 1}):
                raise Missing("%s %s %s: the interval [%.4f, %.4f] does not cross only the %s threshold the text names"
                              % (key + (r["lo"], r["hi"], "upper" if key[0] == "H4a" else "lower")))
    # Lot E (4): with one distinct-item pattern both stopping rivals use exactly the masks of CUT-HIDE (median 1).
    ones = [v("h4a.size.distinct.%s.s1" % c) for c in ("occurrence", "hha-stop")]
    if ones != [1.0, 1.0]:
        raise Missing("H4a, one distinct-item pattern: medians %s; the text says both equal 1" % ones)
    # Lot D: the null hypothesis of non-inferiority is rejected for every baseline in both scopes, and on most instances
    # (more than half of every row) CUT-HIDE uses fewer masks and loses fewer patterns.
    kept = [(r["scope"], r["method"]) for r in tab("noninf") if r["verdict"] != "H0 rejected"]
    if kept or len(tab("noninf")) != 8:
        raise Missing("lot D: not rejected for %s (of %d rows); the text says rejected for every baseline in both scopes"
                      % (kept, len(tab("noninf"))))
    # The text says "with positive median differences" for every baseline in both scopes.
    for scope in ("distinct", "repeated"):
        if not v("noninf.%s.median.min" % scope) > 0:
            raise Missing("lot D %s: smallest median difference %s; the text says positive" % (scope, v("noninf.%s.median.min" % scope)))
    few = [(r["scope"], r["method"], r["cross_fewer_fewer"], r["n"]) for r in tab("noninf")
           if not 2 * r["cross_fewer_fewer"] > r["n"]]
    if few:
        raise Missing("lot D: fewer masks and fewer patterns on at most half of the instances in %s; the text says most" % few)
    # Lot E (2): in the distinct-item scope the median difference of every dataset with equal-count instances is below
    # delta_L, for every baseline.
    high = [(r["method"], r["dataset"], r["median_diff"]) for r in tab("per_dataset")
            if r["scope"] == "distinct" and r["n_diff"] > 0 and not r["median_diff"] < delta]
    if high or not any(r["scope"] == "distinct" and r["n_diff"] > 0 for r in tab("per_dataset")):
        raise Missing("lot E: a distinct-item dataset at or above delta_L: %s; the text says every one is below" % high)
    # Lot E (4): the ratio of OCC in the distinct-item scope grows with the size of the sensitive set.
    occ = [v("h4a.size.distinct.occurrence.s%d" % s) for s in (1, 5, 10, 20)]
    if not all(a < b for a, b in zip(occ, occ[1:])):
        raise Missing("H4a, OCC, distinct-item scope: ratios %s by size do not grow; the text says they do" % occ)
    # Lot E (2): the names of the H2-R datasets are those with equal-count instances against HHA in the per-dataset table.
    named = v("names.h2r.equal").replace(" and ", ", ").split(", ")
    shown = sorted(r["dataset"] for r in tab("per_dataset") if r["scope"] == "repeated" and r["method"] == "hha"
                   and r["n_diff"] > 0)
    if sorted(named) != shown or v("h2r.equal.datasets") != len(shown):
        raise Missing("H2-R datasets named %s, the per-dataset table shows %s" % (named, shown))
    reopened_sentence_checks(nums)
    nums.put("sentence_checks.passed", 27 + REOPENED_SENTENCE_CHECKS, "sentence_checks in paper_numbers.py")


REOPENED_SENTENCE_CHECKS = 17


def reopened_sentence_checks(nums):
    """The sentences on lots A, B, C (BIKE), F, SC3WIDE and G (r = 3), checked as relations on the exported values."""
    v = lambda k: nums.values[k]["value"]
    tab = lambda name: nums.tables[name]["rows"]
    above, near, delta = locked_constants()
    import preregistered_analysis as pa
    # (1) Lot A: all three null hypotheses rejected in both scopes.
    kept = [(r["scope"], r["pair"]) for r in tab("lota") if not r["p_holm"] < pa.LOCKED.ALPHA]
    if kept or len(tab("lota")) != 6:
        raise Missing("lot A: not rejected for %s (of %d rows); the text says all three in both scopes" % (kept, len(tab("lota"))))
    # (2) Lot A: neither adaptive weights nor local search loses more than the stage before it on any instance.
    worse = [(r["scope"], r["pair"], r["neg"]) for r in tab("lota") if r["pair"] in ("fw_aw", "aw_ls") and r["neg"]]
    if worse:
        raise Missing("lot A: a later stage loses more on some instance %s; the text says on none" % worse)
    # (3) Lot B: no change of a constant changes the number of masks.
    if any(r["masks_differ"] for r in tab("lotb")) or not tab("lotb"):
        raise Missing("lot B: a variant changes |R|; the text says none does")
    # (4) Lot B: doubling K_rw and halving or doubling the two limits of the local search leave Lost unchanged everywhere.
    same = ("krw12", "passes25", "passes100", "recv15", "recv60")
    moved = [(r["scope"], r["key"]) for r in tab("lotb") if r["key"] in same and (r["lost_more"] or r["lost_fewer"])]
    if moved or len([r for r in tab("lotb") if r["key"] in same]) != 2 * len(same):
        raise Missing("lot B: %s change Lost; the text says these five leave it unchanged on every instance" % moved)
    # (5) Lot B: over the divisor of tau the total Lost is lowest at 16 and rises again toward tau = 1 (64, then tau = 1).
    for scope in ("distinct", "repeated"):
        t = {d: v("lotb.%s.%s.lost_total" % (scope, d)) for d in ("d2", "d4", "d8", "d16", "d64", "tau1")}
        if min(t, key=t.get) != "d16" or sorted(t.values()).count(t["d16"]) != 1 or not t["d16"] < t["d64"] <= t["tau1"]:
            raise Missing("lot B %s: totals %s; the text says lowest at 16, rising toward tau = 1" % (scope, t))
    # (6) BIKE groups: the distinct-item scope degenerate everywhere; the repeated-item scope main under [0,3] only.
    dg = {(r["gap"], r["group"]) for r in rows_tsv(ROOT / "config" / "configuration_groups_rep.tsv")}
    rg = {(r["gap"], r["group"]) for r in rows_tsv(ROOT / "config" / "configuration_groups_rep_repeated.tsv")}
    if {g for _, g in dg} != {"degenerate"} or {gap for gap, g in rg if g == "main"} != {"[0,3]"}:
        raise Missing("BIKE groups %s / %s; the text says distinct degenerate, repeated main under [0,3] only" % (dg, rg))
    # (7) BIKE, degenerate group: the median ratio of every baseline equals that of HHA.
    med = {r["method"]: r["median"] for r in tab("lotc_ratio") if r["scope"] == "distinct" and r["group"] == "degenerate"
           and r["method"] in BASELINES}
    if sorted(med) != sorted(BASELINES) or len(set(med.values())) != 1:
        raise Missing("BIKE degenerate medians %s; the text gives one value for every baseline" % med)
    # (8) BIKE pairs: every baseline uses more masks on every instance, no instance has equal counts, CUT-HIDE loses more on
    # none (in the pairs table and in the non-inferiority cross table).
    bad = [r["method"] for r in tab("lotc_pairs") if r["base_more"] != r["instances"] or r["same"] or r["more_gt"]]
    bad += [r["method"] for r in tab("lotc_noninf") if r["cross_fewer_more"] + r["cross_same_more"] + r["cross_more_more"]]
    if bad or len(tab("lotc_pairs")) != 4 or len({r["instances"] for r in tab("lotc_pairs")}) != 1:
        raise Missing("BIKE pairs: %s; the text says every baseline masks more everywhere and CUT-HIDE loses more nowhere" % bad)
    # (9) BIKE: the non-inferiority null hypothesis rejected for all four baselines.
    kept = [r["method"] for r in tab("lotc_noninf") if r["verdict"] != "H0 rejected"]
    if kept or len(tab("lotc_noninf")) != 4:
        raise Missing("BIKE non-inferiority: not rejected for %s; the text says all four" % kept)
    # (10) BIKE: the medians of OCC and HHA-stop below the upper threshold of H3, so H4a-R does not hold.
    high = [r["method"] for r in tab("lotc_h4ar") if not r["median"] < above]
    if high or len(tab("lotc_h4ar")) != 2:
        raise Missing("BIKE H4a-R: %s at or above %.2f; the text says both below" % (high, above))
    # (11) Lot F: one more unit of gap brings back more distinct-item patterns hidden under [0,1] after CUT-HIDE than after
    # HHA; and after CUT-HIDE most patterns (more than half) come back after one step in every cell (the conclusion).
    if not v("lotf.%s.distinct.g1.g2.share" % OURS) > v("lotf.hha.distinct.g1.g2.share"):
        raise Missing("lot F: HHA comes back at least as often as CUT-HIDE at [0,1] -> [0,2]; the text says less")
    step = {"[0,1]": "[0,2]", "[0,3]": "[0,4]", "[0,10]": "[0,11]"}
    few = [(r["scope"], r["gap"], r["share"]) for r in tab("lotf") if r["method"] == OURS and step.get(r["gap"]) == r["constraint"]
           and not r["share"] > 0.5]
    if few or len([r for r in tab("lotf") if r["method"] == OURS and step.get(r["gap"]) == r["constraint"]]) != 6:
        raise Missing("lot F: after CUT-HIDE at most half come back after one step in %s; the conclusion says most" % few)
    # (12) Lot G, r = 3, one pattern: no null hypothesis rejected; equivalence with all four baselines for both measures.
    for scope in ("distinct", "repeated"):
        k = "h5r3.%s" % scope
        if v(k + ".rejected") or v(k + ".equivalent_lost") != 4 or v(k + ".equivalent_supdist") != 4:
            raise Missing("%s: rejected %s, equivalent %s / %s; the text says none rejected, equivalence with all four for both"
                          % (k, v(k + ".rejected"), v(k + ".equivalent_lost"), v(k + ".equivalent_supdist")))
    # (14) HIDE-SEQ, r = 1, small instances: the three rows of HHA, OCC and HHA-stop agree cell by cell in both scopes.
    seq = {(r["scope"], r["method"]): r for r in tab("seqlost")}
    for scope in ("distinct", "repeated"):
        cells = {tuple(seq[(scope, m)][c] for c in ("at_R", "opt", "excess")) for m in SEQ_SAME}
        if len(cells) != 1:
            raise Missing("HIDE-SEQ small instances %s: HHA, OCC and HHA-stop rows differ %s; the text gives one row" % (scope, cells))
    # (15) Over the instances of the pairs table, CUT-HIDE has the lowest median Lost_rel and SupDist in both scopes, with
    # one and with 5 to 20 sensitive patterns (strictly below every other method).
    for scope in ("distinct", "repeated"):
        for size in ("1", "5-20"):
            b = {r["method"]: r for r in tab("levels") if (r["scope"], r["size"]) == (scope, size)}
            for field in ("median", "sup_dist"):
                low = [m for m in b if m != OURS and not b[OURS][field] < b[m][field]]
                if low:
                    raise Missing("levels %s |S|=%s: %s of CUT-HIDE not below %s; the text says lowest" % (scope, size, field, low))
    # (13) Lot G, r = 3, five repeated-item patterns: HHA is the only baseline with fewer masks than CUT-HIDE somewhere.
    fewer = sorted(r["method"] for r in tab("h5r3s5") if r["scope"] == "repeated" and r["ours_more"])
    if fewer != ["hha"]:
        raise Missing("lot G, five repeated-item patterns: fewer masks than CUT-HIDE for %s; the text names HHA only" % fewer)
    # (17) Follow-up diagnostic: "Setting the weight to zero does not remove these instances: the greedy rule with w = 0 uses
    # more masks than CUT-HIDE on most of them". These instances are the repeated-item ones where HHA uses fewer masks, r = 2
    # and r = 3; "most" is a strict majority, and "does not remove" is a strict majority with more masks than HHA.
    for r, mode in (("2", "h5s5"), ("3", "h5r3s5")):
        n = v("diag.r%s.repeated.n" % r)
        if n != v("%s.repeated.hha.ours_more" % mode):
            raise Missing("diagnostic r = %s: %d instances, the pairs table counts %d" % (r, n, v("%s.repeated.hha.ours_more" % mode)))
        for what in ("w0_more_ours", "w0_more_hha"):
            if not 2 * v("diag.r%s.repeated.%s" % (r, what)) > n:
                raise Missing("diagnostic r = %s: %s on %d of %d; the text says most" % (r, what, v("diag.r%s.repeated.%s" % (r, what)), n))



def git(*args):
    p = subprocess.run(["git"] + list(args), cwd=ROOT, capture_output=True, text=True)
    return p.stdout.strip()


def write(nums, out_dir, machine, small_machine, argv):
    changed = git("status", "--porcelain", "--", ".", ":(exclude)results-probe").splitlines()
    meta = {"command": "python tools/paper_numbers.py " + " ".join(argv), "commit": git("rev-parse", "HEAD"),
            # results-probe/ is left out: no number is read from it, and probes stay uncommitted there.
            "tree": "MODIFIED (%d files)" % len(changed) if changed else "clean",
            "tool_sha256": sha12(__file__), "python": sys.version.split()[0], "machine": machine,
            "small_machine": small_machine, "closure": RULE[0]}
    inv = {"_meta": meta, "values": {k: v for k, v in sorted(nums.values.items()) if not k.startswith(TIMING_PREFIXES)},
           "tables": {k: v for k, v in sorted(nums.tables.items()) if k not in TIMING_TABLES}}
    tim = {"_meta": meta, "values": {k: v for k, v in sorted(nums.values.items()) if k.startswith(TIMING_PREFIXES)},
           "tables": {k: v for k, v in nums.tables.items() if k in TIMING_TABLES}}
    paths = []
    for data, sub, name in ((inv, "results-invariant", "paper_numbers.json"), (tim, "results", "paper_numbers_timing.json")):
        target = (Path(out_dir) / sub) if out_dir else (ROOT / sub)
        target.mkdir(parents=True, exist_ok=True)
        p = target / name
        p.write_text(json.dumps(data, indent=1, ensure_ascii=False, sort_keys=False) + "\n", encoding="utf-8", newline="\n")
        paths.append(p)
    return paths


def main(argv):
    if "--self-test" in argv:
        return self_test()
    opts = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    machine = opts.get("machine", "ADMIN-PC")
    rule = opts.get("closure", "necessary")
    if rule not in closure_rule.RULES:
        print("paper_numbers: --closure is one of %s" % ", ".join(closure_rule.RULES), file=sys.stderr)
        return 1
    RULE[0] = rule
    # Under the earlier rule the small instances were rerun on the development machine (log entries 57-58).
    small = opts.get("small-machine", "dev" if rule == "subsequence" else machine)
    try:
        nums = build(machine, small)
    except Missing as e:
        print("paper_numbers: %s" % e, file=sys.stderr)
        return 1
    for p in write(nums, opts.get("out-dir"), machine, small, argv):
        print("wrote %s" % p)
    print("%d values, %d tables" % (len(nums.values), len(nums.tables)))
    return 0


def self_test():
    """Each check feeds a broken input to one parser and requires it to stop."""
    failures = []

    def expect_stop(name, fn):
        try:
            fn()
        except Missing:
            return
        failures.append(name)

    n = Numbers()
    n.put("a", 1, "x")
    expect_stop("same key, two values", lambda: n.put("a", 2, "y"))
    expect_stop("pattern absent", lambda: one(r"^nothing here$", "text\n", "t"))
    expect_stop("pattern twice", lambda: one(r"^x$", "x\nx\n", "t"))
    good = ("-- hha\n   into Wilcoxon (same |R|)   10 instances\n   baseline uses more masks   5 instances  (r)\n"
            "   CUT-HIDE uses more masks   0 instances  (a)\n   excluded   0 instances\n"
            "   median difference of Lost_rel        +0.0048   (absolute: +1.0 patterns)\n"
            "   Wilcoxon-Pratt one-sided, H1 > 0.02  W = 1.0, p = 1, n = 10 (0 differences of 0)\n"
            "   rank-biserial                        -0.792\n\n"
            "  hha                     1            1   not rejected\n"
            "  hha              15 |      4      6      0 |      5      0      0 |         0     15/15\n"
            "-- lost_rel, equivalence margin +/- 0.02\n   hha            10     0.0073 [ +0.0049,  +0.0095]   equivalent\n\n"
            "-- sup_dist, equivalence margin +/- 0.01\n   hha            10     0.0009 [ +0.0005,  +0.0013]   equivalent\n")
    rows = parse_family(good, ("hha",), "T", Numbers(), "distinct")
    if rows[0]["same"] != 10 or rows[0]["no_worse_both"] != 15:
        failures.append("good family block misread: %s" % rows[0])
    expect_stop("pairs disagree with test block",
                lambda: parse_family(good.replace("      4      6      0 |", "      4      5      0 |"), ("hha",), "T", Numbers(), "d"))
    zero = ("-- hha\n   into Wilcoxon (same |R|)   2 instances\n   baseline uses more masks   5 instances  (r)\n"
            "   CUT-HIDE uses more masks   0 instances  (a)\n   excluded   0 instances\n"
            "   Wilcoxon-Pratt one-sided, H1 > 0.02  W = 0.0, p = 1, n = 2 (0 differences of 0)\n"
            "   rank-biserial (raw differences)      +nan\n\n"
            "  hha               7 |      0      2      0 |      5      0      0 |         0      7/7\n")
    if parse_pairs_only(zero, ("hha",), "T", "d")[0]["same"] != 2:
        failures.append("a family tested on all-zero differences is misread")
    expect_stop("a descriptive family with a real test",
                lambda: parse_pairs_only(zero.replace("+nan", "-0.500"), ("hha",), "T", "d"))
    expect_stop("Holm line missing", lambda: parse_family(good.replace("not rejected", "maybe"), ("hha",), "T", Numbers(), "d"))
    expect_stop("equivalence line missing",
                lambda: parse_family(good.replace("-- sup_dist", "-- other"), ("hha",), "T", Numbers(), "d"))
    head = "   method               n |       lo       q1   median       q3       hi      max beyond |   dist_r sup_dist\n"
    line = "   %-16s %5d | 0.0000 0.0000 %.4f 0.0100 0.0200 0.3000 3 | %.4f %.4f\n"
    lv = ""
    for scope in ("distinct", "repeated"):
        for size in ("1", "5-20"):
            lv += "== %s scope, |S| = %s: 10 instances\n" % (scope, size) + head
            lv += "".join(line % (m, 10, 0.001 if m == OURS else 0.01, 0.01, 0.01 if m == OURS else 0.02)
                          for m in LEVEL_METHODS)
    if len(parse_levels(lv, "t")) != 4 * len(LEVEL_METHODS):
        failures.append("good levels text misread")
    expect_stop("levels: a method missing", lambda: parse_levels(lv.replace("   hha-stop", "   other   ", 1), "t"))
    expect_stop("levels: instance count of a row differs", lambda: parse_levels(lv.replace(" hha                 10 ", " hha                 11 ", 1), "t"))
    # one_platform: every generation's lock must agree, and the newest one fills the sentence.
    same = {k: "v" for k in MACHINE_KEYS}
    pair = [(Path("campaign_X/ENV_LOCK.json"), dict(same)), (Path("campaign_X_g2/ENV_LOCK.json"), dict(same))]
    def stop_message(fn):
        try:
            fn()
        except Missing as e:
            return str(e)
        return ""
    if "no environment lock" not in stop_message(lambda: one_platform([], "X")):
        failures.append("the empty case does not name the missing lock")
    expect_stop("two locks disagree on the JDK",
                lambda: one_platform([pair[0], (pair[1][0], dict(same, java_runtime_version="other"))], "X"))
    expect_stop("two locks disagree on the machine name",
                lambda: one_platform([pair[0], (pair[1][0], dict(same, hostname="OTHER"))], "X"))
    if one_platform(pair, "X")[0].parent.name != "campaign_X_g2":
        failures.append("one_platform does not take the newest lock")
    # The readers of HIDE-SEQ and g- > 0 are tested on the real reports, each with one fault injected.
    # Each injection must change the text exactly once, or the check would test nothing.
    def inject(text, old, new, name):
        if text.count(old) < 1:
            failures.append("%s: the text to change is absent" % name)
            return text
        changed = text.replace(old, new, 1)
        if changed == text:
            failures.append("%s: the injection changed nothing" % name)
        return changed

    # Lots A, B, F, SC3WIDE and lot D on BIKE: a minimal report is read, and each planted fault stops.
    def lots(edit=None):
        b_row = {"n": 2, "lost_more": 0, "lost_fewer": 1, "masks_differ": 0, "lost_total": 3, "lost_total_default": 4,
                 "median": 0.0, "outside_lot_a": 0, "lot_a_absent": 0}
        d = {"lot_a": {sc: {"instances": 2, "excluded": 0, "sup_dist": {OURS: 0.1},
                            "pairs": {k: {"n": 2, "pos": 1, "zero": 1, "neg": 0, "p_holm": 0.01} for k in LOT_A_PAIRS}}
                       for sc in ("distinct", "repeated")},
             "lot_b": [dict(b_row, variant=v, scope=sc) for v in (OURS + "@tau16", OURS + "@krw3")
                       for sc in ("distinct", "repeated")],
             "lot_f": [{"method": OURS, "scope": "distinct", "gap": "[0,1]", "constraint": "[0,inf]", "patterns": 4,
                        "back": 4, "share": 1.0}],
             "lot_wide": [{"scope": "distinct", "constraint": "2x", "method": m, "n": 2, "ratio_median": 1.5,
                           "lost_rel_median": 0.1, "lost_rel_change_median": 0.0,
                           **({} if m == OURS else {"cross": {"fewer/fewer": 2}})} for m in (OURS, "hha")],
             "lot_c_d": {b: {"n": 2, "median": 0.01, "p_holm": 0.01, "verdict": "H0 rejected", "cross": {"fewer/fewer": 2}}
                         for b in BASELINES}}
        if edit:
            edit(d)
        n2 = Numbers()
        reopened_lots(n2, d, "t")
        return n2
    # seq_three_same on planted rows: equal rows pass, one differing Lost stops, r other than 1 stops.
    def three(edit=None):
        base = {c: "x" for c in SEQ_KEY}
        rs = [dict(base, method_key=m, mask_count="3", lost="1", status="", r="1") for m in SEQ_SAME]
        if edit:
            edit(rs)
        saved = (globals()["files"], globals()["rows_of"])
        globals()["files"], globals()["rows_of"] = (lambda tree, scenario, machine: ["planted"]), (lambda path: rs)
        try:
            n2 = Numbers()
            seq_three_same(n2, "X")
            return n2
        finally:
            globals()["files"], globals()["rows_of"] = saved
    if three().values["seqlost.three_same.n"]["value"] != 1:
        failures.append("seq_three_same misreads equal planted rows")
    expect_stop("SC4LOST: OCC loses one more pattern", lambda: three(lambda rs: rs[1].__setitem__("lost", "2")))
    expect_stop("SC4LOST: rows with r = 2", lambda: three(lambda rs: [r.__setitem__("r", "2") for r in rs]))
    # pairs_split: a split that agrees with the pairs table passes; one cell off stops.
    def split(edit=None):
        n2 = Numbers()
        n2.tables["h2"] = {"rows": [{"scope": sc, "method": m, "same_lt": 1, "same_eq": 1, "same_gt": 0, "more_lt": 2, "more_eq": 0,
                                     "more_gt": 0, "ours_more": 1, "instances": 5} for sc in ("distinct", "repeated")
                                    for m in BASELINES + RIVALS]}
        d = {"pairs_cross": {sc: {m: {"n": 5, "cross": {"same/fewer": 1, "same/same": 1, "fewer/fewer": 2, "more/more": 1}}
                                  for m in BASELINES + RIVALS} for sc in ("distinct", "repeated")}}
        if edit:
            edit(d)
        pairs_split(n2, d, "t")
        return n2
    if len(split().tables["pairs_split"]["rows"]) != 2 * len(BASELINES + RIVALS):
        failures.append("pairs_split misreads an agreeing split")
    expect_stop("pairs split: one cell off the pairs table",
                lambda: split(lambda d: d["pairs_cross"]["repeated"]["hha"]["cross"].__setitem__("more/more", 2)))
    expect_stop("SC1: a named check absent from the file", lambda: sc1_named(set(SC1_NAMED[1:])))
    try:
        sc1_named(set(SC1_NAMED))
    except Missing:
        failures.append("SC1: the named checks are refused although all are present")
    got = lots().values
    if got["lotb.distinct.d16.lost_total"]["value"] != 3 or got["lotf.%s.distinct.g1.ginf.share" % OURS]["value"] != 1.0 \
            or got["wide.distinct.2x.hha.ours_fewer_masks"]["value"] != 2 or got["lotb.repeated.d4.lost_total"]["value"] != 4:
        failures.append("the minimal report of the reopened lots is misread")
    expect_stop("lots: a lot without files", lambda: lots(lambda d: d.__setitem__("lot_wide", None)))
    expect_stop("lot B: instances outside lot A", lambda: lots(lambda d: d["lot_b"][0].__setitem__("outside_lot_a", 1)))
    expect_stop("lot B: variants summed over different instances",
                lambda: lots(lambda d: d["lot_b"][2].__setitem__("lost_total_default", 5)))
    expect_stop("lot F: a gap that is not [0,g]", lambda: lots(lambda d: d["lot_f"][0].__setitem__("gap", "[1,3]")))
    expect_stop("SC3WIDE: CUT-HIDE with more masks than a baseline",
                lambda: lots(lambda d: d["lot_wide"][1]["cross"].__setitem__("more/fewer", 1)))
    expect_stop("lot A: a stage pair missing", lambda: lots(lambda d: d["lot_a"]["distinct"]["pairs"].popitem()))
    expect_stop("lot D on BIKE: a baseline missing", lambda: lots(lambda d: d["lot_c_d"].pop("hha")))

    machine = "ADMIN-PC"
    mode = {m[0]: m for m in NEW_MODES}
    reports = {}
    try:
        for k in ("h5", "h5s5"):
            reports[k] = mode_report(machine, *mode[k][:4])[0]
    except Missing as e:
        failures.append("the reports of the new modes could not be read: %s" % e)
    if len(reports) == 2:
        def parse(k, text, tested=None):
            m = mode[k]
            parse_mode(Numbers(), text, "t", k, m[1], m[3], m[4] if tested is None else tested, m[5])
        try:
            parse("h5", reports["h5"])
            parse("h5s5", reports["h5s5"])
        except Missing as e:
            failures.append("the unchanged reports are refused: %s" % e)
        h5, s5 = reports["h5"], reports["h5s5"]
        expect_stop("|R|* check reports one mismatch",
                    lambda: parse("h5", inject(h5, "rows compared, 0 mask another", "rows compared, 1 mask another", "rstar")))
        expect_stop("a group check missing",
                    lambda: parse("h5", inject(h5, "configurations, all as locked.", "configurations, one not as locked.", "groups")))
        expect_stop("a pairs line disagrees with its block",
                    lambda: parse("h5", inject(h5, "  hha              232 |     85     31      1 |",
                                               "  hha              232 |     85     30      1 |", "pairs")))
        expect_stop("the method under test above |R|*",
                    lambda: parse("h5", inject(h5, "   cut-hide-rw-ls                       232   1.0000   1.0000",
                                               "   cut-hide-rw-ls                       232   1.0000   1.0100", "ratio")))
        expect_stop("an untestable family: pairs line disagrees with its block",
                    lambda: parse("h5s5", inject(s5, "  hha              177 |      0      0      0 |    154 ",
                                                 "  hha              177 |      0      0      0 |    153 ", "pairs s5")))
        expect_stop("a new family printing the rank-biserial on d - delta_L",
                    lambda: parse("h5", inject(h5, "rank-biserial (raw differences)", "rank-biserial                  ",
                                               "raw label")))
        expect_stop("a rank-biserial that disagrees with the pairs table",
                    lambda: parse("h5", inject(h5, "rank-biserial (raw differences)      +1.000",
                                               "rank-biserial (raw differences)      +0.900", "rb vs pairs")))
        expect_stop("a tested family read as untestable", lambda: parse("h5", h5, tested=False))
        expect_stop("an untestable family read as tested", lambda: parse("h5s5", s5, tested=True))
        expect_stop("an untestable family where one baseline was tested",
                    lambda: parse("h5s5", inject(s5, "   not enough pairs for a test\n", "\n", "untestable")))
    lot = ("== tested datasets, %s scope: 10 instances solved; skipped none\n"
           "   method              n  |R|=|R|*  Lost=OPT  sum exc  med exc   med pos  |R|>|R|* opt no worse\n"
           + "".join("   %-16s 10   10/10     %s/10        %s      0.0     0.000         0      0/0\n"
                     % (m, "9" if m == OURS else "5", "1" if m == OURS else "9")
                     for m in (OURS, "cut-hide-rw", "cut-hide") + BASELINES + RIVALS)
           + "   empty B_eps, CUT-HIDE with uniform weights: none\n\n")
    lot = lot % "distinct" + lot % "repeated" + "No problem: every method hides.\n"
    try:
        parse_seq_lost(Numbers(), lot, "t")
    except Missing as e:
        failures.append("good SC4LOST text refused: %s" % e)
    expect_stop("SC4LOST reports a problem", lambda: parse_seq_lost(Numbers(), inject(lot, "No problem", "Problem", "lot"), "t"))
    expect_stop("SC4LOST: CUT-HIDE below |R|*_SEQ on an instance",
                lambda: parse_seq_lost(Numbers(), inject(lot, "   cut-hide-rw-ls   10   10/10", "   cut-hide-rw-ls   10    9/10",
                                                         "lot at R"), "t"))
    expect_stop("SC4LOST: a baseline with less excess than CUT-HIDE",
                lambda: parse_seq_lost(Numbers(), inject(lot, "   hha              10   10/10     5/10        9",
                                                         "   hha              10   10/10     5/10        0", "lot excess"), "t"))
    gap = [{"gap": "[1,2]", "items": s, "instances": "5", "targets": "9", "targets_needing_a_mask": "4", "mismatches": "0"}
           for s in ("distinct", "repeated")]
    try:
        check_sc1gap(Numbers(), gap, "t")
    except Missing as e:
        failures.append("good SC1GAP rows refused: %s" % e)
    expect_stop("SC1GAP with one mismatch", lambda: check_sc1gap(Numbers(), [gap[0], dict(gap[1], mismatches="1")], "t"))
    expect_stop("SC1GAP with no row", lambda: check_sc1gap(Numbers(), [], "t"))
    # One-pattern components, the equal-count check and the refinement check on small inputs.
    for s, want in (("[[1, 2]]", False), ("[[1, 2], [3, 4]]", True), ("[[1, 2], [2, 3]]", False),
                    ("[[1, 2], [2, 3], [5, 6]]", True), ("[[1, 1, 2], [2, 3]]", False)):
        if has_single_component(s) != want:
            failures.append("has_single_component(%s) is not %s" % (s, want))
    k1, k2 = ("d", "[0,1]", "10", "distinct", "[[1, 2]]"), ("d", "[0,1]", "10", "distinct", "[[1, 2], [3, 4]]")
    good_masks = {k1: {OURS: {3}, "hha": {3}}, k2: {OURS: {5}, "hha": {6}, REFINE: {4}}}
    if check_equal_counts(good_masks) != 1:
        failures.append("equal-count check misreads a good input")
    expect_stop("an equal-count pair with two patterns",
                lambda: check_equal_counts({**good_masks, k2: {OURS: {5}, "hha": {5}}}))
    expect_stop("no equal-count pair at all", lambda: check_equal_counts({k2: good_masks[k2]}))
    if check_refine_up({k2: {7}}, {k2: {6}}, good_masks) != 1:
        failures.append("refinement check misreads a good input")
    expect_stop("refinement raises Lost without fewer masks",
                lambda: check_refine_up({k2: {7}}, {k2: {6}}, {k2: {OURS: {5}, REFINE: {5}}}))
    k3 = ("d", "[0,1]", "10", "distinct", "[[1, 2], [2, 3]]")
    expect_stop("refinement raises Lost on a set without a one-pattern component",
                lambda: check_refine_up({k3: {7}}, {k3: {6}}, {k3: {OURS: {5}, REFINE: {4}}}))
    # The sentence checks on the exported numbers, then with one fault per check.
    exported = INV / "paper_numbers.json"
    if not exported.exists():
        failures.append("sentence checks: %s absent, nothing to check" % exported)
    else:
        import copy
        data = json.loads(exported.read_text(encoding="utf-8"))

        def loaded(edit=None):
            n2 = Numbers()
            n2.values = copy.deepcopy(data["values"])
            n2.values.pop("sentence_checks.passed", None)
            n2.tables = copy.deepcopy(data["tables"])
            if edit:
                edit(n2)
            return n2

        def row(n2, name, **match):
            rs = [r for r in n2.tables[name]["rows"] if all(r[k] == w for k, w in match.items())]
            if len(rs) != 1:
                raise KeyError("%s %s: %d rows" % (name, match, len(rs)))
            return rs[0]

        def setv(key, value):
            def edit(n2):
                n2.values[key]["value"] = value
            return edit

        def setr(name, field, value, **match):
            def edit(n2):
                row(n2, name, **match)[field] = value
            return edit
        try:
            sentence_checks(loaded())
        except Missing as e:
            failures.append("sentence checks refuse the exported numbers: %s" % e)
        faults = [
            ("a second instance where CUT-HIDE loses more", setr("h6", "same_gt", 1, scope="repeated", method="dbsh")),
            ("the one instance against another baseline", lambda n2: (setr("h5", "same_gt", 0, scope="distinct", method="hha")(n2),
                                                                     setr("h5", "same_gt", 1, scope="distinct", method="dbsh")(n2))),
            ("a baseline with fewer masks under HIDE-SEQ, one pattern", setr("h5", "ours_more", 1, scope="repeated", method="hha")),
            ("g- > 0, several distinct-item: a baseline not above everywhere",
             setr("h6sev", "base_more", 267, scope="distinct", method="dbsh")),
            ("HIDE-SEQ five patterns: one equal-count instance", setr("h5s5", "same", 1, scope="distinct", method="hha")),
            ("HIDE-SEQ five patterns: SBSH with fewer masks", setr("h5s5", "ours_more", 1, scope="repeated", method="sbsh-r1")),
            ("HIDE-SEQ five patterns: DBSH with fewer masks", setr("h5s5", "ours_more", 2, scope="repeated", method="dbsh")),
            ("HIDE-SEQ five patterns: no baseline with fewer masks",
             lambda n2: [r.__setitem__("ours_more", 0) for r in n2.tables["h5s5"]["rows"]]),
            ("H3 distinct median above the near-1 threshold", setv("h3.main.median.max", 1.06)),
            ("HIDE-SEQ distinct median at the more-masks threshold", setv("h5.ratio.distinct.median.max", 1.10)),
            ("HIDE-SEQ repeated: HHA reaches the threshold", setv("h5.ratio.repeated.hha", 1.10)),
            ("SC4LOST: CH-AW as often optimal as CUT-HIDE",
             setr("seqlost", "opt", 545, scope="distinct", method="cut-hide-rw")),
            ("the lowest share moves to HIDE-DB", setv("lostopt.ours.opt.repeated", 700)),
            ("a rival's median Lost_rel above twice the margin", setv("levels.repeated.1.rivals.lost_rel.max", 0.041)),
            ("one more rejected null hypothesis", setr("h2", "verdict", "H0 rejected", test="H2-R", method="dbsh")),
            ("H3 distinct median at the more-masks threshold",
             lambda n2: (setv("h3.main.median.max", 1.10)(n2), setv("h3.main.median.min", 1.0)(n2))),
            ("HIDE-SEQ five repeated: DBSH ties HHA on fewer masks",
             setr("h5s5", "ours_more", 190, scope="repeated", method="dbsh")),
            ("SC3LOST: a method at |R|* more often than CUT-HIDE",
             setr("lostopt", "at_R", 630, scope="distinct", method="hha-stop")),
            ("H4b-R HHA-stop apart from H2-R HHA", setr("h2", "median_diff", 0.04, scope="repeated", method="hha-stop")),
            ("H3 repeated median below the more-masks threshold", setv("h3r.main.median.min", 1.09)),
            ("a raw rank-biserial below 1", setr("rb_raw", "rb_raw", 0.99, test="H2-R", method="dbsh")),
            ("a fifth interval crosses a threshold", setr("ci", "hi", 1.051, test="H6", scope="distinct", group="main",
                                                          method="dbsh")),
            ("the interval of OCC no longer crosses 1.10", setr("ci", "lo", 1.101, test="H4a", scope="distinct",
                                                               group="main", method="occurrence")),
            ("H4a, one pattern: OCC not exactly 1", setv("h4a.size.distinct.occurrence.s1", 1.0001)),
            ("an interval of H5a crosses the upper threshold", setr("ci", "hi", 1.12, test="H5a", scope="distinct",
                                                                    group="main", method="sbsh-r1")),
            ("lot D: one baseline not rejected", setr("noninf", "verdict", "not rejected", scope="repeated", method="dbsh")),
            ("lot D: fewer masks and fewer patterns on half the instances",
             setr("noninf", "cross_fewer_fewer", 296, scope="distinct", method="hha")),
            ("lot E: a distinct-item dataset at delta_L",
             setr("per_dataset", "median_diff", 0.02, test="H2", method="dbsh", dataset="msnbc")),
            ("H4a, OCC distinct: the ratio at 10 patterns below that at 5",
             setv("h4a.size.distinct.occurrence.s10", 1.2)),
            ("H2-R: a dataset named without equal-count instances", setv("names.h2r.equal", "bible, bpi2012, msnbc and sepsis")),
            ("several patterns: a baseline at the median ratio of CUT-HIDE",
             setr("bound", "median", 1.3003, scope="distinct", size=5, method="sbsh-r1")),
            ("lot D: a median difference of zero", setv("noninf.repeated.median.min", 0.0)),
            ("HIDE-SEQ small instances: OCC differs from HHA", setr("seqlost", "opt", 999, scope="repeated", method="occurrence")),
            ("levels: a rival ties CUT-HIDE on SupDist", setr("levels", "sup_dist", 0.0711, scope="repeated", size="5-20",
                                                              method="hha")),
            ("lot A: a stage pair not rejected", setr("lota", "p_holm", 0.2, scope="repeated", pair="aw_ls")),
            ("lot A: local search loses more once", setr("lota", "neg", 1, scope="distinct", pair="aw_ls")),
            ("lot B: a variant changes |R|", setr("lotb", "masks_differ", 1, scope="distinct", key="d64")),
            ("lot B: doubling K_rw changes Lost", setr("lotb", "lost_fewer", 1, scope="repeated", key="krw12")),
            ("lot B: the lowest total at 8", setv("lotb.distinct.d8.lost_total", 800)),
            ("lot B: tau = 1 below 64", setv("lotb.repeated.tau1.lost_total", 3250)),
            ("BIKE: two degenerate medians differ", setr("lotc_ratio", "median", 1.0196, scope="distinct",
                                                         group="degenerate", method="dbsh")),
            ("BIKE: one equal-count instance", setr("lotc_pairs", "same", 1, method="sbsh-r1")),
            ("BIKE: CUT-HIDE loses more once", setr("lotc_noninf", "cross_fewer_more", 1, method="hha")),
            ("BIKE: one non-inferiority test kept", setr("lotc_noninf", "verdict", "not rejected", method="dbsh")),
            ("BIKE: OCC at the more-masks threshold", setr("lotc_h4ar", "median", 1.10, method="occurrence")),
            ("lot F: HHA back as often as CUT-HIDE", setv("lotf.hha.distinct.g1.g2.share", 1.0)),
            ("lot F: half come back after one step", setr("lotf", "share", 0.5, method=OURS, scope="repeated", gap="[0,10]",
                                                         constraint="[0,11]")),
            ("lot G: one rejected null hypothesis at r = 3", setv("h5r3.distinct.rejected", 1)),
            ("lot G: three equivalence verdicts", setv("h5r3.repeated.equivalent_supdist", 3)),
            ("diagnostic: w = 0 above CUT-HIDE on only half, r = 2", setv("diag.r2.repeated.w0_more_ours", 24)),
            ("diagnostic: w = 0 removes most instances, r = 3", setv("diag.r3.repeated.w0_more_hha", 22)),
            ("lot G: DBSH with fewer masks, five repeated-item patterns", setr("h5r3s5", "ours_more", 1, scope="repeated",
                                                                               method="dbsh")),
        ]
        for name, edit in faults:
            try:
                n2 = loaded(edit)
            except KeyError as e:
                failures.append("sentence fault %r could not be injected: %s" % (name, e))
                continue
            expect_stop("sentence check: " + name, lambda: sentence_checks(n2))
    # Exposure: the relations the text states, each broken once on the real rows.
    sys.path.insert(0, str(TOOLS))
    import copy
    import exposure
    real = exposure.run(ROOT, "ADMIN-PC")
    put_exposure(Numbers(), real, "t")

    def exposed(table, field, value, **where):
        data = copy.deepcopy(real)
        hit = [r for r in data[table] if all(r[k] == v for k, v in where.items())]
        if len(hit) != 1 or hit[0][field] == value:
            failures.append("exposure fault on %s: %d rows, or nothing changed" % (where, len(hit)))
        for r in hit:
            r[field] = value
        return lambda: put_exposure(Numbers(), data, "t")

    group = dict(part="main", scope="repeated", method="dbsh-original")
    exposure_faults = [
        ("one pattern: a method differs", exposed("published", "exposed", 1, size="1", **group)),
        ("several: DBSH below HHA", exposed("published", "exposed", 1, size="10", **group)),
        ("most reach 2 sigma", exposed("published", "curve", {"2": 0.9}, size="5", **group)),
        ("an excluded row", exposed("published", "excluded", 1, size="5", **group)),
        ("deletion: the two forms of CUT-HIDE differ", exposed("deletion", "back", 1, hide="2x", scope="distinct", method="cut-hide")),
        ("check-ins: CUT-HIDE leaves a pattern frequent",
         exposed("items", "after", 400, gap="[0,3]", method=OURS, pattern="[75]")),
        ("check-ins: the pair reaches sigma users", exposed("items", "seqs", 400, gap="[0,1]", method="hha-original", pattern="[141, 141]")),
    ]
    for name, fn in exposure_faults:
        expect_stop("exposure: " + name, fn)
    # CUT-HIDE without the frequent patterns: each relation broken once on the real totals.
    import no_mining
    real_nm = no_mining.report(ROOT, "dev", write=lambda line: None)
    put_no_mining(Numbers(), real_nm, "t")
    for name, block, key, value in (
            ("one pattern: other masks", "db-1", ("with", "masks", "equal"), 0),
            ("several: more masks than DBSH", "db-5", ("dbsh", "masks", "here"), 10 ** 9),
            ("several: more Lost than SBSH", "db-20", ("sbsh-r1", "lost", "here"), 10 ** 9),
            ("Lost not higher than with F_sigma(D)", "seq-5", ("with", "lost", "here"), 0)):
        data = copy.deepcopy(real_nm)
        data[block][key] = value
        expect_stop("no mining: " + name, lambda: put_no_mining(Numbers(), data, "t"))
    # The release without mask symbols: the same.
    import deletion_release as dr
    real_del = dr.collect(ROOT, "dev", tuple(dr.LOTS))
    put_deletion(Numbers(), real_del, "t")

    def changed(edit):
        copy = {g: [dict(r) for r in rows] for g, rows in real_del.items()}
        edit(copy)
        return copy

    for name, edit in (
            ("a group is missing", lambda d: d.pop(("five", "distinct"))),
            ("a baseline deletes fewer on one set with one pattern",
             lambda d: d["one", "repeated"][0].update({"hha-deleting": (0, 0, 0)})),
            ("a baseline deletes fewer in total with five",
             lambda d: [r.update({"dbsh-deleting": (0, 0, 0)}) for r in d["five", "distinct"]]),
            ("one distinct-item pattern with one mask less", lambda d: d["one", "distinct"][0].update(masks=d["one", "distinct"][0]["masks"] - 1)),
            ("one set with five patterns where a baseline deletes fewer",
             lambda d: d["five", "repeated"][0].update({"hha-deleting": (0, 0, 0)})),
            ("a baseline loses fewer in total",
             lambda d: [r.update({"hha-deleting": (r["hha-deleting"][0], 0, 9)}) for k in ("distinct", "repeated") for r in d["one", k]]),
            ("another dataset where little is saved",
             lambda d: [r.update({k: (r["cut-hide-deleting"][0], 99, 99) for k in ("hha-deleting", "dbsh-deleting", "sbsh-r1-deleting", "sbsh-rmax-deleting")})
                        for k in ("distinct", "repeated") for r in d["one", k] if r["dataset"] == "bible"]),
            ("a baseline never finishes", lambda d: [r.update({"sbsh-r1-deleting": None}) for r in d["five", "repeated"]])):
        data = changed(edit)
        expect_stop("deletion: " + name, lambda: put_deletion(Numbers(), data, "t"))
    # The times without F_sigma(D): the same.
    import timing_table as tt
    unmined = tt.compute(ROOT, "ADMIN-PC", "necessary")["blocks"]["unmined"]
    put_unmined(Numbers(), unmined, "t")
    for name, change in (
            ("a group is missing", lambda b: b["groups"].pop(("distinct", 5))),
            ("as fast as HHA with one pattern", lambda b: b["groups"]["distinct", 1]["ratio"].update(hha=1.0)),
            ("faster than DBSH with ten", lambda b: b["groups"]["repeated", 10]["ratio"].update(dbsh=0.9))):
        block = copy.deepcopy(unmined)
        change(block)
        expect_stop("timing without F_sigma(D): " + name, lambda: put_unmined(Numbers(), block, "t"))
    expect_stop("timing without F_sigma(D): no block", lambda: put_unmined(Numbers(), None, "t"))
    # HIDE-SEQ with r = 1 against the methods of Zhao et al.: the same.
    import seq_minimum
    import zhao_comparison
    quiet = lambda line: None  # noqa: E731
    real_one = zhao_comparison.report(ROOT, "ADMIN-PC", "dev", write=quiet)
    real_min = seq_minimum.check(ROOT, "dev", "ADMIN-PC", write=quiet)
    put_seq_one(Numbers(), real_one, real_min, "t")
    put_added(Numbers(), real_one["info"], len, "t")
    expect_stop("HIDE-SEQ with r = 1: an added dataset the text does not describe",
                lambda: put_added(Numbers(), dict(real_one["info"]) | {("added", "bible", 1): 3}, len, "t"))
    expect_stop("HIDE-SEQ with r = 1: a described dataset without instances", lambda: put_added(
        Numbers(), {k: n for k, n in real_one["info"].items() if "road_fines" not in k}, len, "t"))
    for name, change in (
            ("more masks than DBPH once", lambda d, m: dict.update(d["table"][5, "both", "dbph"], {("masks", "more"): 1})),
            ("fewer lost patterns on half of the instances", lambda d, m: dict.update(d["table"][1, "both", "fph"], {("lost", "fewer"): d["table"][1, "both", "fph"]["n"] // 2})),
            ("more Lost than SSPH in total", lambda d, m: dict.update(d["table"][5, "both", "ssph"], {("lost", "ours"): 10 ** 9})),
            ("a method with other instances", lambda d, m: dict.update(d["table"][1, "both", "ssph"], instances=1)),
            ("one family without the verdict", lambda d, m: dict.update(d["tests"]["new", "distinct"]["ssph"], verdict="not shown")),
            ("a family missing", lambda d, m: d["tests"].pop(("new", "repeated"))),
            ("no mask saved against the greedy rule", lambda d, m: dict.update(m, {"masks earlier": m["masks"]}))):
        data, minimum = copy.deepcopy(real_one), copy.deepcopy(real_min)
        change(data, minimum)
        if (data, minimum) == (real_one, real_min):
            failures.append("seqone fault changed nothing: " + name)
        expect_stop("HIDE-SEQ with r = 1: " + name, lambda: put_seq_one(Numbers(), data, minimum, "t"))
    # The integer program and the generated data: the same.
    import revision_summary as rs
    real_gap, real_scale = rs.gap_of("ADMIN-PC", quiet), rs.scale_of("ADMIN-PC", quiet)
    put_ilp(Numbers(), real_gap, "t")
    put_scale(Numbers(), real_scale, "t")
    five = ("repeated", 5)
    for name, put, real, change in (
            ("a mask too many with one pattern", put_ilp, real_gap, lambda d: d["groups"]["distinct", 1]["cut-hide"].update(optimal=1)),
            ("a baseline as often at the minimum", put_ilp, real_gap, lambda d: d["groups"][five]["sbsh-r1"].update(optimal=d["groups"][five]["cut-hide"]["optimal"])),
            ("a baseline with as few masks", put_ilp, real_gap, lambda d: d["groups"][five]["hha"].update(masks=d["groups"][five]["cut-hide"]["masks"])),
            ("another closest baseline", put_ilp, real_gap, lambda d: d["groups"][five]["dbsh"].update(masks=d["groups"][five]["sbsh-r1"]["masks"] - 1)),
            ("a method with fewer instances", put_ilp, real_gap, lambda d: d["groups"][five]["dbsh"].update(n=3)),
            ("a group missing", put_ilp, real_gap, lambda d: d["groups"].pop(five)),
            ("least Lost: weights 1/m reach it more often than the adaptive weights", put_ilp, real_gap,
             lambda d: d["groups"]["repeated", 1]["cut-hide"].update(lost_optimal=2800)),
            ("least Lost: the variants differ with five patterns", put_ilp, real_gap, lambda d: d["groups"][five][OURS].update(lost_excess=1)),
            ("least Lost: rarely missed with five patterns", put_ilp, real_gap,
             lambda d: [d["groups"][five][m].update(lost_optimal=500) for m in ("cut-hide", "cut-hide-rw", OURS)]),
            ("least Lost: a method with nothing to average over", put_ilp, real_gap, lambda d: d["groups"][five]["hha"].update(lost_n=0)),
            ("least Lost: a baseline attains it often", put_ilp, real_gap, lambda d: d["groups"]["distinct", 1]["sbsh-r1"].update(lost_optimal=700)),
            ("a run not finished", put_scale, real_scale, lambda d: d["L", "200"].update({"hha": None})),
            ("a point missing", put_scale, real_scale, lambda d: d.pop(("size", "50"))),
            ("faster than SBSH-max with 50 patterns", put_scale, real_scale, lambda d: d["size", "50"].update({"cut-hide-rw-ls": 1.0}))):
        data = copy.deepcopy(real)
        change(data)
        if data == real:
            failures.append("revision fault changed nothing: " + name)
        expect_stop("revision summary: " + name, lambda: put(Numbers(), data, "t"))
    real_case = sepsis_case("ADMIN-PC")
    put_sepsis(Numbers(), real_case, "t")
    for name, change in (
            ("HHA keeps the path", lambda d: d["wide"]["lost"]["hha"].discard("[3, 4, 8, 6]")),
            ("CUT-HIDE loses the path", lambda d: d["wide"]["lost"][OURS].add("[3, 4, 8, 6]")),
            ("the path has no item of that label", lambda d: d["wide"]["items"].update({6: "IV Liquid"})),
            ("a baseline with fewer masks", lambda d: d["wide"]["rows"].update({"sbsh-r1": (30, 17, 450)})),
            ("SBSH loses a pattern under the narrow gap", lambda d: d["narrow"]["rows"].update({"sbsh-r1": (90, 1, 90)}))):
        data = copy.deepcopy(real_case)
        change(data)
        if data == real_case:
            failures.append("sepsis fault changed nothing: " + name)
        expect_stop("sepsis case: " + name, lambda: put_sepsis(Numbers(), data, "t"))
    real_alone = alone("ADMIN-PC")
    put_alone(Numbers(), real_alone, "t")
    for name, change in (
            ("CUT-HIDE finishes everywhere", lambda d: [r.update(status="") for r in d[OURS]]),
            ("CUT-HIDE fails on two sets", lambda d: next(r for r in d[OURS] if not r["status"]).update(status="OOM")),
            ("CUT-HIDE stopped by the time limit", lambda d: [r.update(status="OT") for r in d[OURS] if r["status"]]),
            ("a baseline runs out of memory", lambda d: d["hha"][0].update(status="OOM")),
            ("a baseline without its run", lambda d: d.pop("dbsh"))):
        data = copy.deepcopy(real_alone)
        change(data["road_fines"])
        if data == real_alone:
            failures.append("alone fault changed nothing: " + name)
        expect_stop("results/alone: " + name, lambda: put_alone(Numbers(), data, "t"))
    # The sentences on the thresholds: the stored summary passes, each planted fault stops.
    grid = json.loads((INV / "threshold-sensitivity" / "summary.json").read_text(encoding="utf-8"))
    check_threshold_sentences(grid)
    for name, change in (
            ("share at 0.30 above 90%", lambda d: d["dom.share"].update({"0.3": 0.901})),
            ("share at 0.25 below the one in use", lambda d: d["dom.share"].update({"0.25": 0.905})),
            ("a third ratio changes", lambda d: d["stop"]["c_ratio_one_pattern"]["rho_high=0.3"].append("repeated hha: more -> no conclusion")),
            ("a method survives the margin 0.03", lambda d: d["stop"]["b_superiority_list"]["delta_L=0.03"]["lost"].pop()),
            ("a group threshold changes the list", lambda d: d["stop"]["b_superiority_list"].update({"rho_high=0.3": {"gained": [], "lost": []}})),
            ("the margin 0.01 adds nothing", lambda d: d["stop"]["b_superiority_list"].pop("delta_L=0.01"))):
        data = json.loads(json.dumps(grid))
        change(data)
        if data == grid:
            failures.append("threshold fault changed nothing: " + name)
        expect_stop("thresholds: " + name, lambda: check_threshold_sentences(data))
    # The sweep of the number of copies and the tests with one dataset left out: the real data pass, each planted fault stops.
    import lost_robustness as lr
    real_planted = rs.planted_of("ADMIN-PC", quiet)
    with open(lr.ra.NUMBERS, encoding="utf-8") as h:
        real_loo = lr.leave_one_out(lr.ra.reproduce("ADMIN-PC", json.load(h), quiet)[("SC3", "zero")])
    put_planted(Numbers(), real_planted, "t")
    put_leave_one_out(Numbers(), real_loo, "t")
    row = lambda d, m, left: next(r for r in d if (r["method"], r["left_out"]) == (m, left))
    for name, put, real, change in (
            ("CUT-HIDE above the minimum", put_planted, real_planted, lambda d: d["excess"].update({("[0,1]", 3, OURS): 0.01})),
            ("a pattern frequent at one copy", put_planted, real_planted, lambda d: d["exposed"].update({("[0,3]", 1, "hha-original"): (1, 10)})),
            ("a pattern hidden at two copies", put_planted, real_planted, lambda d: d["exposed"].update({("[0,3]", 2, "hha-original"): (9, 10)})),
            ("a cell missing", put_planted, real_planted, lambda d: d["excess"].pop(("[0,1]", 6, "hha"))),
            ("still supported without bpi2012", put_leave_one_out, real_loo, lambda d: row(d, "hha", "bpi2012").update(verdict="H0 rejected")),
            ("not supported without another dataset", put_leave_one_out, real_loo, lambda d: row(d, "hha", "sepsis").update(verdict="not rejected")),
            ("DBSH supported on all datasets", put_leave_one_out, real_loo, lambda d: row(d, "dbsh", "(none)").update(verdict="H0 rejected")),
            ("a method missing for one dataset", put_leave_one_out, real_loo, lambda d: d.remove(row(d, "dbsh", "bible")))):
        data = copy.deepcopy(real)
        change(data)
        if data == real:
            failures.append("planted or leave-one-out fault changed nothing: " + name)
        expect_stop("planted, leave one out: " + name, lambda: put(Numbers(), data, "t"))
    # The dominance splits, the check-ins with a limit per user and the refined rivals.
    with open(lr.ra.NUMBERS, encoding="utf-8") as h:
        built = json.load(h)
    loaded = lr.ra.reproduce("ADMIN-PC", built, quiet)[("SC3", "zero")]
    splits = {"size": lr.dominance(loaded), "dataset": lr.dominance(loaded, by_dataset=True)}

    def with_built():
        n = Numbers()
        n.tables, n.values = copy.deepcopy(built["tables"]), copy.deepcopy(built["values"])
        return n
    three = {"dominance": (splits, lambda d: put_dominance(with_built(), d["size"], d["dataset"], "t")),
             "per user": (per_user_rows(), lambda d: put_per_user(with_built(), d, "t")),
             "refined rivals": (refined_rivals("ADMIN-PC"), lambda d: put_refined_rivals(Numbers(), d, "t"))}
    for real, put in three.values():
        put(real)
    of = lambda rows, **k: next(r for r in rows if all(r[a] == b for a, b in k.items()))

    def every(d, change):
        for v in d[1].values():
            change(v)
    for part, name, change in (
            ("dominance", "one instance moved out of a dataset", lambda d: d["dataset"][0].update(instances=1)),
            ("dominance", "a dataset missing", lambda d: d["dataset"].pop()),
            ("dominance", "dominated counted as dominating", lambda d: of(d["size"], group="main", method="hha").update(dominates=0)),
            ("per user", "the pattern reaches r after hiding", lambda d: of(d, method_key="cut-hide", pattern="[141, 141]").update(max_after="2")),
            ("per user", "two mask counts for one method", lambda d: of(d, method_key="cut-hide").update(mask_count="1")),
            ("per user", "the pattern missing", lambda d: d.remove(of(d, method_key="cut-hide", pattern="[141, 141]"))),
            ("refined rivals", "a set missing for one method", lambda d: next(iter(d[1].values())).pop("occurrence-refine")),
            ("refined rivals", "a run not finished", lambda d: next(iter(d[1].values())).update({"hha-stop-refine": "OT"})),
            ("refined rivals", "refinement adds a mask", lambda d: next(iter(d[1].values())).update({"hha-stop-refine": (10 ** 9, 0, 0.0)})),
            ("refined rivals", "a rival as good as the refined CUT-HIDE", lambda d: every(d, lambda v: v.update({"occurrence-refine": v[REFINE], "occurrence": v[REFINE]})))):
        real, put = three[part]
        data = copy.deepcopy(real)
        change(data)
        if data == real:
            failures.append("%s fault changed nothing: %s" % (part, name))
        expect_stop("%s: %s" % (part, name), lambda: put(data))
    print("self-test: %d failures%s" % (len(failures), (": " + "; ".join(failures)) if failures else ""))
    print("checks: same key twice, absent pattern, repeated pattern, a good block, pairs/test mismatch, "
          "missing Holm line, missing equivalence line, levels text, levels method missing, levels count, no lock named as "
          "missing, two locks disagree on the JDK, two locks disagree on the machine name, the newest lock wins, "
          "the two real HIDE-SEQ reports read, |R|* mismatch, group check missing, pairs line vs block (tested and untestable), method under test "
          "above |R|*, rank-biserial on d - delta_L in a new family, rank-biserial vs pairs table, tested read as untestable and back, one untestable baseline tested, good SC4LOST text, SC4LOST "
          "problem, CUT-HIDE below |R|*_SEQ, a baseline with less excess, good SC1GAP rows, SC1GAP mismatch, SC1GAP empty, "
          "one-pattern components, equal-count check (good, two patterns, empty), refinement check (good, masks, component), "
          "sentence checks on the exported numbers and %d planted faults" % len(faults))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

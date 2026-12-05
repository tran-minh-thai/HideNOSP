# SPDX-License-Identifier: MIT
"""Exact optimum of the instances written by the ILPINST scenario, by an integer program solved with OR-Tools CP-SAT.

For every instance it solves, in order:

1. min |R|: the least number of masks that hides the sensitive set;
2. for every k of --extra: min Lost subject to |R| <= |R|* + k.

The time limit (--timeLimit) is a budget per instance for steps 1 and 2 at k = 0, which share it, and a budget per solve
for every k above 0. A solve stopped by the limit is written with its status, its best value and its bound.

A k above 0 is solved only when the least Lost at k = 0 was proven optimal: the distance a further mask buys is measured
from a proven optimum, never from a bound. Otherwise its row says why it was not solved. --extra must then list 0 first.

--skip leaves out the instances of the design that are not solved at all (for the measured runs: window 60 with five
sensitive patterns, where the least Lost cannot be closed); their number is written into the summary line.

At k = 0 this is the lexicographic optimum (|R| first, then Lost) that the exhaustive search of ILPINST computes on the
instances it accepts; the tool reports, for each such instance, whether the two agree.

Model. Masks are restricted to the candidate positions (those carrying a node of a sensitive pattern's Nettree): for any
hiding set R, the set R minus the other positions still hides (the sensitive Nettrees do not change) and loses no more
(supports only grow when masks are removed), so the restriction loses no optimum, for any budget.

* Hiding (one pattern P, the leveled Nettree of P in every window; a node is a pair (level, position)). Variables z_v
  ("v is cut") and y_v ("v is still reachable from level 1"): y_v >= 1 - x_pos(v) - z_v at level 1,
  y_v >= y_u - x_pos(v) - z_v on every arc u -> v, y_v = 0 at the last level. The removed nodes (masked or cut) then
  form a vertex cut, and the cut budget is sum z <= threshold - 1 (HIDE-DB) or, per window, r - 1 (HIDE-SEQ). By
  Menger's theorem on the leveled Nettree with unit node capacities, sup_NO(P) after masking is the size of a least
  vertex cut among the unmasked nodes, so the constraint holds exactly when P is hidden.
* "Not lost" (every watched pattern Q): an integral flow on Q's Nettrees with node capacity 1 - x_pos(v), of value at
  least sigma_I * (1 - l_Q). l_Q = 0 is feasible exactly when sup_NO(Q) after masking is at least sigma_I.
* A watched pattern whose support cannot fall below sigma_I under any allowed mask set is fixed to l_Q = 0 and gets no
  flow: masking one position removes at most c nodes of Q's Nettree (c = the number of levels of Q holding the item at
  that position), so the support falls by at most budget * max c.

Every solution is checked by an independent maximum-flow evaluation (augmenting paths on the node-split Nettree): the
sensitive patterns must be hidden and the evaluated Lost must equal the objective when the solver proves optimality.
The supports of the watched patterns written by ILPINST are recomputed the same way before solving, and the Lost of
every method's mask set (ILPINSTM) is re-evaluated; the counts of disagreements are written into the result file.

Output: one row per instance and k. Under --machine=dev the file goes to results-probe/ (a probe: the solver time is
not a measurement). Any other machine writes results/ and refuses a working tree with uncommitted changes.

Usage:
    python tools/ilp_gap.py --instances=results-invariant/ILPINST_....csv --machine=ADMIN-PC \
        [--timeLimit=600] [--workers=8] [--extra=0,1,2] [--skip=window=60;sensitive_size=5]
"""
import argparse
import csv
import datetime
import hashlib
import io
import os
import platform
import re
import socket
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

# Instance files carry window contents in one field, far beyond the default limit of 131072 characters.
# 2**31 - 1 is the largest value a C long accepts on every platform (Windows included).
csv.field_size_limit(2**31 - 1)

ROOT = Path(__file__).resolve().parent.parent
SEED = 2026
INFINITE_GAP = 10 ** 9


# ------------------------------------------------------------------ reading

def read_csv(path):
    """(header comment lines, rows as dicts) of a result file."""
    comments, body = [], []
    with io.open(path, encoding="utf-8", newline="") as handle:
        for line in handle:
            if line.startswith("#") and not body:
                comments.append(line.rstrip("\r\n"))
            else:
                body.append(line)
    return comments, list(csv.DictReader(body))


def parse_gap(text):
    lo, hi = text.strip("[]").split(",")
    return int(lo), (INFINITE_GAP if hi.strip() == "inf" else int(hi))


def parse_windows(text):
    return [[int(e) for e in w.split()] if w else [] for w in text.split("|")]


def parse_patterns(text):
    return [tuple(int(e) for e in p.split()) for p in text.split(";")] if text else []


def parse_masks(text):
    out = set()
    for pair in text.split():
        s, p = pair.split(":")
        out.add((int(s), int(p)))
    return out


# ------------------------------------------------------------------ Nettrees and maximum flow

_TREE = {}


def tree(pattern, windows, s, gap):
    """nettree() of an unmasked window, cached: the model and the candidate list ask for the same trees again."""
    key = (pattern, id(windows), s, gap)
    if key not in _TREE:
        _TREE[key] = nettree(pattern, windows[s], gap)
    return _TREE[key]


def nettree(pattern, window, gap, removed=frozenset()):
    """Nodes (level, position) of NT(pattern, window) on full paths, and the arcs between them.

    Positions in `removed` carry no node. Only nodes on a path from level 0 to the last level are kept."""
    gmin, gmax = gap
    m, n = len(pattern), len(window)
    levels = [[i for i in range(n) if window[i] == pattern[j] and i not in removed] for j in range(m)]
    arcs = {}
    for j in range(m - 1):
        nxt = levels[j + 1]
        for i in levels[j]:
            arcs[(j, i)] = [(j + 1, k) for k in nxt if gmin <= k - i - 1 <= gmax]
    # forward reachability from level 0
    alive = set((0, i) for i in levels[0])
    for j in range(m - 1):
        for i in levels[j]:
            if (j, i) in alive:
                alive.update(arcs[(j, i)])
    # backward reachability from the last level
    back = set((m - 1, i) for i in levels[m - 1])
    for j in range(m - 2, -1, -1):
        for i in levels[j]:
            if any(v in back for v in arcs[(j, i)]):
                back.add((j, i))
    nodes = [v for v in sorted(alive & back)]
    keep = set(nodes)
    out = {v: [u for u in arcs.get(v, []) if u in keep] for v in nodes}
    return nodes, out, m


def max_flow(pattern, window, gap, removed=frozenset()):
    """sup_NO of the pattern in one window: node-disjoint paths in the leveled Nettree (augmenting paths)."""
    nodes, out, m = nettree(pattern, window, gap, removed)
    if not nodes:
        return 0
    if m == 1:
        return len(nodes)
    # node split: v_in -> v_out of capacity 1; source -> level-0 v_in; last-level v_out -> sink.
    cap = {}
    adj = {}

    def add(a, b, c):
        cap[(a, b)] = cap.get((a, b), 0) + c
        cap.setdefault((b, a), 0)
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)

    for v in nodes:
        add(("i", v), ("o", v), 1)
        if v[0] == 0:
            add("s", ("i", v), 1)
        if v[0] == m - 1:
            add(("o", v), "t", 1)
        for u in out[v]:
            add(("o", v), ("i", u), 1)
    flow = 0
    while True:
        parent = {"s": None}
        queue = deque(["s"])
        while queue and "t" not in parent:
            a = queue.popleft()
            for b in adj.get(a, []):
                if b not in parent and cap[(a, b)] > 0:
                    parent[b] = a
                    queue.append(b)
        if "t" not in parent:
            return flow
        b = "t"
        while parent[b] is not None:
            a = parent[b]
            cap[(a, b)] -= 1
            cap[(b, a)] += 1
            b = a
        flow += 1


_FLOW = {}


def window_flow(pattern, windows, s, gap, removed):
    """max_flow of one window; the unmasked value is cached, since a mask set touches only a few windows."""
    if removed:
        return max_flow(pattern, windows[s], gap, removed)
    key = (pattern, id(windows), s, gap)
    if key not in _FLOW:
        _FLOW[key] = max_flow(pattern, windows[s], gap)
    return _FLOW[key]


def per_window(pattern, windows, gap, masks=frozenset()):
    return [window_flow(pattern, windows, s, gap, frozenset(p for (t, p) in masks if t == s))
            for s in range(len(windows))]


def support(pattern, windows, gap, masks=frozenset()):
    return sum(per_window(pattern, windows, gap, masks))


def evaluate(instance, masks):
    """(hidden, Lost) of a mask set by maximum flow, independently of the solver."""
    windows, gap, sigma = instance["windows"], instance["gap"], instance["sigma"]
    hidden = True
    for p in instance["sensitive"]:
        if instance["mode"] == "seq":
            hidden &= max(per_window(p, windows, gap, masks)) < instance["r"]
        else:
            hidden &= support(p, windows, gap, masks) < instance["threshold"]
    lost = sum(1 for q in instance["watched"] if support(q, windows, gap, masks) < sigma)
    return hidden, lost


# ------------------------------------------------------------------ the model

def candidates(instance):
    out = set()
    for p in instance["sensitive"]:
        for s in range(len(instance["windows"])):
            nodes, _, _ = tree(p, instance["windows"], s, instance["gap"])
            out.update((s, i) for (_, i) in nodes)
    return sorted(out)


def build(instance, cp_model, budget=None):
    """The CP-SAT model; returns (model, x, l, fixed_not_lost). With budget None only the hiding part is built."""
    model = cp_model.CpModel()
    windows, gap = instance["windows"], instance["gap"]
    cand = candidates(instance)
    x = {c: model.NewBoolVar("x_%d_%d" % c) for c in cand}

    def xv(s, i):
        return x.get((s, i), 0)

    for k, p in enumerate(instance["sensitive"]):
        cut_terms_by_window = []
        for s in range(len(windows)):
            nodes, out, m = tree(p, windows, s, gap)
            z = {v: model.NewBoolVar("z_%d_%d_%d_%d" % (k, s, v[0], v[1])) for v in nodes}
            y = {v: model.NewBoolVar("y_%d_%d_%d_%d" % (k, s, v[0], v[1])) for v in nodes}
            for v in nodes:
                if v[0] == 0:
                    model.Add(y[v] + xv(s, v[1]) + z[v] >= 1)
                if v[0] == m - 1:
                    model.Add(y[v] == 0)
                for u in out[v]:
                    model.Add(y[u] + xv(s, u[1]) + z[u] >= y[v])
            cut_terms_by_window.append(list(z.values()))
        if instance["mode"] == "seq":
            for terms in cut_terms_by_window:
                if terms:
                    model.Add(sum(terms) <= instance["r"] - 1)
        else:
            model.Add(sum(t for terms in cut_terms_by_window for t in terms) <= instance["threshold"] - 1)

    l, fixed = {}, 0
    if budget is None:
        return model, x, l, fixed
    model.Add(sum(x.values()) <= budget)
    item_at = {(s, i): windows[s][i] for (s, i) in cand}
    sigma = instance["sigma"]
    for qi, (q, before) in enumerate(zip(instance["watched"], instance["watched_support"])):
        worst = max((sum(1 for a in q if a == item) for item in item_at.values()), default=0)
        if before - budget * worst >= sigma:
            fixed += 1
            continue
        lq = model.NewBoolVar("l_%d" % qi)
        l[qi] = lq
        value = []
        for s in range(len(windows)):
            nodes, out, m = tree(q, windows, s, gap)
            if not nodes:
                continue
            through = {v: model.NewBoolVar("t_%d_%d_%d_%d" % (qi, s, v[0], v[1])) for v in nodes}
            arc = {}
            for v in nodes:
                for u in out[v]:
                    arc[(v, u)] = model.NewBoolVar("f_%d_%d_%d_%d_%d" % (qi, s, v[0], v[1], u[1]))
            incoming = {v: [] for v in nodes}
            for (v, u), f in arc.items():
                incoming[u].append(f)
            for v in nodes:
                model.Add(through[v] + xv(s, v[1]) <= 1)
                if v[0] > 0:
                    model.Add(sum(incoming[v]) == through[v])
                if v[0] < m - 1:
                    model.Add(sum(arc[(v, u)] for u in out[v]) == through[v])
                if v[0] == 0:
                    value.append(through[v])
        model.Add(sum(value) >= sigma - sigma * lq)
    model.Minimize(sum(l.values()) if l else 0)
    return model, x, l, fixed


def solve(model, cp_model, time_limit, workers, hint=None, x=None):
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit)
    solver.parameters.num_workers = int(workers)
    solver.parameters.random_seed = SEED
    if hint is not None and x is not None:
        for c, var in x.items():
            model.AddHint(var, 1 if c in hint else 0)
    started = time.perf_counter()
    status = solver.Solve(model)
    elapsed = time.perf_counter() - started
    name = solver.StatusName(status)
    chosen = None
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) and x is not None:
        chosen = {c for c, var in x.items() if solver.Value(var)}
    objective = solver.ObjectiveValue() if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else None
    bound = solver.BestObjectiveBound() if status in (cp_model.OPTIMAL, cp_model.FEASIBLE, cp_model.UNKNOWN) else None
    return name, objective, bound, elapsed, chosen


def min_masks_model(instance, cp_model):
    model, x, _, _ = build(instance, cp_model)
    model.Minimize(sum(x.values()))
    return model, x


# ------------------------------------------------------------------ provenance

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(*args):
    out = subprocess.run(["git", "-C", str(ROOT)] + list(args), capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else ""


def revision():
    commit = git("rev-parse", "--short=12", "HEAD") or "unversioned"
    dirty = [line for line in git("status", "--porcelain", "--untracked-files=no").splitlines() if line.strip()]
    return commit, len(dirty)


def cpu_name():
    try:
        if sys.platform == "darwin":
            return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True,
                                  text=True).stdout.strip()
        if os.name == "nt":
            out = subprocess.run(["powershell", "-NoProfile", "-Command",
                                  "(Get-CimInstance Win32_Processor).Name"], capture_output=True, text=True)
            return out.stdout.strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


# ------------------------------------------------------------------ main

class RowWriter:
    """A csv writer that writes the header first and refuses any row whose length differs from it."""

    def __init__(self, writer, columns):
        self.writer, self.width = writer, len(columns)
        writer.writerow(columns)

    def writerow(self, row):
        if len(row) != self.width:
            raise ValueError("row of %d fields under a header of %d: %r" % (len(row), self.width, row[:3]))
        self.writer.writerow(row)


def parse_filter(text):
    """'a=1;b=2' -> {'a': '1', 'b': '2'}; an empty text gives {}."""
    out = {}
    for part in text.split(";") if text else []:
        if "=" not in part:
            raise SystemExit("cannot read the filter part %r (expected column=value)" % part)
        key, value = part.split("=", 1)
        out[key.strip()] = value.strip()
    return out


def select(instances, where, skip):
    """(kept, number skipped): keep the instances matching every pair of where and not matching every pair of skip."""
    for name, wanted in (("--where", where), ("--skip", skip)):
        unknown = [k for k in wanted if instances and k not in instances[0]["row"]]
        if unknown:
            raise SystemExit("%s names columns the instance file does not have: %s" % (name, ", ".join(unknown)))
    chosen = [i for i in instances if all(i["row"][k] == v for k, v in where.items())]
    kept = [i for i in chosen if not (skip and all(i["row"][k] == v for k, v in skip.items()))]
    return kept, len(chosen) - len(kept)


def solve_further(k, lost0_status):
    """Whether the least Lost at |R|* + k is solved, given the status of the solve at k = 0."""
    return k == 0 or lost0_status == "OPTIMAL"


def instances_of(path):
    comments, rows = read_csv(path)
    methods_path = Path(str(path).replace("ILPINST_", "ILPINSTM_"))
    if methods_path == Path(path) or not methods_path.is_file():
        raise SystemExit("no method file next to %s (expected %s)" % (path, methods_path))
    _, method_rows = read_csv(methods_path)
    by_instance = {}
    for m in method_rows:
        by_instance.setdefault(m["instance"], []).append(m)
    out = []
    for row in rows:
        if row["status"]:
            continue
        mode = row["mode"]
        sigma = int(row["instance_sigma"])
        out.append({
            "row": row, "mode": mode, "gap": parse_gap(row["gap"]), "sigma": sigma,
            "r": int(row["r"]) if row["r"] else None,
            "threshold": sigma, "windows": parse_windows(row["windows"]),
            "sensitive": parse_patterns(row["sensitive"]), "watched": parse_patterns(row["watched"]),
            "watched_support": [int(v) for v in row["watched_support"].split(";")] if row["watched"] else [],
            "methods": by_instance.get(row["instance"], []),
        })
    return comments, out, methods_path


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--instances", required=True)
    ap.add_argument("--machine", required=True)
    ap.add_argument("--timeLimit", type=float, default=600)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--extra", default="0,1,2")
    ap.add_argument("--limit", type=int, default=0, help="solve only the first N instances (a probe)")
    ap.add_argument("--where", default="", help="keep the instances whose columns hold these values, e.g. "
                    "window=60;carrying=10;sensitive_size=1 (columns of the ILPINST file)")
    ap.add_argument("--skip", default="", help="leave out the instances whose columns hold all these values, e.g. "
                    "window=60;sensitive_size=5; their number goes into the summary line")
    args = ap.parse_args(argv)
    from ortools.sat.python import cp_model
    import ortools

    path = Path(args.instances)
    if not path.is_absolute():
        path = ROOT / path
    commit, dirty = revision()
    if args.machine != "dev" and dirty:
        raise SystemExit("the working tree has %d modified tracked files; commit them before a measured run" % dirty)
    extras = [int(v) for v in args.extra.split(",")]
    if any(k > 0 for k in extras) and extras[0] != 0:
        raise SystemExit("--extra=%s: a k above 0 is solved only after k = 0, so 0 must come first" % args.extra)
    comments, instances, methods_path = instances_of(path)
    instances, skipped = select(instances, parse_filter(args.where), parse_filter(args.skip))
    if args.limit:
        instances = instances[:args.limit]
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3]
    rev = commit + ("-dirty" if dirty else "")
    tree = "results-probe" if args.machine == "dev" else "results"
    out_dir = ROOT / tree
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / ("ILPGAP_%s_%s_%s_s%d.csv" % (stamp, args.machine, rev, SEED))
    rel_input = path.relative_to(ROOT).as_posix() if str(path).startswith(str(ROOT)) else path.name
    # The options of the instance export come first, so that the campaign names an ILPGAP cell by the cell of its
    # instances (machine and probe are not part of a cell); then the options of this run.
    source = ""
    for line in comments:
        if line.startswith("# options {") and line.endswith("}"):
            kept = [part for part in re.split(r", (?=[A-Za-z]+=)", line[len("# options {"):-1])
                    if part.split("=", 1)[0] not in ("machine", "probe")]
            source = "".join(part + ", " for part in kept)
            break
    options = "{%sinstances=%s, timeLimit=%s, workers=%d, extra=%s%s%s}" % (
        source, rel_input, format(args.timeLimit, "g"), args.workers, args.extra,
        ", where=" + args.where if args.where else "",
        (", skip=" + args.skip if args.skip else "") + (", limit=%d" % args.limit if args.limit else ""))
    header_lines = [
        "# run %s_%s_%s_s%d" % (stamp, args.machine, rev, SEED),
        "# host %s" % socket.gethostname(),
        "# python %s" % platform.python_version(),
        "# ortools %s" % ortools.__version__,
        "# solver CP-SAT, random_seed %d, num_workers %d, time limit %s s per instance for min |R| and min Lost "
        "at |R|* together, and per solve for every k above 0" % (
            SEED, args.workers, format(args.timeLimit, "g")),
        "# cpu %s" % cpu_name(),
        "# logical_processors %s" % os.cpu_count(),
        "# kind %s" % ("PROBE" if tree == "results-probe" else "TIMED"),
        "# scenario ILPGAP",
        "# options " + options,
        "# tool_sha256 %s" % sha256(Path(__file__)),
        "# input %s sha256 %s" % (rel_input, sha256(path)),
        "# input_methods %s sha256 %s" % (methods_path.name, sha256(methods_path)),
        "# command " + " ".join([Path(sys.argv[0]).name] + list(argv)),
    ]
    columns = ["instance", "dataset", "gap", "sigma", "pattern_kind", "sensitive_size", "sensitive_set", "stratum",
               "window", "windows", "mode", "drop", "r", "instance_sigma", "candidates", "watched",
               "support_mismatches", "method_lost_mismatches", "rmin_status", "rmin", "rmin_bound", "rmin_seconds",
               "k", "budget", "fixed_not_lost", "lost_status", "lost", "lost_bound", "lost_seconds",
               "lost_evaluated", "hidden_evaluated", "hint", "exact_min_masks", "exact_best_lost", "agrees_with_exact"]
    partial = out_path.with_suffix(".csv.partial")
    totals = {"instances": 0, "compared": 0, "agree": 0, "support_mismatches": 0, "method_mismatches": 0,
              "skipped": skipped, "not_after_k0": 0}
    with io.open(partial, "w", encoding="utf-8", newline="") as handle:
        handle.write("\n".join(header_lines) + "\n")
        writer = RowWriter(csv.writer(handle, lineterminator="\n"), columns)
        for inst in instances:
            row = inst["row"]
            totals["instances"] += 1
            mismatches = sum(1 for q, s in zip(inst["watched"], inst["watched_support"])
                             if support(q, inst["windows"], inst["gap"]) != s)
            method_mismatch = 0
            for m in inst["methods"]:
                if m["masks"] is not None and m["lost"]:
                    _, lost = evaluate(inst, parse_masks(m["masks"]))
                    method_mismatch += lost != int(m["lost"])
            totals["support_mismatches"] += mismatches
            totals["method_mismatches"] += method_mismatch
            base = [row["instance"], row["dataset"], row["gap"], row["sigma"], row["pattern_kind"],
                    row["sensitive_size"], row["sensitive_set"], row["stratum"], row["window"],
                    str(int(row["carrying"]) + int(row["without"])), row["mode"], row["drop"], row["r"],
                    row["instance_sigma"], str(len(candidates(inst))), str(len(inst["watched"])),
                    str(mismatches), str(method_mismatch)]
            model, x = min_masks_model(inst, cp_model)
            r_status, r_obj, r_bound, r_time, _ = solve(model, cp_model, args.timeLimit, args.workers)
            r_star = int(round(r_obj)) if r_status == "OPTIMAL" else None
            rpart = [r_status, "" if r_obj is None else str(int(round(r_obj))),
                     "" if r_bound is None else str(int(round(r_bound))), "%.3f" % r_time]
            lost0_status = None
            for k in extras:
                if r_star is not None and not solve_further(k, lost0_status):
                    totals["not_after_k0"] += 1
                    writer.writerow(base + rpart + [str(k), str(r_star + k), "",
                                                    "not solved: min Lost at |R|* not proven optimal"] + [""] * 9)
                    continue
                if r_star is None:
                    writer.writerow(base + rpart + [str(k), "", "", "not solved: min |R| not proven optimal"] +
                                    [""] * 9)
                    continue
                budget = r_star + k
                model, xk, l, fixed = build(inst, cp_model, budget)
                hint, hint_from = None, ""
                fitting = [m for m in inst["methods"] if m["mask_count"] and int(m["mask_count"]) <= budget
                           and not m["status"]]
                if fitting:
                    best = min(fitting, key=lambda m: (int(m["lost"]), m["method_key"]))
                    hint, hint_from = parse_masks(best["masks"]), best["method_key"]
                # The time limit is per instance for min |R| and the least Lost at |R|* (they share it), and per
                # solve for every further k.
                limit = max(1.0, args.timeLimit - r_time) if k == 0 else args.timeLimit
                status, obj, bound, seconds, chosen = solve(model, cp_model, limit, args.workers, hint, xk)
                if k == 0:
                    lost0_status = status
                lost_eval, hidden_eval = "", ""
                if chosen is not None:
                    hidden, lost = evaluate(inst, chosen)
                    lost_eval, hidden_eval = str(lost), str(int(hidden))
                exact_r, exact_lost = row["exact_min_masks"], row["exact_best_lost"]
                agrees = ""
                if k == 0 and exact_r and status == "OPTIMAL":
                    agrees = str(int(int(exact_r) == r_star and int(exact_lost) == int(round(obj))))
                    totals["compared"] += 1
                    totals["agree"] += agrees == "1"
                writer.writerow(base + rpart + [
                    str(k), str(budget), str(fixed), status, "" if obj is None else str(int(round(obj))),
                    "" if bound is None else str(int(round(bound))), "%.3f" % seconds, lost_eval, hidden_eval,
                    hint_from, exact_r, exact_lost, agrees])
                handle.flush()
            print("instance %s: |R|* %s (%s, %.1f s)" % (row["instance"], r_star, r_status, r_time), flush=True)
        handle.write("# summary instances %(instances)d; agree with the exhaustive search %(agree)d of %(compared)d "
                     "compared; support mismatches %(support_mismatches)d; method Lost mismatches "
                     "%(method_mismatches)d; skipped by design %(skipped)d; k above 0 not solved because the least "
                     "Lost at k = 0 was not proven optimal %(not_after_k0)d\n" % totals)
    os.replace(partial, out_path)
    print("wrote %s" % out_path.relative_to(ROOT).as_posix())
    print("instances %(instances)d; agree with the exhaustive search %(agree)d of %(compared)d compared; "
          "support mismatches %(support_mismatches)d; method Lost mismatches %(method_mismatches)d; skipped by design "
          "%(skipped)d; k above 0 not solved after a k = 0 not proven optimal %(not_after_k0)d" % totals)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

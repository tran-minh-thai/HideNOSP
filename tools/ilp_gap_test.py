# SPDX-License-Identifier: MIT
"""Self-test of tools/ilp_gap.py: hand-computed supports, the model against a brute force on random small
instances, the selection of instances (--where, --skip), the rule that solves a k above 0 only after a proven optimum at
k = 0, the row-width guard of the result file, and seven planted faults that the test must catch.

Run with the Python that has OR-Tools:  python tools/ilp_gap_test.py
Exit status 0 when every check passes and every planted fault is caught.
"""
import importlib.util
import itertools
import random
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = (HERE / "ilp_gap.py").read_text(encoding="utf-8")


def load(text, name):
    module = types.ModuleType(name)
    module.__file__ = str(HERE / "ilp_gap.py")
    exec(compile(text, name, "exec"), module.__dict__)
    return module


def hand_checks(m):
    """Supports from the definition, worked by hand (not by the code under test)."""
    cases = [
        # P = a b, gap [0,1], a b a b: occurrences (0,1) and (2,3), disjoint at every level.
        ((1, 2), [1, 2, 1, 2], (0, 1), set(), 2),
        # gap [0,3]: (0,1), (0,3), (2,3); level 0 holds {0, 2}, level 1 {1, 3}: still 2.
        ((1, 2), [1, 2, 1, 2], (0, 3), set(), 2),
        # P = a a in a a a, gap [0,1]: paths 0->1, 0->2, 1->2; 0->1 and 1->2 share position 1 at different levels: 2.
        ((1, 1), [1, 1, 1], (0, 1), set(), 2),
        # same with position 1 masked: only 0->2 is left.
        ((1, 1), [1, 1, 1], (0, 1), {1}, 1),
        # gap [1,1]: a b needs exactly one event between; a x b a x b gives (0,2) and (3,5).
        ((1, 2), [1, 9, 2, 1, 9, 2], (1, 1), set(), 2),
        # gap [1,1] on a b a b: no pair at distance 2 with a then b.
        ((1, 2), [1, 2, 1, 2], (1, 1), set(), 0),
        # single item: its occurrences.
        ((3,), [3, 1, 3, 3], (0, 1), {2}, 2),
    ]
    bad = 0
    for pattern, window, gap, removed, expected in cases:
        got = m.max_flow(pattern, window, gap, frozenset(removed))
        if got != expected:
            bad += 1
            print("  hand check failed: %s in %s gap %s removed %s: %d, expected %d"
                  % (pattern, window, gap, sorted(removed), got, expected))
    return bad, len(cases)


def random_instance(rng, mode, several=False):
    # Two patterns have about twice the candidate positions: shorter windows keep the brute force within reach.
    windows = [[rng.randint(1, 3) for _ in range(rng.randint(4, 5) if several else rng.randint(5, 8))]
               for _ in range(3)]
    gap = (0, rng.choice([1, 2]))
    if several:
        sensitive = [(1, 2), (2, 3)]
    else:
        sensitive = [(1, 2) if rng.random() < 0.6 else (1, 1)]
    base = load(SOURCE, "ilp_gap_reference")  # supports for building the instance only
    sup = min(base.support(p, windows, gap) for p in sensitive)
    if sup < 3:
        return None
    drop = rng.choice([1, 2])
    sigma = sup - drop + 1
    patterns = [(a,) for a in (1, 2, 3)] + [(a, b) for a in (1, 2, 3) for b in (1, 2, 3)]
    watched = [q for q in patterns if q not in sensitive and base.support(q, windows, gap) >= sigma]
    inst = {"mode": mode, "gap": gap, "sigma": sigma, "threshold": sigma, "windows": windows, "sensitive": sensitive,
            "watched": watched, "watched_support": [base.support(q, windows, gap) for q in watched], "r": None}
    if mode == "seq":
        inst["r"] = 1
    return inst


def brute(m, inst, extras):
    """(|R|*, {k: least Lost with at most |R|* + k masks}) by enumerating subsets of the candidates."""
    cand = m.candidates(inst)
    if len(cand) > 14:
        return None
    best_r = None
    for size in range(len(cand) + 1):
        if any(m.evaluate(inst, set(c))[0] for c in itertools.combinations(cand, size)):
            best_r = size
            break
    out = {}
    for k in extras:
        least = None
        for size in range(best_r, min(len(cand), best_r + k) + 1):
            for c in itertools.combinations(cand, size):
                hidden, lost = m.evaluate(inst, set(c))
                if hidden and (least is None or lost < least):
                    least = lost
        out[k] = least
    return best_r, out


def model_answers(m, inst, extras):
    from ortools.sat.python import cp_model
    model, x = m.min_masks_model(inst, cp_model)
    status, obj, _, _, _ = m.solve(model, cp_model, 30, 1)
    if status != "OPTIMAL":
        return None
    r = int(round(obj))
    out = {}
    for k in extras:
        model, xk, _, _ = m.build(inst, cp_model, r + k)
        status, obj, _, _, chosen = m.solve(model, cp_model, 30, 1, None, xk)
        out[k] = int(round(obj)) if status == "OPTIMAL" else None
    return r, out


def design_checks(m):
    """(failures, checks) of the instance selection, the k > 0 rule and the row-width guard, against values set here."""
    rows = [{"window": w, "sensitive_size": h, "carrying": c} for w in ("15", "30", "60") for h in ("1", "5")
            for c in ("5", "10")]
    instances = [{"row": r} for r in rows]
    cases = [
        # (where, skip, kept, skipped): 12 instances, 2 per (window, sensitive_size).
        ({}, {}, 12, 0),
        ({}, {"window": "60", "sensitive_size": "5"}, 10, 2),
        ({"window": "60"}, {"window": "60", "sensitive_size": "5"}, 2, 2),
        ({"sensitive_size": "1"}, {"window": "60", "sensitive_size": "5"}, 6, 0),
        ({}, {"window": "60"}, 8, 4),
    ]
    bad = total = 0
    for where, skip, kept, skipped in cases:
        total += 1
        got, n = m.select(instances, where, skip)
        if (len(got), n) != (kept, skipped) or any(
                all(i["row"][k] == v for k, v in skip.items()) for i in got if skip):
            bad += 1
            print("  selection where %s skip %s: kept %d skipped %d, expected %d and %d"
                  % (where, skip, len(got), n, kept, skipped))
    for k, status, expected in ((0, None, True), (1, "OPTIMAL", True), (2, "OPTIMAL", True), (1, "FEASIBLE", False),
                                (2, "UNKNOWN", False), (1, None, False)):
        total += 1
        if m.solve_further(k, status) != expected:
            bad += 1
            print("  solve_further(%d, %s) is not %s" % (k, status, expected))
    for row, ok in ((["a", "b", "c"], True), (["a", "b"], False), (["a", "b", "c", ""], False)):
        total += 1
        sink = []
        writer = m.RowWriter(types.SimpleNamespace(writerow=sink.append), ["x", "y", "z"])
        try:
            writer.writerow(row)
            accepted = True
        except ValueError:
            accepted = False
        if accepted != ok or sink[0] != ["x", "y", "z"]:
            bad += 1
            print("  row of %d fields under a header of 3: %s" % (len(row), "accepted" if accepted else "refused"))
    return bad, total


KINDS = {}


def compare(m, reference, instances):
    """Disagreements and the number of instances compared."""
    extras = [0, 1, 2]
    bad = compared = 0
    for inst in instances:
        expected = brute(reference, inst, extras)
        if expected is None:
            continue
        compared += 1
        kind = "%s, %d pattern(s)" % (inst["mode"], len(inst["sensitive"]))
        KINDS[kind] = KINDS.get(kind, 0) + 1
        got = model_answers(m, inst, extras)
        if got != expected:
            bad += 1
    return bad, compared


def main():
    rng = random.Random(2026)
    instances = []
    # 25 with one pattern under HIDE-DB, 10 with two patterns under HIDE-DB, 10 with one pattern under HIDE-SEQ, r = 1.
    while len(instances) < 45:
        n = len(instances)
        inst = random_instance(rng, "seq" if n >= 35 else "db", several=25 <= n < 35)
        if inst is not None:
            instances.append(inst)
    reference = load(SOURCE, "ilp_gap_reference")
    failures = 0

    bad, total = hand_checks(reference)
    print("hand-computed supports: %d of %d wrong" % (bad, total))
    failures += bad

    bad, total = design_checks(reference)
    print("instance selection, k > 0 rule, row width: %d of %d wrong" % (bad, total))
    failures += bad

    KINDS.clear()
    bad, compared = compare(reference, reference, instances)
    print("instances compared by kind: %s" % ", ".join("%s: %d" % kv for kv in sorted(KINDS.items())))
    nonzero = sum(1 for inst in instances if (brute(reference, inst, [0]) or (0, {0: 0}))[1][0])
    print("model vs brute force: %d disagreements on %d instances compared (%d with a least Lost above 0)"
          % (bad, compared, nonzero))
    failures += bad
    if compared < 35 or nonzero < 5:
        print("  too few instances compared, or too few with Lost above 0, for the check to say anything")
        failures += 1

    faults = {
        "cut budget sigma instead of sigma - 1": (
            'model.Add(sum(t for terms in cut_terms_by_window for t in terms) <= instance["threshold"] - 1)',
            'model.Add(sum(t for terms in cut_terms_by_window for t in terms) <= instance["threshold"])'),
        "flow ignores the masks": (
            "model.Add(through[v] + xv(s, v[1]) <= 1)", "model.Add(through[v] <= 1)"),
        "gap off by one in the Nettree": (
            "if gmin <= k - i - 1 <= gmax]", "if gmin <= k - i - 1 <= gmax + 1]"),
        "pruning ignores the item count": (
            "worst = max((sum(1 for a in q if a == item) for item in item_at.values()), default=0)",
            "worst = 0"),
    }
    design_faults = {
        "--skip ignored": ("kept = [i for i in chosen if not (skip and all(",
                           "kept = [i for i in chosen if not (False and all("),
        "k above 0 solved after a k = 0 not proven optimal": (
            'return k == 0 or lost0_status == "OPTIMAL"', "return True"),
        "row width not checked": ("if len(row) != self.width:", "if False:"),
    }
    for name, (old, new) in design_faults.items():
        count = SOURCE.count(old)
        if count != 1:
            print("planted fault '%s': the text to replace occurs %d times, expected 1" % (name, count))
            failures += 1
            continue
        bad, total = design_checks(load(SOURCE.replace(old, new), "ilp_gap_fault"))
        print("planted fault '%s': %s (%d of %d design checks fail)" % (name, "caught" if bad else "NOT CAUGHT", bad,
                                                                       total))
        failures += 0 if bad else 1
    for name, (old, new) in faults.items():
        count = SOURCE.count(old)
        if count != 1:
            print("planted fault '%s': the text to replace occurs %d times, expected 1" % (name, count))
            failures += 1
            continue
        planted = load(SOURCE.replace(old, new), "ilp_gap_fault")
        hand_bad, _ = hand_checks(planted) if "Nettree" in name else (0, 0)
        bad, compared = compare(planted, reference, instances)
        caught = bad > 0 or hand_bad > 0
        print("planted fault '%s': %s (%d disagreements on %d compared, %d hand checks)"
              % (name, "caught" if caught else "NOT CAUGHT", bad, compared, hand_bad))
        failures += 0 if caught else 1
    print("FAIL" if failures else "PASS")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

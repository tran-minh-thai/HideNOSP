"""Descriptive summary of the revision experiments that have no table of their own yet.

    python tools/revision_summary.py [--machine=ADMIN-PC]
    python tools/revision_summary.py --self-test

Reads only files of the measuring machine (header line "# host"), and prints:
  gap      ILPGAP + ILPINSTM: distance of every method to the least number of masks and to the least Lost on small
           instances, the least Lost with one and two masks more, and the solver time (preregistration 24.3-24.5)
  planted  SC3 + EXPOSE on the planted databases: the sweep of the repetition ratio (preregistration 26)
  ghost    SC5DEL: Ghost and re-exposure once the masks of each method are deleted (preregistration 25)
  scale    SC6SYN: running time and peak heap against each swept parameter (preregistration 24.5)
  states   DPSTATES: the largest number of states of the exact program on real data
Every block states how many instances it could compare. A key that is missing, repeated or contradictory stops the run.
"""
import csv
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

import report_only

ROOT = Path(__file__).resolve().parent.parent
csv.field_size_limit(1 << 26)


class Bad(Exception):
    pass


def read(path):
    """Header fields of a result file and its rows; a row of another length than the header stops the run."""
    head, lines = {}, []
    with open(path, encoding="utf-8", newline="") as f:
        for line in f:
            if line.startswith("#"):
                key, _, value = line[1:].strip().partition(" ")
                head.setdefault(key, value.strip())
            else:
                lines.append(line)
    rows = list(csv.reader(lines))
    if not rows:
        return head, []
    for r in rows[1:]:
        if len(r) != len(rows[0]):
            raise Bad("%s: a row has %d fields under %d columns" % (path.name, len(r), len(rows[0])))
    return head, [dict(zip(rows[0], r)) for r in rows[1:]]


def files(folder, kind, machine, contains=None):
    out = []
    for path in sorted((ROOT / folder).glob(kind + "_2*.csv")):
        head, rows = read(path)
        if machine and head.get("host", "").upper() != machine.upper():
            continue
        if contains and not (rows and contains in rows[0]["dataset"]):
            continue
        out.append((path, head, rows))
    return out


def option(head, name):
    for part in head.get("options", "").strip("{}").split(", "):
        if part.startswith(name + "="):
            return part[len(name) + 1:]
    return None


def share(n, of):
    return "%d/%d (%.1f%%)" % (n, of, 100 * n / of) if of else "0/0 (nothing to compare)"


def cell_key(row):
    return (row["dataset"].replace("\\", "/"), row["gap"], row["sigma"], row["pattern_kind"], row["instance"])


# ---------------------------------------------------------------------------------------------------------------- gap

def gap_records(instances, methods, solved):
    """instances, methods: {file: rows} of one run each, paired by the run stamp; solved: rows of ILPGAP."""
    inst = {}
    for stamp, rows in instances.items():
        for r in rows:
            key = cell_key(r)
            if key in inst:
                raise Bad("two instance rows for %s" % (key,))
            inst[key] = dict(row=r, methods={}, ilp={})
        by_number = {r["instance"]: inst[cell_key(r)] for r in rows}
        for r in methods[stamp]:
            target = by_number[r["instance"]]["methods"]
            if r["method_key"] in target:
                raise Bad("two rows of %s on instance %s" % (r["method_key"], r["instance"]))
            target[r["method_key"]] = r
    for r in solved:
        key = cell_key(r)
        if key not in inst:
            raise Bad("ILPGAP row without an instance: %s" % (key,))
        if r["k"] in inst[key]["ilp"]:
            raise Bad("two ILPGAP rows for %s, k = %s" % (key, r["k"]))
        inst[key]["ilp"][r["k"]] = r
    return list(inst.values())


def report_gap(records, out):
    """Prints the block and returns {"compared", "groups": (kind, size) -> (method, or None for the instances) -> counts}."""
    groups, result = defaultdict(list), {}
    for x in records:
        if "0" in x["ilp"]:
            groups[x["row"]["mode"], x["row"]["pattern_kind"], x["row"]["sensitive_size"]].append(x)
    out("instances %d, with an ILPGAP row at k = 0: %d" % (len(records), sum(len(g) for g in groups.values())))
    checked = disagree = 0
    for x in records:
        r = x["ilp"].get("0")
        if r and r["rmin_status"] == "OPTIMAL" and r["exact_min_masks"] not in ("",):
            checked += 1
            disagree += int(r["rmin"]) != int(r["exact_min_masks"])
            if r["lost_status"] == "OPTIMAL" and r["exact_best_lost"] != "":
                disagree += int(r["lost"]) != int(r["exact_best_lost"])
    out("integer program against exhaustive search: %d instances with both, %d disagree" % (checked, disagree))
    if disagree or not checked:
        raise Bad("the integer program disagrees with the exhaustive search, or nothing was compared")
    for key in sorted(groups, key=lambda k: (k[0], k[1], int(k[2]))):
        g = groups[key]
        masks_known = [x for x in g if x["ilp"]["0"]["rmin_status"] == "OPTIMAL"]
        lost_known = [x for x in masks_known if x["ilp"]["0"]["lost_status"] == "OPTIMAL"]
        out("== %s, %s items, %s pattern(s): %d instances; least |R| proven on %d, least Lost at that |R| on %d"
            % (key[0], key[1], key[2], len(g), len(masks_known), len(lost_known)))
        counts = result[key[1], int(key[2])] = {None: dict(all=len(g), solved=len(masks_known), lost_solved=len(lost_known))}
        names = sorted({m for x in g for m in x["methods"]}, key=lambda m: (not m.startswith("cut"), m))
        for m in names:
            a = [(int(x["methods"][m]["mask_count"]), int(x["ilp"]["0"]["rmin"])) for x in masks_known
                 if m in x["methods"] and x["methods"][m]["status"] == ""]
            if any(have < least for have, least in a):
                raise Bad("%s uses fewer masks than the proven minimum" % m)
            counts[m] = dict(n=len(a), optimal=sum(h == l for h, l in a), masks=sum(h for h, _ in a),
                             least=sum(l for _, l in a), largest=max((h / l for h, l in a), default=None))
            b = [(int(x["methods"][m]["lost"]), int(x["ilp"]["0"]["lost"])) for x in lost_known
                 if m in x["methods"] and x["methods"][m]["status"] == ""
                 and int(x["methods"][m]["mask_count"]) == int(x["ilp"]["0"]["rmin"])]
            if any(have < least for have, least in b):
                raise Bad("%s loses fewer patterns than the proven minimum at the same |R|" % m)
            counts[m].update(lost_optimal=sum(h == l for h, l in b), lost_excess=sum(h - l for h, l in b), lost_n=len(b))
            out("   %-14s least |R| on %-22s masks %d against %d; at the least |R|, least Lost on %-22s Lost %d against %d"
                % (m, share(sum(h == l for h, l in a), len(a)), sum(h for h, _ in a), sum(l for _, l in a),
                   share(sum(h == l for h, l in b), len(b)), sum(h for h, _ in b), sum(l for _, l in b)))
        trade = [x for x in lost_known if all(x["ilp"].get(k, {}).get("lost_status") == "OPTIMAL" for k in "12")]
        t = [sum(int(x["ilp"][k]["lost"]) for x in trade) for k in "012"]
        zero = sum(int(x["ilp"]["0"]["lost"]) == 0 for x in trade)
        out("   least Lost at |R|*, +1, +2 masks on %d instances (%d already lose none): %d, %d, %d; lower with +1 on %s, with +2 on %s"
            % (len(trade), zero, *t,
               share(sum(int(x["ilp"]["1"]["lost"]) < int(x["ilp"]["0"]["lost"]) for x in trade), len(trade)),
               share(sum(int(x["ilp"]["2"]["lost"]) < int(x["ilp"]["0"]["lost"]) for x in trade), len(trade))))
    out("solver, k = 0, by window length and number of windows")
    shape = defaultdict(list)
    for x in records:
        if "0" in x["ilp"]:
            r = x["ilp"]["0"]
            shape[int(r["window"]), int(r["windows"])].append(r)
    for s in sorted(shape):
        rows = shape[s]
        secs = [float(r["rmin_seconds"] or 0) + float(r["lost_seconds"] or 0) for r in rows]
        out("   length %d, %d windows: %d instances, median %.2f s, longest %.1f s, Lost not proven on %d"
            % (*s, len(rows), st.median(secs), max(secs), sum(r["lost_status"] != "OPTIMAL" for r in rows)))
    return {"compared": checked, "groups": result}


# ------------------------------------------------------------------------------------------------------------ planted

def copies(dataset):
    return int(dataset.rsplit("-c", 1)[1].split(".")[0].split()[0])


def report_planted(sc3, expose, out):
    """Prints the block and returns {"excess": (gap, copies, method) -> largest |R| / |R|* - 1 over the sets,
    "exposed": (gap, copies, published method) -> (patterns still frequent under sup_NO, patterns)}."""
    table = defaultdict(list)
    for _, _, rows in sc3:
        best = {r["sensitive_set"]: r for r in rows if r["method_key"] == "cut-hide-rw-ls"}
        for r in rows:
            if r["status"]:
                raise Bad("planted: a row with status %s" % r["status"])
            ours = best[r["sensitive_set"]]
            table[r["gap"], copies(r["dataset"]), r["method_key"]].append(
                (int(r["mask_count"]), int(r["min_masks"]), float(r["lost_rel"]) - float(ours["lost_rel"])))
    for key in sorted(table):
        v = table[key]
        out("   gap %s c = %d %-16s sets %d, median |R|/|R|* %.3f, largest %.3f, median Lost_rel minus CUT-HIDE %.4f"
            % (*key, len(v), st.median(a / b for a, b, _ in v), max(a / b for a, b, _ in v), st.median(d for *_, d in v)))
    seen = defaultdict(list)
    for _, _, rows in expose:
        for r in rows:
            seen[r["gap"], copies(r["dataset"]), r["method_key"]].append(r)
    for key in sorted(seen):
        rows = seen[key]
        if key[2] == "none":
            ratios = {round(int(r["sup_no_before"]) / int(r["sup_seq_before"]), 6) for r in rows}
            if ratios != {float(key[1])}:
                raise Bad("planted: sup_NO / sup_seq is %s at c = %d" % (ratios, key[1]))
            continue
        out("   gap %s c = %d %-20s still frequent under sup_NO: %s"
            % (*key, share(sum(int(r["sup_no_after"]) >= int(r["sigma"]) for r in rows), len(rows))))
    return {"excess": {k: max(a / b for a, b, _ in v) - 1 for k, v in table.items()},
            "exposed": {k: (sum(int(r["sup_no_after"]) >= int(r["sigma"]) for r in v), len(v))
                        for k, v in seen.items() if k[2] != "none"}}


# -------------------------------------------------------------------------------------------------------------- ghost

def report_ghost(runs, out):
    table = defaultdict(list)
    for _, head, rows in runs:
        if option(head, "sensitiveSize") != "1" or any(r["method_key"].endswith("-deleting") for r in rows):
            continue
        for r in rows:
            if r["status"]:
                table["excluded", r["method_key"]].append(r)
                continue
            if float(r["hf_masked"]) != 0:
                raise Bad("a pattern is not hidden with the masks kept")
            table[option(head, "patternKind"), r["method_key"]].append(r)
    if not table:
        raise Bad("no file of the lot")
    for key in sorted(table):
        v = table[key]
        if key[0] == "excluded":
            out("   excluded %s: %d" % (key[1], len(v)))
            continue
        g = [int(r["ghost_deleted"]) for r in v]
        out("   %-9s %-16s sets %d, sensitive pattern frequent again on %s, Ghost > 0 on %s, median %g, largest %d, total %d"
            % (*key, len(v), share(sum(float(r["hf_deleted"]) > 0 for r in v), len(v)),
               share(sum(x > 0 for x in g), len(g)), st.median(g), max(g), sum(g)))


# -------------------------------------------------------------------------------------------------------------- scale

BASE = {"N": "10000", "L": "50", "size": "5", "gap": "[0,2]", "I": "50", "s": "1.0"}


def point(row):
    p = dict(x.split("=") for x in row["dataset"].split()[1:])
    return dict(p, size=row["sensitive_size"], gap=row["gap"])


def report_scale(runs, out):
    """Prints the block and returns (parameter, value) -> method -> median milliseconds, None when a run did not finish."""
    result = defaultdict(dict)
    cells = defaultdict(lambda: defaultdict(dict))
    points = {}
    for path, _, rows in runs:
        for r in rows:
            p = point(r)
            key = tuple(sorted(p.items()))
            points[key] = p
            spot = cells[key][r["method_key"]]
            tag = (path.name, r["sensitive_set"], r["repetition"])
            if tag in spot and (spot[tag]["total_ms"], spot[tag]["status"]) != (r["total_ms"], r["status"]):
                raise Bad("the steps of one run give two total times: %s" % (tag,))
            spot[tag] = r
    out("points %d" % len(points))
    for name in BASE:
        line = [p for p in points.values() if all(p[k] == BASE[k] for k in BASE if k != name)]
        if len(line) < 2:
            out(" sweep of %s: %d point(s), no sweep around the base point" % (name, len(line)))
            continue
        out(" sweep of %s" % name)
        for p in sorted(line, key=lambda q: [float(x) for x in q[name].strip("[]").split(",")]):
            for m, spot in sorted(cells[tuple(sorted(p.items()))].items()):
                bad = Counter(r["status"] for r in spot.values() if r["status"])
                by_set = defaultdict(list)
                for (_, s, _), r in spot.items():
                    if not r["status"]:
                        by_set[s].append(float(r["total_ms"]))
                result[name, p[name]][m] = st.median(st.median(v) for v in by_set.values()) if by_set and not bad else None
                heap = [float(r["peak_heap_pools_mb"]) for r in spot.values() if not r["status"] and r["peak_heap_pools_mb"]]
                out("   %s = %-7s %-22s sets %d, median %s s, peak heap at most %s MB%s"
                    % (name, p[name], m, len(by_set),
                       "%.3f" % (st.median(st.median(v) for v in by_set.values()) / 1000) if by_set else "-",
                       "%.0f" % max(heap) if heap else "-", ", not finished: %s" % dict(bad) if bad else ""))
    return dict(result)


# ------------------------------------------------------------------------------------------------------------- states

def report_states(rows, out):
    if any(int(r["max_states"]) > int(r["state_bound"]) for r in rows):
        raise Bad("a state count above its bound")
    top = max(rows, key=lambda r: int(r["max_states"]))
    out("   patterns %d, largest state count %s (bound %s; %s, gap %s, pattern %s); median %g; at the bound on %s"
        % (len(rows), top["max_states"], top["state_bound"], top["dataset"], top["gap"], top["pattern"],
           st.median(int(r["max_states"]) for r in rows),
           share(sum(r["max_states"] == r["state_bound"] for r in rows), len(rows))))


# --------------------------------------------------------------------------------------------------------------- main

def self_test():
    inst = dict(instance="0", dataset="d", gap="[0,1]", sigma="3", pattern_kind="distinct", sensitive_size="1", mode="db")
    row = dict(method_key="cut-hide", instance="0", mask_count="2", lost="1", status="")
    ilp = dict(inst, window="15", windows="10", rmin_status="OPTIMAL", rmin="2", rmin_seconds="0.1", lost_status="OPTIMAL",
               lost="1", lost_seconds="0.1", exact_min_masks="2", exact_best_lost="1")
    three = [dict(ilp, k=k, lost=v) for k, v in (("0", "1"), ("1", "0"), ("2", "0"))]

    def run(m=None, solved=None, extra=()):
        lines = []
        report_gap(gap_records({"s": [inst]}, {"s": [dict(row, **(m or {}))] + list(extra)}, solved or three), lines.append)
        return "\n".join(lines)
    text = run()
    cases = [("a sound record", "Lost 1 against 1" in text and "): 1, 0, 0; lower with +1 on 1/1" in text)]

    def stops(name, call):
        try:
            call()
        except (Bad, KeyError):
            cases.append((name, True))
        else:
            cases.append((name, False))
    stops("fewer masks than the minimum", lambda: run(dict(mask_count="1")))
    stops("fewer lost patterns than the minimum", lambda: run(dict(lost="0")))
    stops("a method row twice", lambda: run(extra=[row]))
    stops("a solver row twice", lambda: run(solved=three + [three[0]]))
    stops("a solver row without its instance", lambda: run(solved=three + [dict(three[0], gap="[0,9]")]))
    stops("solver against exhaustive search", lambda: run(solved=[dict(three[0], exact_best_lost="0")]))
    stops("nothing to compare", lambda: run(solved=[dict(three[0], exact_min_masks="", exact_best_lost="")]))
    stops("a state count above its bound", lambda: report_states([dict(max_states="5", state_bound="4")], print))
    step = dict(dataset="zipf N=1 L=50 I=50 s=1.0", gap="[0,2]", sensitive_size="5", method_key="hha", sensitive_set="a",
                repetition="1", step="other", total_ms="5", status="", peak_heap_pools_mb="1")
    stops("two total times in one run", lambda: report_scale([(Path("f"), {}, [step, dict(step, total_ms="6")])], print))
    for name, ok in cases:
        print("%-45s %s" % (name, "ok" if ok else "FAIL"))
    print("self-test: %d/%d" % (sum(ok for _, ok in cases), len(cases)))
    return 0 if all(ok for _, ok in cases) else 1


def gap_of(machine, out):
    """The block "gap" over the files of generation 12, whose exhaustive search has a limit of 600 s."""
    pooled = lambda h: report_only.pooled(option(h, "dataset"))  # noqa: E731 -- protein_sdb1 is never pooled
    inst = {p.name.split("_", 1)[1]: rows for p, h, rows in files("results-invariant", "ILPINST", machine)
            if option(h, "exactTimeLimit") == "600" and pooled(h)}
    meth = {p.name.split("_", 1)[1]: rows for p, h, rows in files("results-invariant", "ILPINSTM", machine)
            if pooled(h)}
    solved = [r for _, h, rows in files("results", "ILPGAP", machine) if pooled(h) for r in rows]
    out("files: %d of instances, %d solver rows" % (len(inst), len(solved)))
    return report_gap(gap_records(inst, meth, solved), out)


def planted_of(machine, out):
    return report_planted(files("results-invariant", "SC3", machine, "planted"),
                          files("results-invariant", "EXPOSE", machine, "planted"), out)


def scale_of(machine, out):
    return report_scale(files("results", "SC6SYN", machine), out)


def main(argv):
    if "--self-test" in argv:
        return self_test()
    machine = next((a.split("=", 1)[1] for a in argv if a.startswith("--machine=")), "ADMIN-PC")
    print("machine %s" % machine)
    print("=== gap")
    gap_of(machine, print)
    print("=== planted")
    planted_of(machine, print)
    print("=== ghost")
    report_ghost(files("results-invariant", "SC5DEL", machine), print)
    print("=== scale")
    scale_of(machine, print)
    print("=== states")
    report_states([r for _, _, rows in files("results-invariant", "DPSTATES", None) for r in rows], print)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Bad as e:
        sys.exit("stopped: %s" % e)

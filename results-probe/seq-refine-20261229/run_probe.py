# SPDX-License-Identifier: MIT
"""Feasibility probe: SC4Z on the five-pattern cells with the methods cut-hide and cut-hide-refine.

    python results-probe/seq-refine-20261229/run_probe.py [--new] [--jobs=N]

Reads the options of every official five-pattern SC4Z file of the measuring machine (results-invariant/), keeps one
per cell, replaces the machine and the methods, and runs each cell through tools/run.py --probe. Without --new, the
cells of the main datasets; with --new, those of the datasets added in the revision. Writes commands_<set>.txt, one
log per cell, and a line per cell to cells_<set>.tsv (exit code, seconds). A cell with a log ending in "exit 0" is
skipped, so the same command resumes.
"""
import concurrent.futures
import glob
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import sc3_commands  # noqa: E402

NEW = ("hospital_billing", "road_fines", "bpi2017", "foursquare_nyc")
METHODS = "cut-hide,cut-hide-refine"
START = threading.Lock()


def cells(new):
    out = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "results-invariant", "SC4Z_*ADMIN-PC*.csv"))):
        with open(path, encoding="utf-8", newline="") as f:
            line = next((l for l in f if l.startswith("# options ")), None)
        options = sc3_commands.parse_options(line.strip())
        if options.get("sensitiveSize") != "5" or any(n in options["dataset"] for n in NEW) != new:
            continue
        options = dict(options, machine="dev", methods=METHODS)
        key = tuple(options[k] for k in ("dataset", "sigma", "gmin", "gmax", "patternKind"))
        out[key] = options
    return out


def run(item):
    name, options, logs = item
    log = os.path.join(logs, name + ".log")
    if os.path.exists(log) and open(log, encoding="utf-8").read().rstrip().endswith("exit 0"):
        return name, 0, 0.0, "skipped"
    command = [sys.executable, os.path.join(ROOT, "tools", "run.py"), "--probe", "--no-build", "--jvm=-Xmx8g", "SC4Z"] \
        + ["--%s=%s" % kv for kv in options.items()]
    with START:                      # two runs started in the same millisecond would claim the same file name
        time.sleep(1.5)
    start = time.time()
    with open(log, "w", encoding="utf-8") as out:
        out.write(" ".join(command[1:]).replace(ROOT + os.sep, "") + "\n")
        out.flush()
        code = subprocess.run(command, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT).returncode
        out.write("\nexit %d\n" % code)
    return name, code, time.time() - start, "ran"


def main(argv):
    new = "--new" in argv
    jobs = next((int(a.split("=")[1]) for a in argv if a.startswith("--jobs=")), 4)
    label = "new" if new else "main"
    logs = os.path.join(HERE, "logs_" + label)
    os.makedirs(logs, exist_ok=True)
    todo = []
    for key, options in sorted(cells(new).items()):
        name = "%s_s%s_g%s-%s_%s" % (os.path.basename(key[0]).replace(".txt", ""), key[1], key[2], key[3], key[4])
        todo.append((name, options, logs))
    print("%d cells (%s)" % (len(todo), label), flush=True)
    failed = 0
    with open(os.path.join(HERE, "cells_%s.tsv" % label), "a", encoding="utf-8") as table, \
            concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        for name, code, seconds, what in pool.map(run, todo):
            table.write("%s\t%d\t%.0f\t%s\n" % (name, code, seconds, what))
            table.flush()
            print("%s exit %d %.0f s %s" % (name, code, seconds, what), flush=True)
            failed += code != 0
    print("%d cells, %d failed" % (len(todo), failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

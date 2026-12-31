"""Probe: cells 28-54 of g12-ilpinst on the development machine with a 30 s cap (estimate only)."""
import json, subprocess, sys, time, csv, collections, glob, os
repo, cells_json, log = sys.argv[1], sys.argv[2], sys.argv[3]
cells = json.load(open(cells_json))
with open(log, "a") as out:
    for index, options in cells:
        if index == 27:
            continue
        o = dict(options)
        o["exactTimeLimit"] = "30"
        before = set(glob.glob(os.path.join(repo, "results-probe", "ILPINST_*.csv")))
        cmd = [sys.executable, "tools/run.py", "--probe", "--jvm=-Xmx8g", "ILPINST", "--machine=probe"] + \
              ["--%s=%s" % kv for kv in o.items()]
        t = time.time()
        r = subprocess.run(cmd, cwd=repo, capture_output=True, text=True)
        wall = time.time() - t
        line = next((l for l in r.stdout.splitlines() if l.startswith("exhaustive search on")), "no summary line")
        new = sorted(set(glob.glob(os.path.join(repo, "results-probe", "ILPINST_*.csv"))) - before)
        counts = collections.Counter()
        if new:
            rows = list(csv.reader(l for l in open(new[-1]) if not l.startswith("#")))
            h = rows[0]
            for x in rows[1:]:
                s = x[h.index("exact_status")]
                counts["S=" + x[h.index("sensitive_size")] + " " + ("solved" if x[h.index("exact_min_masks")] else
                        "skipped" if x[h.index("status")] else s.split(":")[0])] += 1
        out.write("cell %d exit %d wall %.0f s | %s | %s\n" % (index, r.returncode, wall, line, dict(sorted(counts.items()))))
        out.flush()

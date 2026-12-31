"""Probe: sensitivity of the exhaustive-search time limit of ILPINST (development machine, estimate only)."""
import json, subprocess, sys, time, csv, collections, glob, os
repo, jobs_json, log, wait_for = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
while subprocess.run(["ps", "-p", wait_for], capture_output=True).returncode == 0:
    time.sleep(30)
with open(log, "a") as out:
    out.write("start %s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
    for part, index, cap, options in json.load(open(jobs_json)):
        o = dict(options)
        o["exactTimeLimit"] = cap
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
        out.write("%s cell %d cap %s exit %d wall %.0f s | %s | %s | %s\n" % (part, index, cap, r.returncode, wall, line,
                  dict(sorted(counts.items())), os.path.basename(new[-1]) if new else "no file"))
        out.flush()
    out.write("end %s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))

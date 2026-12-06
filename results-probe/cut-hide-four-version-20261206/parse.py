# SPDX-License-Identifier: MIT
"""Parse the four-version interleaved probe logs: per dataset and method, method seconds summed over the sets, the
mean of the two rounds per version, the speed-up of each step (A/B, B/C, C/D) and in all (A/D), and whether masks
and Lost agree with version A on every set. Usage: python parse_ab4.py <logs directory>"""
import re, glob, collections, statistics, sys
D = sys.argv[1]
pat = re.compile(r"^set (\d+)\s+(.*?)\s+\|R\|\s+(\d+)\s+lost\s+(\d+).*?\s([\d.]+) s\s*$")
t = collections.defaultdict(float); counts = {}; nsets = collections.Counter(); total = collections.defaultdict(list)
for f in sorted(glob.glob(D + '/*.log')):
    ds, v, rnd = re.match(r".*/(.+)_([ABCD])_r(\d)\.log", f).groups()
    for line in open(f):
        m = pat.match(line.strip())
        if m:
            meth = 'rw-ls' if 'local search' in m.group(2) else ('rw' if 'adaptive weight' in m.group(2) else 'cut-hide')
            t[(ds, meth, v, rnd)] += float(m.group(5))
            counts[(ds, meth, m.group(1), rnd, v)] = (m.group(3), m.group(4))
            if v == 'A' and rnd == '1':
                nsets[(ds, meth)] += 1
        m = re.search(r"done in ([\d.]+) s", line)
        if m:
            total[(ds, v)].append(float(m.group(1)))
ref = [k for k in counts if k[4] == 'A']
for v in 'BCD':
    same = sum(1 for k in ref if counts.get(k[:4] + (v,)) == counts[k])
    print("masks and Lost of %s equal to A on %d/%d (set, method, round)" % (v, same, len(ref)))
print("%-17s %-9s %7s %7s %7s %7s   %5s %5s %5s %6s %4s" % ("dataset", "method", "A", "B", "C", "D", "A/B", "B/C", "C/D", "A/D", "sets"))
names = sorted({k[0] for k in t})
for ds in names:
    for meth in ('cut-hide', 'rw', 'rw-ls'):
        mean = {v: statistics.mean([t[(ds, meth, v, r)] for r in '12']) for v in 'ABCD'}
        if not any(mean.values()):
            continue
        q = lambda a, b: "%5.2f" % (mean[a] / mean[b]) if mean[b] > 0 else "  -  "
        print("%-17s %-9s %7.1f %7.1f %7.1f %7.1f   %s %s %s %6s %4d" % (ds, meth, mean['A'], mean['B'], mean['C'],
              mean['D'], q('A', 'B'), q('B', 'C'), q('C', 'D'), q('A', 'D').strip(), nsets[(ds, meth)]))
print("rounds disagree by more than 5% on a method sum above 1 s:")
for (ds, meth, v, r), x in sorted(t.items()):
    if r == '1':
        y = t[(ds, meth, v, '2')]
        if max(x, y) > 1 and abs(x - y) / max(x, y) > 0.05:
            print("  %s %s %s: %.1f vs %.1f" % (ds, meth, v, x, y))
print("total run time per version (s, mean of rounds, mining and evaluation included):")
for ds in names:
    print("  %-17s " % ds + "  ".join("%s %.1f" % (v, statistics.mean(total[(ds, v)])) for v in 'ABCD' if total[(ds, v)]))

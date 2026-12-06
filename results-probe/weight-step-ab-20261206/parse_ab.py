# SPDX-License-Identifier: MIT
"""Parse the interleaved old-versus-new probe logs: per dataset and method, summed method seconds per round and whether masks and Lost agree. Usage: python parse_ab.py <logs directory>"""
import re, glob, collections, statistics, sys
D=sys.argv[1]
pat=re.compile(r"^set (\d+)\s+(.*?)\s+\|R\|\s+(\d+)\s+lost\s+(\d+).*?\s([\d.]+) s\s*$")
t=collections.defaultdict(float); n=collections.Counter(); counts={}
for f in sorted(glob.glob(D+'/*.log')):
    ds,which,rnd=re.match(r".*/(.+)_(old|new)_r(\d)\.log",f).groups()
    for line in open(f):
        m=pat.match(line.strip())
        if not m: continue
        name=m.group(2); meth='rw-ls' if 'local search' in name else ('rw' if 'adaptive weight' in name else 'greedy')
        t[(ds,meth,which,rnd)]+=float(m.group(5)); n[(ds,meth,which,rnd)]+=1
        k=(ds,meth,m.group(1),rnd); counts.setdefault((k,which),(m.group(3),m.group(4)))
same=sum(1 for (k,w),v in counts.items() if w=='old' and counts.get((k,'new'))==v); tot=sum(1 for (k,w) in counts if w=='old')
print(f'masks/Lost identical old vs new on {same}/{tot} (set, method, round)')
print(f"{'dataset':18s}{'method':8s}{'old r1':>8s}{'old r2':>8s}{'new r1':>8s}{'new r2':>8s}{'old/new':>9s}  sets")
for ds in ['road_fines','hospital_billing','msnbc','bible','dna_mt745584']:
    for meth in ['greedy','rw','rw-ls']:
        v=[t[(ds,meth,w,r)] for w in ('old','new') for r in ('1','2')]
        if not any(v): continue
        o=statistics.mean(v[:2]); nw=statistics.mean(v[2:])
        print(f"{ds:18s}{meth:8s}"+''.join(f"{x:8.1f}" for x in v)+f"{(o/nw if nw else float('nan')):9.2f}  {n[(ds,meth,'old','1')]}")

"""Compare the superseded SC6 timing files with the SC6STEPS files of batch g10-steps, instance by instance.

Run from the repository root after a git fetch: python3 results-probe/timing-lot-overlap-20261229/compare.py
Reads both sides from git (main and origin/campaign-admin-pc-g10); writes nothing.
"""
import subprocess,csv,sys,re,collections,statistics as st
csv.field_size_limit(sys.maxsize)
def rows(ref,pat):
    for f in subprocess.run(['git','ls-tree','-r','--name-only',ref],capture_output=True,text=True).stdout.split('\n'):
        if re.search(pat,f):
            t=subprocess.run(['git','show',f'{ref}:{f}'],capture_output=True,text=True,errors='replace').stdout
            head=t[:4000]; nec='closure=necessary' in head
            if '# mode HIDE_SEQ' in head: continue  # HIDE-SEQ cells share the key columns with HIDE-DB cells
            for r in csv.DictReader(l for l in t.splitlines() if not l.startswith('#')):
                r['nec']=nec; r['f']=f; yield r
K=lambda r:(r['dataset'].split('/')[-1],r['gap'].replace(' ',''),r['sigma'],r['pattern_kind'],r['sensitive_size'],r['sensitive_set'],r['method_key'])
A={}; 
for r in rows('main',r'superseded/g10-cut-hide-retimed/SC6_2'):
    if r['nec'] and r['wall_ms_mean']: A.setdefault(K(r),[]).append((float(r['wall_ms_mean']),r['mask_count'],r['lost']))
B=collections.defaultdict(dict); cnt={}
modes=collections.Counter()
for r in rows('origin/campaign-admin-pc-g10',r'^results/SC6STEPS_202612'):
    if r['step']=='total' or r['step']:
        if r['total_ms'] or r['step']=='total':
            B[K(r)][(r['f'],r['repetition'])]=float(r['total_ms'] or r['wall_ms']); cnt.setdefault(K(r),set()).add((r['mask_count'],r['lost']))
g=collections.defaultdict(list);eq=collections.Counter();mism=0
for k,v in A.items():
    if k in B:
        s=st.median(B[k].values()); g[k[6]].append((v[0][0],s))
        eq[k[6]]+= (v[0][1],v[0][2]) in cnt[k]
print('SC6 keys',len(A),'joined',sum(map(len,g.values())),'files per key',collections.Counter(len({f for f,_ in x}) for x in B.values()))
for m,p in sorted(g.items()):
    q=sorted(b/a for a,b in p if a>0); n=len(q)
    print(f"{m:18} n={n:4} same |R|,Lost={eq[m]:4} old median ms={st.median(a for a,_ in p):9.2f} steps median ms={st.median(b for _,b in p):9.2f} ratio p10={q[n//10]:.2f} med={st.median(q):.2f} p90={q[9*n//10]:.2f}")
    f=[b/a for a,b in p if a>=20]
    if f and len(f)<n: print(' '*18,f"  old>=20 ms: n={len(f)} med ratio={st.median(f):.2f}")

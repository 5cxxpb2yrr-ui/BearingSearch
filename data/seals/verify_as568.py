"""Integrity checks for as568_raw.txt. Fails loudly on any inconsistency; used by CI before data is bundled."""
import sys
CS = lambda d: 0.040 if d==1 else 0.050 if d==2 else 0.060 if d==3 else 0.070 if d<=50 else 0.103 if d<200 else 0.139 if d<300 else 0.210 if d<400 else 0.275
CSMM = {0.040:1.02,0.050:1.27,0.060:1.52,0.070:1.78,0.103:2.62,0.139:3.53,0.210:5.33,0.275:6.99}
CSTOL = {0.040:.003,0.050:.003,0.060:.003,0.070:.003,0.103:.003,0.139:.004,0.210:.005,0.275:.006}
rows=[]
for ln in open(__file__.replace('verify_as568.py','as568_raw.txt')):
    if ln.startswith('#') or not ln.strip(): continue
    d,i,t,m=ln.split(); rows.append((int(d),float(i),float(t),float(m)))
errs=[]
seen=set()
for d,i,t,m in rows:
    if d in seen: errs.append(f'-{d:03d} duplicated')
    seen.add(d)
    if abs(i*25.4-m)>0.0105: errs.append(f'-{d:03d} mm {m} != inch {i}*25.4={i*25.4:.3f}')
# monotonic ID and non-decreasing tolerance within each cross-section series
def series(d): return 0 if d<100 else d//100
for s in sorted({series(d) for d,*_ in rows}):
    sub=[r for r in rows if series(r[0])==s]
    for a,b in zip(sub,sub[1:]):
        if b[1]<=a[1]: errs.append(f'-{b[0]:03d} ID not increasing')
        if b[2]<a[2]: errs.append(f'-{b[0]:03d} tolerance decreases')
# counts per the standard's stated ranges
rng={'0xx':(1,50),'1xx':(102,178),'2xx':(201,284),'3xx':(309,395),'4xx':(425,475)}
have={d for d,*_ in rows}
for k,(a,b) in rng.items():
    exp=set(range(a,b+1)); miss=exp-have
    if miss: errs.append(f'{k} missing {sorted(miss)[:5]}...')
extra=have-set().union(*[set(range(a,b+1)) for a,b in rng.values()])
if extra: errs.append(f'rows outside stated ranges: {sorted(extra)}')
# independent spot checks gathered from five other sites (inch ID, mm ID)
spot={4:(0.070,1.78),14:(0.489,12.42),24:(1.114,28.30),28:(1.364,34.65),40:(2.864,72.75),44:(3.739,94.97),48:(4.739,120.37),
      114:(0.612,15.54),228:(2.234,56.74),280:(13.984,355.19),281:(14.984,380.59),282:(15.955,405.26),283:(16.955,430.66),284:(17.955,456.06),276:(10.984,278.99),277:(11.484,291.69),278:(11.984,304.39),279:(12.984,329.79)}
byd={d:(i,m) for d,i,t,m in rows}
for d,(i,m) in spot.items():
    if byd.get(d)!=(i,m): errs.append(f'spot check -{d:03d}: have {byd.get(d)} expected {(i,m)}')
print(f'{len(rows)} rows; spot checks {len(spot)}; errors {len(errs)}')
for e in errs: print(' ',e)
sys.exit(1 if errs else 0)

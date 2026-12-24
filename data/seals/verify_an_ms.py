"""Verify the AN6227B/AN6230B -> MS28775 -> AS568 mapping against the verified AS568 table. Exits 1 on any inconsistency."""
import sys, os
here=os.path.dirname(os.path.abspath(__file__))
as568={}
for ln in open(os.path.join(here,'as568_raw.txt')):
    if ln.startswith('#') or not ln.strip(): continue
    d,i,t,m=ln.split(); as568[int(d)]=(float(i),float(t),float(m))
WIDTH=lambda d:(1/16 if d<=50 else 3/32 if d<200 else 1/8 if d<300 else 3/16 if d<400 else 1/4)
CS=lambda d:0.070 if d<=50 else 0.103 if d<200 else 0.139 if d<300 else 0.210 if d<400 else 0.275
rows=[]
for ln in open(os.path.join(here,'an_ms_raw.txt')):
    if ln.startswith('#') or not ln.strip(): continue
    s,n,ms,nid=ln.split(); rows.append((s,int(n),int(ms),float(nid)))
errs=[]
for s,n,ms,nid in rows:
    if ms not in as568: errs.append(f'AN{s}-{n}: MS28775-{ms:03d} is not an AS568 size in the verified table'); continue
    aid=as568[ms][0]; gap=nid-aid
    if not (0 < gap <= 0.030): errs.append(f'AN{s}-{n} -> -{ms:03d}: nominal ID {nid} vs actual {aid} (gap {gap:.3f})')
    # nominal OD (ID + 2*nominal width) must be within 0.035" of actual OD (ID + 2*CS)
    if abs((nid+2*WIDTH(ms))-(aid+2*CS(ms)))>0.035: errs.append(f'AN{s}-{n} -> -{ms:03d}: nominal OD inconsistent')
for s in ('6227B','6230B'):
    ns=[n for ss,n,_,_ in rows if ss==s]
    if ns!=list(range(1,len(ns)+1)): errs.append(f'AN{s} numbering not contiguous from 1')
    mss=[ms for ss,_,ms,_ in rows if ss==s]
    if len(set(mss))!=len(mss): errs.append(f'AN{s} maps two numbers to one MS dash')
    if any(b<=a for a,b in zip(mss,mss[1:])): errs.append(f'AN{s} MS dash not increasing')
by={(s,n):ms for s,n,ms,_ in rows}
if len([1 for s,*_ in rows if s=='6227B'])!=52 or len([1 for s,*_ in rows if s=='6230B'])!=52: errs.append('expected 52 sizes per series in the catalogs checked')
# Independent spot checks from Aircraft Spruce, the Lockheed Service News 1976 and the Aviall/Boeing catalog
spot={('6227B',1):6,('6227B',2):7,('6227B',6):11,('6227B',7):12,('6227B',8):110,('6227B',12):114,('6227B',14):116,('6227B',15):210,('6227B',19):214,('6227B',23):218,('6227B',27):222,
      ('6227B',28):325,('6227B',30):327,('6227B',36):333,('6227B',38):335,('6227B',43):340,('6227B',45):342,('6227B',46):343,('6227B',50):347,('6227B',52):349,
      ('6230B',1):223,('6230B',2):224,('6230B',6):228,('6230B',9):231,('6230B',10):232,('6230B',13):235,('6230B',26):248,('6230B',28):250,('6230B',32):254,('6230B',43):265,('6230B',50):272,('6230B',51):273,('6230B',52):274}
for k,v in spot.items():
    if by.get(k)!=v: errs.append(f'spot check AN{k[0]}-{k[1]}: have {by.get(k)} expected {v}')
print(f'{len(rows)} AN rows; spot checks {len(spot)}; errors {len(errs)}')
for e in errs: print(' ',e)
sys.exit(1 if errs else 0)

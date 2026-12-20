"""Run in the extracted program folder with Python 3 standard library. No writes."""
import csv,math,statistics,sys
from pathlib import Path
from collections import Counter
if not __debug__:raise ValueError('Do not run in optimized mode')
path=Path(sys.argv[1]) if len(sys.argv)>1 else Path.cwd()
R=path/'results'
def load(name):
 with (R/(name+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def index(name,*keys):
 a=load(name);b={tuple(t[x]for x in keys):t for t in a};assert len(b)==len(a);return b
tests=Counter();errors=[]
def near(g,obs,expected):
 diff=abs(float(obs)-float(expected));assert diff<=1e-9,(g,obs,expected);errors.append(diff);tests[g]+=1
def exact(g,obs,expected):
 assert obs==expected,(g,obs,expected);tests[g]+=1
q=statistics.NormalDist().inv_cdf
cfg={x['scenario']:x for x in load('scenarios')}
assert len(cfg)==16 and sum(int(x['rows']) for x in cfg.values())==18010000
means=index('summary','scenario','method')
assert len(means)==1801
for case,cc in cfg.items():
 n=int(cc['n']);p=n*(n-1)//2
 exact('data',p,int(cc['pairs']))
 exact('data',sum(s==case for s,_ in means),int(cc['methods']))
 exact('data',int(cc['rows']),int(cc['reps'])*int(cc['methods']))
 for c,key in means:
  if c!=case:continue
  t=means[c,key]
  assert 0<=float(t['acc'])<=100 and 0<=float(t['tie'])<=100 and 0<=float(t['move'])<=n-1
  exact('score-missing',t['mae']=='NA',t['aggregation']=='Borda')
def avg(c,m,metric):return float(means[c,m][metric])
def full(c):return 'R12' if c.startswith('ext') else 'R15'
def mean_d(x,case,metric,test):
 def d(k):
  a,b=k.split('_');return avg(case,full(case) if a=='full' else a,metric)-avg(case,full(case) if b=='full' else b,metric)
 return (d('A10_H10')-d('A5_H5')) if test=='interaction' else d(test)
def check(f,row,diff,family):
 near(f,row['mean'],diff)
 exact(f,int(row['family']),family)
 se=float(row['mcse']);near(f,row['hw'],q(.975)*se)
 hw=q(1-.025/family)*se;near(f,row['upper'],diff+hw);near(f,row['lower'],diff-hw)
 assert se>=0
hw={'acc':[],'move':[]}
for f in ('contrasts','single','stress','factors'):
 a=load(f);exact('count',len(a),{'contrasts':96,'single':96,'stress':126,'factors':288}[f])
 for r in a:
  m=r['metric']
  if f=='stress':
   c={'2':'bias2','4':'base','8':'bias8'}[r['bias']]
   def convert(k):return 'S'+r['extra'] if k=='R15' and r['extra']!='0' else k
   check(f,r,avg(c,convert(r['left']),m)-avg(c,convert(r['right']),m),63)
  elif f=='factors':
   c=r['scenario'];key=r['test']
   check(f,r,mean_d(r,c,m,key),3 if key in ('A10_H10','A5_H5','interaction') else 6)
  else:
   c=r['scenario']
   check(f,r,avg(c,r['left'],m)-avg(c,r['right'],m),3 if f=='single' else 9 if c.startswith('ext') else 39)
   if f=='contrasts' and not c.startswith('ext'):hw[m].append(float(r['hw']))
for m,v in hw.items():assert len(v)==39 and max(v)<={'acc':.1,'move':.02}[m]
print('Main individual 95% half-width maxima:',*(str(m)+'='+str(max(v)) for m,v in hw.items()))
levels=index('levels','scenario','design','method')
assert len(levels)==2286
for (c,design,key),r in levels.items():
 ref=full(c) if key[0]=='R' or design!='within' else 'raw'
 exact('reference',r['reference'],ref)
 unit=int(cfg[c]['pairs'])/100
 loss=unit*(avg(c,ref,'acc')-avg(c,key,'acc'));near('loss',r['loss'],loss)
 fam=68 if c.startswith('ext') else 71
 exact('multiplier',int(r['family']),fam)
 se=float(r['se'])
 near('bounds',r['upper'],loss+q(1-.05/fam)*se)
 near('bounds',r['one_lower'],loss-q(1-.05/fam)*se)
 near('bounds',r['across'],loss+q(1-.05/fam/(3 if c.startswith('ext') else 13))*se)
 assert se>=0
minimum=index('minimum','scenario','design','type','correction','tol')
assert len(minimum)==768
gaps=0
for (c,d,k,col,tol),r in minimum.items():
 opts=sorted((int(x[1:]),float(v[col])<=int(tol))for (s,z,x),v in levels.items() if (c,d,k)==(s,z,x[0]))
 exact('range',[a for a,b in opts],list(range(1,int(full(c)[1:])+1)) if k=='R' else list(range(2,21)))
 first=next((str(a)for a,b in opts if b),'NA')
 always=next((str(a)for i,(a,b)in enumerate(opts) if all(y for x,y in opts[i:])),'NA')
 exact('first',r['first'],first);exact('stable',r['sustained'],always)
 gaps+=int(first!=always)
print('First vs sustained differ:',gaps,'of',len(minimum),'settings (including repeated correction or reference choices)')
assert round(avg('base','H9','acc'),2)==95.81
for k,d,tol,res in [('R','within','2','8'),('H','within','2','9'),('B','within','2','7'),('A','within','2','6'),('B','within','1','10'),('B','all_R15','1','11')]:
 exact('trial',minimum['base',d,k,'upper',tol]['first'],res)
for i in ['R7','R8','B9','B10','B11','H9']:
 print(i,'within / vs full upper',*(round(float(levels['base',des,i]['upper']),6)for des in ['within','all_R15']))
print('PASS',sum(tests.values()),'cross-table assertions. Max numerical error:',max(errors))
print(dict(tests))

for des,m1,m2 in [('within','7','7'),('all_R15','5','7')]:
 x=minimum['halo5',des,'H','upper','3'];assert (x['first'],x['sustained'])==(m1,m2)
print('halo5 (tol 3) compared with raw first/sustained 7/7; with R15 5/7')
assert float(levels['halo5','all_R15','H6']['one_lower'])<3<float(levels['halo5','all_R15','H6']['upper'])
study=[s for s in cfg if not s.startswith('ext')];assert len(study)==13
for c in study:
 for k in ('A5','H10'):
  for rr in load('contrasts'):
   if (rr['scenario'],rr['left'],rr['right'])==(c,'R15',k):
    assert (float(rr['lower'])>0 if rr['metric']=='acc' else float(rr['upper'])<0)
 assert float(levels[c,'within','R10']['across'])<=2
 assert avg(c,'R14','acc')==avg(c,'R15','acc')
t=[int(minimum[c,'within','R','across','2']['first']) for c in study]
print('Team scenarios: full leads both metrics when rank-extra=0; R14 and R15 accuracy equal. R minimum pooled range',min(t),max(t))
assert (min(t),max(t))==(6,10)
for c in ['base','bias2','bias8']:
 print(c,'R15,H10,A5 movement',*(round(avg(c,m,'move'),6) for m in ['R15','H10','A5']))
for c in ['ext4','ext8','ext16']:
 print(c,'accuracy R12,H10,A5',*(round(avg(c,m,'acc'),6) for m in ['R12','H10','A5']))

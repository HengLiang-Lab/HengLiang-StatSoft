"""Check work-level synthetic peer assessment tables. No writes and no network."""
import argparse, csv, hashlib, json, math
from pathlib import Path

def audit(path,works,ballot):
    if works<3 or ballot not in (works-1,works):raise ValueError('expected ballot size n or n-1')
    seen={}; truth={};groups=set();count=0
    with path.open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.reader(stream,strict=True)
        if next(reader,None)!='case_id rep method work truth panel1 panel2'.split():raise ValueError('invalid header')
        for row in reader:
            line=reader.line_num
            if len(row)!=7 or not all(x.strip() for x in row):raise ValueError(f'blank or missing field at line {line}')
            case,rep,method,w,t,x,y=row
            try:rep,w=int(rep),int(w); t,x,y=map(float,(t,x,y))
            except ValueError:raise ValueError(f'invalid numeric field at line {line}') from None
            if not case.strip() or case.strip()!=case or method.strip()!=method or rep<1 or w not in range(1,works+1) or method[0] not in 'AHR':raise ValueError(f'invalid key at line {line}')
            g=case,rep,method;key=(*g,w)
            if key in seen:raise ValueError(f'duplicate key at lines {seen[key]} and {line}')
            seen[key]=line;groups.add(g)
            lo,hi=(0,ballot-1) if method.startswith('R') else (20,100)
            if not (20<=t<=100 and lo<=x<=hi and lo<=y<=hi):raise ValueError(f'out of range at line {line}')
            if abs(truth.setdefault((case,rep,w),t)-t)>1e-10:raise ValueError(f'truth mismatch at line {line}')
            count+=1
    if not count:raise ValueError('no data')
    for g in sorted(groups):
        if not all((*g,j) in seen for j in range(1,works+1)):raise ValueError('incomplete work set for group at line '+str(next(l for k,l in seen.items() if k[:3]==g)))
    return dict(rows=count,groups=len(groups),works=works,ballot=ballot)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('path',type=Path)
    p.add_argument('--works',type=int,required=True)
    p.add_argument('--ballot',type=int,required=True)
    a=p.parse_args();result={}
    try:
        result['sha256']=hashlib.sha256(a.path.read_bytes()).hexdigest()
        result.update(audit(a.path,a.works,a.ballot))
    except (ValueError,OSError,csv.Error) as e:
        print(json.dumps(dict(result,status='STOP',error=str(e) if not isinstance(e,OSError) else 'unreadable file')))
        raise SystemExit(2)
    print(json.dumps(dict(result,status='PASS')))

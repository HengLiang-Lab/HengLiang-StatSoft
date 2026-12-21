from pathlib import Path
import csv, json, sys, math
def rows(p):
    with p.open('r',encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def assemble(out):
    def table(name):return rows(out/(name+'.csv'))
    summary={(r['scenario'],r['method']):r for r in table('summary')}
    def vals(row,keys):return [None if row[k]=='NA' else float(row[k]) for k in keys.split()]
    levels={'within':{},'all_R15':{}}
    for r in table('levels'):
        if r['scenario']!='base':continue
        x=summary['base',r['method']]
        levels[r['design']][r['method']]=vals(x,'acc move tie')+vals(r,'loss se upper')+vals(x,'mae')+vals(r,'one_lower')
    grid={}
    stress=table('stress')
    for b,case in [(2,'bias2'),(4,'base'),(8,'bias8')]:
        for j in range(7):
            keys=['A5','H10','R15' if j==0 else 'S'+str(j)]
            vs={k:[float(summary[case,key][k]) for key in keys] for k in ['acc','move','tie']}
            rr=[r for r in stress if int(r['bias'])==b and int(r['extra'])==j]
            tests=[[['A5','H10','R15'].index(r[t]) for t in ['left','right']]+[['acc','move'].index(r['metric'])]+vals(r,'mean lower upper mcse') for r in rr]
            for i,w in enumerate(['aw','mw']):
                tt=[t for t in tests if t[2]==i]
                assert len(tt)==3
                win=[p for p in range(3) if all((x[4]>0 if (x[0]==p)==(i==0) else x[5]<0) for x in tt if p in x[:2])]
                vs[w]=('precision' if any(float(x['hw'])>[.1,.02][i] for x in rr if x['metric']==['acc','move'][i]) else (win[0] if win else 'unclear'))
            vs['tests']=tests
            grid[f'{b}_{j}']=vs
    interact=[vals(r,'mean lower upper mcse') for r in table('factors') if r['scenario']=='base' and r['metric']=='acc'][:3]
    conf=dict(kind='peer',n=16,judges=40,sizes=[1,2,3,4]*4,weight='group',mu=70,sd=5,rho=.5,shape='normal',noise=4,bias=4,halo=0,rankNoise=0,rankInput='raw',h=10,a=5,cols=4,pair='AB',reps=10000,seed=17012027)
    paired={r['left']+'/'+r['right']:vals(r,'se_acc se_move') for r in table('paired')}
    assert len(paired)==1577
    return dict(paired=paired,diagnostic={},config=conf,engine='Python PCG64 + R',grid=grid,levels=levels,interact=interact,refs={'raw':vals(summary['base','raw'],'acc move tie mae')})
def build(out,root):
    data=assemble(out)
    f=lambda name:(root/name).read_text('utf8')
    scenario=(out/'scenarios.csv')
    if scenario.exists():
        row=next(t for t in rows(scenario) if t['scenario']=='base')
        data['diagnostic']=dict(mean=float(row['mean']),sd=float(row['actual_sd']),redraw=int(row['redrawn']),clipped=int(row['clipped']),observations=int(row['observations']))
    return f('app.template').replace("DECISIONS_SOURCE",f('decision.cjs')).replace("CLIENT_SOURCE",f('ui.js')).replace("STYLE_SOURCE",f('style.css')).replace('PLACEJSON',json.dumps(data,ensure_ascii=False,separators=(',',':'))).replace('ENGINE_SOURCE',f('engine.cjs'))
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    dest=Path(sys.argv[2])
    dest.write_text(build(Path(sys.argv[1]),root),encoding='utf8',newline='\n')


"""HengLiang --check / --quick / --full. All paths are project-relative."""
from pathlib import Path
import csv,sys,os,tempfile,shutil,hashlib,subprocess,argparse,math,platform,itertools,time
import numpy as np
from assemble import build
ROOT=Path(__file__).resolve().parent
def run(args,wd):
    print('>',Path(str(args[0])).name,*args[1:],flush=True)
    subprocess.run(args,cwd=wd,check=True)
def compare(a,b):
    def eq(x,y):
        if x==y:return True
        try:return abs(float(x)-float(y))<=1e-9
        except ValueError:return False
    with a.open(encoding='utf-8-sig') as fa,b.open(encoding='utf-8-sig') as fb:
        for i,(x,y) in enumerate(itertools.zip_longest(csv.reader(fa),csv.reader(fb)),1):
            if not x or not y or len(x)!=len(y) or not all(eq(u,v) for u,v in zip(x,y)):
                raise ValueError(f'Unexpected result in {a.name} at row {i}')
    print('PASS',a.name,i-1,'data rows')
def check():
    for i,line in enumerate((ROOT/'files.sha256').read_text('utf8').splitlines(),1):
        h,p=line.split('  ',1);path=(ROOT/p).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=h:
            raise ValueError('Missing or changed snapshot file '+p)
    if build(ROOT/'results',ROOT)!=(ROOT/'HengLiang.html').read_text('utf8'):raise ValueError('HTML and results disagree')
    print('PASS snapshot',i,'files and simulator data',flush=True)
def main():
    if not __debug__:raise ValueError('Do not turn off validation with -O')
    parser=argparse.ArgumentParser()
    modes=parser.add_mutually_exclusive_group(required=True)
    for k in ['quick','full','check']:modes.add_argument('--'+k,action='store_true')
    parser.add_argument('--workers',type=int,default=4,choices=range(1,9))
    p=parser.parse_args();t=time.time()
    check()
    if p.check:return
    r=shutil.which('Rscript');node=shutil.which('node')
    if not r or not node:raise EnvironmentError('Add Rscript and node to PATH')
    print('Python',platform.python_version(),'NumPy',np.__version__)
    os.environ.update(PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    if os.name=='nt':os.environ.update(LANG='en_US.UTF-8',LC_ALL='English_United States.utf8',LANGUAGE='en')
    # Give R only ASCII relative arguments. Do not touch source files or recorded outputs.
    work=Path(tempfile.mkdtemp(prefix='G10-run-'))
    for s in ('generate.py','analyze.R','verify.py','assemble.py'):shutil.copyfile(ROOT/s,work/s)
    shutil.copytree(ROOT/'skills',work/'skills')
    flags=['--quick'] if p.quick else []
    py=[sys.executable,'-X','utf8','-B']
    run(py+['generate.py','draws','--workers',str(p.workers)]+flags,work)
    run([r,'--vanilla','analyze.R','draws','tables'],work)
    run(py+['verify.py','draws','tables']+flags,work)
    run([node,'engine.test.cjs']+flags,ROOT)
    run([node,'decision.test.cjs'],ROOT)
    if not p.quick:
        for f in ('summary','stress','levels','contrasts','minimum','single','factors','paired'):
            compare(work/'tables'/(f+'.csv'),ROOT/'results'/(f+'.csv'))
        compare(work/'draws/scenarios.csv',ROOT/'results/scenarios.csv')
        for a in (ROOT/'audit').glob('*.csv'):
            if not a.stem.startswith('rules_'):compare(work/'draws'/a.stem/'audit.csv',a)
        shutil.copyfile(work/'draws/scenarios.csv',work/'tables/scenarios.csv')
        (work/'HengLiang.html').write_text(build(work/'tables',ROOT),encoding='utf8',newline='\n')
    print('PASS',('quick' if p.quick else 'full'),'runtime',round(time.time()-t,1),'s')
    print('Local reconstruction folder:',work)
if __name__=='__main__':main()


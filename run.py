"""One-command reproduction. Writes only in a separate work directory."""
from pathlib import Path
import argparse,csv,os,json,hashlib,math,shutil,subprocess,sys,tempfile,time,platform
ROOT=Path(__file__).resolve().parent
def require(ok,reason):
    if not ok: raise ValueError(reason)
def digest(f):
    h=hashlib.sha256()
    with f.open("rb") as fp:
        for b in iter(lambda:fp.read(1<<20),b""):h.update(b)
    return h.hexdigest()
def check():
    n=0
    for row in (ROOT/"files.sha256").read_text("utf-8").splitlines():
        value,rel=row.split("  ",1)
        f=(ROOT/rel).resolve()
        require(f.is_relative_to(ROOT) and f.is_file() and digest(f)==value,rel)
        n+=1
    print("Snapshot matches",n,"files.",flush=True)
def compare(a,b):
    def same(x,y):
        if x==y:return True
        try:return abs(float(x)-float(y))<1e-9
        except (ValueError, TypeError):return False
    with a.open(encoding='utf-8-sig',newline='') as u,b.open(encoding='utf-8-sig',newline='') as v:
        from itertools import zip_longest
        total=0
        for i,(x,y) in enumerate(zip_longest(csv.reader(u),csv.reader(v)),1):
            require(x and y and len(x)==len(y) and all(same(a,b) for a,b in zip(x,y)),f"Mismatch in {a.name} at row {i}")
            total+=1
        require(total>1,"No data")
    print("Checked",a.name,total-1,"rows")
def main():
    if not __debug__:raise SystemExit("Run without -O so all assertions are active.")
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["check","quick","full"],default="check",nargs="?")
    p.add_argument("--rscript",default=os.getenv("RSCRIPT","Rscript"))
    p.add_argument("--work",type=Path,help="New, empty output directory. Defaults to an OS temporary location.")
    a=p.parse_args()
    check()
    if a.mode=="check":return
    import numpy
    print(platform.python_version(),"NumPy",numpy.__version__)
    w=a.work.resolve() if a.work else Path(tempfile.mkdtemp(prefix="rating-rebuild-")).resolve()
    require(not w.is_relative_to(ROOT),"Choose a clean directory outside the snapshot.")
    require(not w.exists() or not any(w.iterdir()),"Output must be empty.")
    w.mkdir(parents=True,exist_ok=True)
    for name in ["stage3","verification","stage4","stage5","stage5_v1_3_1","stage5_v1_3_2","rank-noise-guide","checks"]:
        def omit(path,names):
            if Path(path).resolve()==ROOT/name and a.mode=="full":
                return {"stage3":{"replication"},"stage5":{"evidence"},"stage5_v1_3_2":{"evidence"}}.get(name,set())
            if Path(path).resolve()==ROOT/name and name=="stage3": return {"quick"}
            return set()
        shutil.copytree(ROOT/name,w/name,ignore=omit)
    print("Output:",w,flush=True)
    env={**os.environ,"PYTHONUTF8":"1","PYTHONDONTWRITEBYTECODE":"1","OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1"}
    if os.name=='nt':env.update(LC_ALL='C',LANG='C')
    def run(*cmd):
        print(">",*cmd,flush=True)
        subprocess.run(cmd,check=True,cwd=w,env=env)
    def py(path,*args):run(sys.executable,"-X","utf8","-B",path,*args)
    def r(path,*args):run(a.rscript,"--vanilla",path,*args)
    started=time.perf_counter()
    mode="--replicate" if a.mode=="full" else "--quick"
    # Keep the delivered evidence entirely outside the regenerated tables.
    for rel in (["stage3/replication","stage5/evidence","stage5_v1_3_2/evidence"] if a.mode=="full" else ["stage3/quick"]):
        f=w/rel
        f.mkdir(exist_ok=True)
    py("stage3/generate.py",mode)
    r("stage3/analyze.R",mode)
    checks=(w/"stage3"/("quick" if a.mode=="quick" else "replication")/"checks.txt").read_text('utf-8')
    require(("unique rows 9640" if a.mode=="quick" else "unique rows 1205000") in checks,"row count")
    require("audited class-methods 482" in checks,"independent audit")
    if a.mode=="full":
        for f in sorted((ROOT/"stage3/replication").glob("*.csv")): compare(f,w/f.relative_to(ROOT))
        py("stage4/tests/skill_cases.py")
        py("stage5/analysis/recheck.py")
        py("stage5/analysis/experiment.py")
        r("stage5/analysis/crosscheck.R")
        for f in sorted((ROOT/"stage5/evidence").glob("*.csv")):compare(f,w/f.relative_to(ROOT))
        py("stage5_v1_3_2/analysis/calculation.py")
        py("stage5_v1_3_2/analysis/audit.py")
        r("stage5_v1_3_2/analysis/recheck.R")
        compare(ROOT/"stage5_v1_3_2/evidence/decision_values.csv",w/"stage5_v1_3_2/evidence/decision_values.csv")
        run("node","checks/verify_ui_data.cjs")
    print("PASS",a.mode,round(time.perf_counter()-started,1),"seconds. Keep the log with your name or reviewer code.")
if __name__=="__main__":main()

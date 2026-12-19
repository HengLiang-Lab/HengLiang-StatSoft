"""Two reproducible invocations with normal and deliberately duplicated synthetic inputs."""
import subprocess, sys, json, tempfile
from pathlib import Path
stage=Path(__file__).resolve().parents[1]
script=stage/'skills'/'peer-assessment-check'/'scripts'/'check.py'
file=stage.parent/'stage3'/'replication'/'audit.csv'
def check(path,expected):
    r=subprocess.run([sys.executable,'-B',str(script),str(path),'--works','16','--ballot','15'],text=True,capture_output=True)
    if r.returncode!=expected:raise RuntimeError(r.stdout+r.stderr)
    result=json.loads(r.stdout)
    if (expected==0 and (result.get('rows'),result.get('groups'))!=(7712,482)) or (expected==2 and 'duplicate key' not in result['error']):raise ValueError(result)
    return result
valid=check(file,0)
with tempfile.TemporaryDirectory() as temp:
    rows=file.read_bytes().splitlines()
    altered=Path(temp)/'duplicate.csv'
    altered.write_bytes(b'\n'.join(rows+[rows[1]])+b'\n')
    invalid=check(altered,2)
print(json.dumps({'unmodified':valid,'duplicate_first_record':invalid},indent=2))

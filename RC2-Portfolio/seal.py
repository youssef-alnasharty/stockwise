"""Offline release builder. Requires the original local RC1 and completed offline checks."""
import launch as l
from pathlib import Path
import json, datetime, difflib
d=l.HERE
rc=d.parent/'final_rc'
w=d.parent/'build/rc2'
old='2765e1231dd417bf467734a1ba62d759bf6c5f93bef9d97d85324be19103721c'
l.verify(rc,old)
base=json.loads((rc/'freeze.json').read_text())
for k,n in [('legacy',46),('rc1',37),('rc2',37),('local',5)]:
    t=(w/'logs'/f'{k}.log').read_text(encoding='utf8')
    l.require(f'Ran {n} tests' in t and t.strip().endswith('OK'),k)
for k in ['pseudo','synth1','synth2']:
    ref=json.loads((rc/'results'/k/'complete.json').read_text())['hashes']
    h=json.loads((w/k/'complete.json').read_text())['hashes']
    l.require(h.keys()==ref.keys(),k)
    for name,v in h.items():
        l.require(l.digest(w/k/name)==v and (name=='start.json' or v==ref[name]),k+'/'+name)
    print(k,len(h)-1,'identical')
    (w/'logs'/f'{k}.json').write_bytes((w/k/'complete.json').read_bytes())
for p in d.iterdir():
    if p.is_file() and p.name in base['files'] and l.digest(p)!=base['files'][p.name]:
        l.require(p.name in ['job.py','launch.py','test_rc.py','rehearse.py','core.py'],p.name)
for p in (w/'logs').iterdir():
    (d/'checks').mkdir(exist_ok=True)
    (d/'checks'/p.name).write_bytes(p.read_bytes())
m=dict(rc1=old,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),run=l.RUN,environment=base['environment'],files={p.relative_to(d).as_posix():l.digest(p) for p in sorted(d.rglob('*')) if p.is_file() and p.name!='freeze.json'})
with (d/'freeze.json').open('x') as f:
    json.dump(m,f,indent=2)
print(l.digest(d/'freeze.json'))

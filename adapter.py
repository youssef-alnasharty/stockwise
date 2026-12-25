"""Offline compiler. Only the named saved aggregate exports are inputs."""
import csv,json,re
from pathlib import Path
base=Path(__file__).resolve().parent
out=base/'frontend/src/generated'
data=base/'aggregates'
report=(data/'FINAL_EVALUATION.md').read_text(encoding='utf8')
def number(pattern):
    return int(re.search(pattern,report)[1].replace(',',''))
def read(f):
    return csv.DictReader(f.open(encoding='utf-8-sig'))
result=dict(stores=number(r'([0-9,]+) stores'),products=number(r'([0-9,]+) products'),cities=number(r'(\d+) cities'),pairs=number(r'([0-9,]+) store–SKU pairs'))
for phase in ['development','final']:
    scores=[]
    ci=json.loads((data/phase/'bootstrap.json').read_text())
    for r in read(data/phase/'scores.csv'):
        if r['group']!='all' and not re.fullmatch(r'city-\d+',r['group']):continue
        if r['track'] not in ['rolling-observed','frozen-observed','rolling-clear','frozen-clear']:continue
        values={k:float(r[k]) for k in ('rows','coverage','wape','mae','bias','wapeRelative')}
        bounds=ci.get(r['track'],{}).get(r['method'],{}) if r['group']=='all' else {}
        scores.append(dict(track=r['track'],area=r['group'],model=r['method'],**values,ci=[bounds[k]['level'][:2] for k in ('wape','mae','bias') if k in bounds]))
    result[phase]=scores
grid=[]
for r in read(data/'final/grid.csv'):
    key='|'.join(r[k] for k in ('life','lead','shortage','waste'))
    grid.append(dict(key=key,policy=r['policy'],**{k:float(r[k]) for k in ('fill','wasteRate','service','cost','relative','rank')}))
result['grid']=grid
refs={r['key']:r for r in grid if r['policy']=='MA7'}
def dominates(r):
    b=refs[r['key']]
    return r['cost']<b['cost'] and r['fill']>=b['fill'] and r['wasteRate']<=b['wasteRate']
result['wins']=sum(dominates(r) for r in grid if r['policy']=='Buffer')
assert len(grid)==252 and len(refs)==54 and result['wins']==0
for name,obj in [('rc2',result),('replay',[r for r in json.loads((data/'replay.json').read_text()) if not (r['key'].startswith('opening|') and r['policy']=='Status')])]:
    (out/(name+'.json')).write_text(json.dumps(obj,separators=(',',':')),encoding='utf8')


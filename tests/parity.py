import os
from pathlib import Path
import json,csv,hashlib
from playwright.sync_api import sync_playwright
base=Path(__file__).resolve().parents[1]
src=base/'aggregates'
out=base/'frontend/src/generated'
data=json.loads((out/'rc2.json').read_text())
def rows(f):return list(csv.DictReader(f.open(encoding='utf-8-sig')))
def fmt(x):return f'{float(x)*100:.2f}%'
def md5less(f):return hashlib.sha256(f.read_bytes()).hexdigest()
report=['# RC2 aggregate parity','', 'Comparison against archived score, bootstrap and grid exports. No observation-level inputs.','']
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
 p=browser.new_page(offline=True,reduced_motion='reduce')
 p.goto((base/'publish/index.html').as_uri()+'#monitoring')
 p.set_default_timeout(5000)
 for phase in ['development','final']:
  ref={(r['track'],r['group'],r['method']):r for r in rows(src/phase/'scores.csv')}
  bootstrap=json.loads((src/phase/'bootstrap.json').read_text())
  assert len(data[phase])==304
  for r in data[phase]:
   row=ref[r['track'],r['area'],r['model']]
   for k in ['rows','wape','bias','mae','coverage','wapeRelative']:assert float(row[k])==r[k]
   if r['area']=='all':
    assert r['ci']==[bootstrap[r['track']][r['model']][m]['level'][:2] for m in ['wape','mae','bias']]
  p.get_by_role('button',name='Development' if phase=='development' else 'Final Holdout',exact=True).click()
  for issue in ['Rolling','Frozen']:
   p.get_by_role('button',name=issue,exact=True).click()
   for cohort,name in [('observed','All windows'),('clear','Clear windows')]:
    p.get_by_role('combobox',name='Scoring cohort').click()
    p.get_by_role('option',name=name,exact=True).click()
    track=issue.lower()+'-'+cohort
    for model in ['MA7','Lag7','Median4','Status']:
     row=ref[track,'all',model]
     ui=p.locator('.scoreRows>div').filter(has_text=model).inner_text()
     for val in [fmt(row['wape']),fmt(row['bias']),fmt(row['coverage']),f"{float(row['mae']):.4f}"]:assert val in ui,(val,ui)
     for m in ['wape','mae','bias']:
      for x in bootstrap[track][model][m]['level'][:2]:
       assert (f'{x:.4f}' if m=='mae' else fmt(x)) in ui
  report.append(f'- {phase.title()} passed for 304 network and city rows and all 16 network model displays with paired confidence bounds.')
 grid=rows(src/'final/grid.csv')
 assert len(grid)==len(data['grid'])==252
 for a,b in zip(grid,data['grid']):
  assert a['policy']==b['policy'] and b['key']=='|'.join(a[k] for k in ['life','lead','shortage','waste'])
  for k in ['cost','service','fill','wasteRate','relative','rank']:assert float(a[k])==b[k]
 p.goto((base/'publish/index.html').as_uri()+'#simulator')
 p.locator('.trade').wait_for()
 for x in grid:
  if (x['life'],x['lead'],x['shortage'],x['waste'])==('2','1','2','1') and x['policy'] in ['MA7','Buffer']:
   for val in [fmt(x[k]) for k in ['fill','service','wasteRate','relative'] if float(x[k])]+[f"{float(x['cost']):,.0f}"]:assert val in p.locator('main').inner_text(),val
 browser.close()
report.append('- All 252 simulation rows matched. The primary MA7 and Buffer figures matched the rendered HTML.')
old=json.loads((src/'replay.json').read_text())
new=json.loads((out/'replay.json').read_text())
assert len(old)==len(new)+1 and [r for r in old if r not in new][0]['policy']=='Status'
assert not any(r['policy']=='Status' and r['key'].startswith('opening|') for r in new)
report.append('- One development row excluded for unequal starting inventory. No other development rows removed.')
report+=['','## Input SHA-256','']+[f'- {f.relative_to(src)}  `{md5less(f)}`' for f in src.rglob('*') if f.is_file()]
(base/'docs/Parity.md').write_text('\n'.join(report),encoding='utf8')
print(*report[:8],sep='\n')

import os
from pathlib import Path
import json,re,csv
from playwright.sync_api import sync_playwright
base=Path(__file__).resolve().parents[1]
folder=base/'publish'
assert {f.name for f in folder.iterdir()}=={'NOTICE.md','THIRD_PARTY_NOTICES.txt','index.html'}
assert (folder/'index.html').read_bytes()==(base/'frontend/dist/index.html').read_bytes()
for f in folder.iterdir():
 s=f.read_text(encoding='utf8')
 for pattern in [r'(?i)[A-Z]:[\\/]+(?:Users|Stockwise|Program Files)',r'(?i)/(home|Users)/\w+/',r'-----BEGIN [A-Z ]*PRIVATE KEY',r'AKIA[A-Z0-9]{16}',r'gh[pousr]_[a-zA-Z0-9]{30,}',r'sk-[a-zA-Z0-9_-]{36,}',r'(?i)eval\.parquet',r'(?i)sourceMappingURL=',r'(?i)5% bias limit in rolling development']:
  assert not re.search(pattern,s),(f.name,pattern)
print("Publish allowlist, byte identity and common credential/path signatures passed",flush=True)
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
 page=browser.new_page(offline=True,reduced_motion='reduce')
 errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.on('request',lambda r:errors.append(r.url) if r.url.startswith('http') else None)
 page.goto((folder/'index.html').as_uri()+'#monitoring')
 page.set_default_timeout(4500)
 def button(name):page.get_by_role('button',name=name,exact=True).click()
 def choose(label,option):
  page.get_by_role('combobox',name=label,exact=True).click()
  page.get_by_role('option',name=option,exact=True).click()
 def verify():
  t=page.locator('.versions:visible').last.inner_text()
  for val in ['33.8057%','34.2778%','33.8237%','69 days','90 days','4, 11 and 18 Jun','5% absolute bias limit applied only']:assert val in t,(val,t)
 page.locator('.archive summary').click()
 verify()
 page.locator('.archive .seg').get_by_text("Fixed week",exact=True).click()
 verify()
 for phase in ['Development','Final Holdout']:
  button(phase)
  for track in ['Frozen','Rolling']:
   button(track)
   for city in range(18):
    choose('Filter by city',f'City {city:02}')
    verify()
    panel=page.locator('.evidence').inner_text()
    assert ('RC1 rehearsal' if phase=='Development' else 'Final holdout') in panel
    assert 'greater absolute bias' in panel
    source='development' if phase=='Development' else 'final'
    with (base/'aggregates'/source/'scores.csv').open() as file:
     ref=next(r for r in csv.DictReader(file) if r['track']==track.lower()+'-observed' and r['group']=='city-'+str(city) and r['method']=='Status')
    assert f"{float(ref['wape'])*100:.2f}%" in page.locator('.scoreRows>div').filter(has_text='Status').inner_text()
 print("72 city/period/issue Status comparisons and fixed reference text passed",flush=True)
 button("Methodology")
 verify()
 page.keyboard.press('Escape')
 page.wait_for_timeout(250)
 page.locator('.versions').first.screenshot(path=str(base/'docs/Training-schedules.png'))
 assert not errors,errors
 print("Methodology, Phase 3 diagnostic scope and offline checks passed")
 browser.close()

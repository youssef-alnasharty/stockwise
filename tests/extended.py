import os
from pathlib import Path
from playwright.sync_api import sync_playwright
import json,csv
base=Path(__file__).resolve().parents[1]
url=(base/'publish/index.html').as_uri()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
 p=b.new_page(offline=True,reduced_motion='reduce')
 p.set_default_timeout(4000)
 p.goto(url+'#simulator')
 def choose(label,option):
  p.get_by_role('combobox',name=label,exact=True).click()
  p.get_by_role('option',name=option,exact=True).click()
 ref=list(csv.DictReader((base/'aggregates/final/grid.csv').open()))
 keys=sorted(set(tuple(r[k] for k in ('life','lead','shortage','waste')) for r in ref))
 for key in keys:
  for i,label in enumerate(["Shelf Life","Lead Time","Shortage Weight","Disposal Weight"]):
   opt=key[i]+(" day" if i<2 else " point")+("" if key[i]=="1" else "s")
   if p.get_by_role("combobox",name=label,exact=True).inner_text().strip()!=opt:choose(label,opt)
  subset=[r for r in ref if tuple(r[k] for k in ('life','lead','shortage','waste'))==key]
  p.get_by_role("combobox",name="Comparison policy").click()
  assert sorted(p.get_by_role("option").all_inner_texts())==sorted(x['policy'] for x in subset)
  p.keyboard.press("Escape")
  for policy in subset:
   choose("Comparison policy",policy["policy"])
   display=p.locator(".trade").inner_text()
   assert f"{float(policy['cost']):,.0f}" in display
   for v in ('fill','wasteRate','service'):assert f"{float(policy[v])*100:.2f}%" in display
  choose("Comparison policy","Buffer")
  r=next(r for r in ref if r['policy']=='Buffer' and tuple(r[k] for k in ('life','lead','shortage','waste'))==key)
  text=p.locator('.trade').inner_text()
  assert f"{float(r['cost']):,.0f}" in text
  for v in ('fill','wasteRate','service'):assert f"{float(r[v])*100:.2f}%" in text
 print('54 settings, eligibility and 252 rendered policy combinations passed',flush=True)
 p.get_by_role('button',name='Development Replay').click()
 for path in ['Extra opening · two days','Delay · 12 Jun receipt +2 days','Ordering · 0.2 per unit','Holding · 0.5 per night','Terminal · 1 per unit left or due','Masked history · half on clear days','Spike · ×3 on 14 Jun','Variation · ×0.5 or ×1.5','Hidden sales · +25% of prior mean on flagged days','Observed sales']:
  choose('Demand or cost scenario',path)
  assert 'MA7' in p.locator('.lab table').first.inner_text()
 print('10 development paths passed',flush=True)
 p=b.new_page(offline=True,viewport={'width':683,'height':384},device_scale_factor=2,reduced_motion='reduce')
 p.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new Error('denied')}})")
 p.goto(url+'#history')
 p.get_by_text('Session only',exact=False).wait_for(timeout=5000)
 print('Storage denied warning passed',flush=True)
 for key in ['overview','inventory','alerts','forecast','lost-sales','monitoring','simulator','history','replenishment']:
  p.goto(url+'#'+key)
  p.wait_for_timeout(275)
  assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
  p.keyboard.press('Tab')
  assert p.evaluate("document.activeElement!==document.body")
 print('200% equivalent viewport and keyboard smoke check passed')
 b.close()

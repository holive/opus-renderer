from playwright.sync_api import sync_playwright
import tempfile, os

from pathlib import Path
import json
html=Path(__file__).resolve().parent/'dist/Opus-Scout.html'
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
 os.chdir(tmp)
 b=p.chromium.launch(executable_path=os.getenv('CHROMIUM'), args=['--enable-unsafe-swiftshader'])
 pg=b.new_page(viewport={'width':1366,'height':820},accept_downloads=True)
 pg.set_default_timeout(20000)
 errors=[]
 pg.on('pageerror',lambda msg:errors.append(str(msg)))
 pg.on('console',lambda msg:errors.append(msg.text[:300]) if msg.type=='error' else None)
 pg.on('request',lambda r:errors.append(r.url[:150]) if r.url.startswith('http') else None)
 pg.goto(html.as_uri())
 pg.wait_for_selector('#loading',state='hidden')
 assert pg.locator('.thumb').count()==5
 def download(selector,fn):
  with pg.expect_download() as d:pg.click(selector)
  d.value.save_as(fn)
 download('#export','kitchen.json')
 pg.click('.card:nth-child(3) .more')
 download('#exportOne','single.json')
 assert len(json.loads(Path('single.json').read_text())['shots'])==1
 pg.click('#level')
 pg.click('[data-r="9:16"]')
 pg.click('#primes button:nth-child(3)')
 rect=pg.locator('#gate').bounding_box()
 x,y=rect['x']+rect['width']/2,rect['y']+rect['height']/2
 pg.mouse.move(x,y);pg.mouse.down();pg.mouse.move(x+40,y+43,steps=3);pg.mouse.up()
 pg.mouse.wheel(0,-46)
 for control,value in [('shift',.125),('height',1.57),('near',.19)]:
  pg.eval_on_selector('#'+control,'(el,v)=>{el.value=v;el.dispatchEvent(new Event("input"))}',value)
 pg.click('#save');pg.fill('#shotName','Teste vertical');pg.click('#ok')
 assert pg.locator('.thumb').count()==6
 download('#export','custom.json')
 shot=json.load(open('custom.json'))['shots'][-1]
 assert abs(shot['position'][2]-1.57)<.001 and shot['shift']==.125 and shot['focal']==35 and shot['aspect']==.5625 and not shot['level'],shot
 download('#png','custom.png')
 pg.click('.card:last-child .more');pg.click('#earlier')
 assert pg.inner_text('.card:nth-child(5) span')=='Teste vertical'
 pg.reload();pg.wait_for_selector('#loading',state='hidden')
 assert pg.locator('.thumb').count()==6
 pg.set_input_files('#file','kitchen.json');pg.click('#ok')
 assert pg.locator('.thumb').count()==5
 pg.click('#grid');pg.click('[data-mode="walk"]')
 pg.keyboard.down('w');pg.wait_for_timeout(150);pg.keyboard.up('w')
 pg.click('#play');pg.wait_for_timeout(800);pg.click('#play')
 pg.click('#reset');pg.click('#glass');pg.wait_for_timeout(300)
 assert not errors,errors
 print('Desktop OK. Test shot',shot,flush=True)
 pg.set_viewport_size(dict(width=390,height=844));pg.wait_for_timeout(500)
 pg.screenshot(path='mobile.png',full_page=True)
 pg.click('[data-r="9:16"]');pg.click('#save');pg.click('#ok')
 assert pg.locator('.thumb').count()==6
 assert not errors,errors
 print('Mobile layout and save OK')
 b.close()

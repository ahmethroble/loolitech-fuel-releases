from flow import flow,somali
from playwright.sync_api import sync_playwright
from pathlib import Path
import json,html,os,time,traceback,re
out=Path(os.environ['OUT'])
url='http://127.0.0.1:18069/web/login'
def log(*a):
 with (out/'events.txt').open('a',encoding='utf8') as stream:print(*a,file=stream)
def safe(t):
 return t.replace(os.environ['AUTH'],'[redacted]')[:4000]
def test(login,lang):
 global p,idx
 p=b.new_page(viewport={'width':1440,'height':960})
 p.set_default_timeout(12000)
 idx=0
 prefix=lang+login
 def shot(label):
  global idx
  idx+=1
  p.wait_for_timeout(1650)
  base=prefix+str(idx).zfill(2)+label
  p.screenshot(path=out/(base+'.png'),mask=[p.locator('input[type=password]')])
  (out/(base+'.txt')).write_text(safe(p.locator('body').inner_text()),encoding='utf8')
  log(base,p.locator('html').get_attribute('lang'),p.evaluate("""() => Array.from(document.querySelectorAll('button,label,h1,h2,th')).filter(e=>e.offsetWidth && e.clientWidth && e.scrollWidth>e.clientWidth+3).map(e=>e.innerText.slice(0,60)).slice(0,10)"""))
 p.on('pageerror',lambda e:log('error',prefix,safe(str(e).splitlines()[0])[:160]))
 p.on('response',lambda r:log('http',r.status,r.url.split('?')[0][:90]) if r.status>=400 else None)
 try:
  for i in range(25):
   try:
    p.goto(url,timeout=60000)
    break
   except Exception:time.sleep(2)
  shot('login')
  p.locator('input[name=login]').fill(login)
  p.locator('input[name=password]').fill(os.environ['AUTH']+login)
  p.locator('button[type=submit]').first.click()
  p.wait_for_timeout(3500)
  try:p.get_by_text('Test Station',exact=True).first.wait_for(timeout=30000)
  except Exception:pass
  p.wait_for_timeout(2000)
  shot('home')
  if p.locator('input[name=password]:visible').count():raise ValueError('login failed')
  for title in ['Start the 24-hour free trial','Bilow 24-saac oo tijaabo bilaash ah']:
   if p.get_by_text(title,exact=True).count():
    p.get_by_text(title,exact=True).first.click()
    shot('trial')
  if lang=='en':flow(p,login,shot)
  else:somali(p,login,shot)
  if login=='admin':
   for label,key in zip((['Expenses and pay','Check tonight','Dashboard'] if lang=='en' else ['Kharashyada iyo mushaharka','Hubi caawa','Guddiga']),['costs','check','dashboard']):
    p.get_by_text(label,exact=True).first.click(timeout=15000)
    p.wait_for_timeout(2200)
    shot(key)
    if key=='costs':
     dates=p.locator('.fm-range input')
     if dates.count()==2:
      start=dates.first
      end=dates.last.input_value()
      start.click()
      start.fill(end)
      start.press('Enter')
      start.press('Tab')
      p.locator('.fm-title h1').click()
      p.wait_for_timeout(2000)
      shot('oneDay')
      log('range',lang,start.input_value(),dates.last.input_value())
     period=p.get_by_text('Today' if lang=='en' else 'Maanta',exact=True).first
     if period.is_visible():
      period.click()
      shot('today')
     p.mouse.move(850,600)
     p.mouse.wheel(0,580)
     shot('costdetail')
     p.mouse.wheel(0,-1200)
    if key=='dashboard':
     p.mouse.move(900,650)
     p.mouse.wheel(0,650)
     shot('chart')
     p.mouse.wheel(0,700)
     shot('stock')
     p.mouse.wheel(0,-2000)
   (out/(prefix+'menu.txt')).write_text(str(p.evaluate('''() => Array.from(document.querySelectorAll("a,button")).filter(e=>e.innerText.length<65).map(e=>e.textContent.trim()).slice(0,150)''')),encoding='utf8')
   for title in (['Corrections','Correction history'] if lang=='en' else ['Sixitaannada','Taariikhda sixitaannada']):
    item=p.get_by_text(title,exact=True).first
    if item.is_visible():
     item.click()
     shot('history')
  if login=='admin' and lang=='so' and os.environ['SERIES']=='fresh':
   summary=p.locator('body').inner_text()
   log('Somali final amounts', '$66.00' in summary,'9,780' in summary)
  (out/(prefix+'-ok.txt')).write_text('reached end')
 except Exception as e:
  log('flow stopped',prefix,type(e).__name__,[(Path(t.filename).name,t.lineno) for t in traceback.extract_tb(e.__traceback__)[:3]])
  shot('stopped')
 finally:p.close()
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge')
 lang=os.getenv('LANGUAGE_TEST','en')
 for login in (['admin'] if os.environ['SERIES']=='reconciliation' else ['WorkerOne','Counter','admin']):test(login,lang)
 if lang=='en':
  page=b.new_page(viewport={'width':1200,'height':720})
  for tag in ['singleusd5','singleusd10','singleslsh5','singleslsh10','corrected','linkedMorning','reverse']:
   item=out/('fresh'+tag+'mail.txt')
   if item.exists():
    page.set_content('<h2>Prepared owner email | extracted text | '+tag+'</h2><p style="font:24px/1.8 sans-serif;max-width:800px">'+html.escape(item.read_text(encoding='utf8'))+'</p>')
    page.screenshot(path=item.with_suffix('.png'))
  for title,prefixes in [('history',('delta ','debt ','FAIL ','linked remove history','linked undo history')),('figures',('received','both chart','corrected chart','STOP','FAIL','corrected status','history ','waiting chart'))]:
   lines=[l for l in (out/'fresh.txt').read_text(encoding='utf8').splitlines() if l.startswith(prefixes)]
   page.set_content('<h2>Independent Windows audit | 0.1.36 | server trace</h2><pre style="white-space:pre-wrap;font:18px monospace">'+html.escape('\n'.join(lines))+'</pre>')
   page.screenshot(path=out/(title+'.png'),full_page=True)
 b.close()

from flow import flow
from playwright.sync_api import sync_playwright
from pathlib import Path
import os,time
out=Path(os.environ['OUT'])
url='http://127.0.0.1:18069/web/login'
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge')
 for login in ['WorkerOne','Counter','admin']:
  p=b.new_page()
  p.on('pageerror',lambda e:print('browser error',type(e).__name__))
  for i in range(25):
   try:
    p.goto(url,timeout=60000)
    break
   except Exception:time.sleep(2)
  def shot(label):
   p.wait_for_timeout(2500)
   p.screenshot(path=out/(login+label+'.png'))
   (out/(login+label+'.txt')).write_text(p.locator('body').inner_text()[:3500],encoding='utf8')
  shot('login')
  p.locator('input[name=login]').fill(login)
  p.locator('input[name=password]').fill(os.environ['AUTH']+login)
  p.locator('button[type=submit]').first.click()
  p.wait_for_timeout(5000)
  shot('home')
  try:flow(p,login,shot)
  except Exception as e:
   print('flow stopped',login,type(e).__name__,e.__traceback__.tb_next.tb_lineno)
   shot('stopped')
  p.close()
 b.close()

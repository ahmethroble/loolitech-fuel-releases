import re
def flow(p,login,shot):
 p.set_default_timeout(15000)
 def press(text):
  p.get_by_role('button',name=re.compile(text,re.I)).first.click()
  shot(re.sub('[^A-Za-z]','',text)[:22])
 def fill(css,value):
  field=p.locator(css).first
  field.fill(str(value))
  field.press('Tab')
  if field.input_value().replace(',','') not in (str(value),str(value)+'.00'):raise ValueError('input mismatch')
 def customer(key):
  p.locator('#sd_'+key+'_customer').fill('Customer One')
  p.locator('.sd-menu li b').filter(has_text='Customer One').first.click()
  shot(key+'Customer')
 if p.get_by_text('Start the 24-hour free trial',exact=True).count():press('Start the 24-hour free trial')
 if login=='WorkerOne':
  press('^Start shift')
  if p.locator('[id^=wtyped_]:visible').count():fill('[id^=wtyped_]',1180)
  if p.get_by_role('button',name='Next',exact=True).count():press('^Next$')
  if p.get_by_text('Yes, it is right').count():press('Yes, it is right')
  if p.get_by_text('Readings match, start shift').count():press('Readings match')
  if p.get_by_text('Yes, it is right').count():press('Yes, it is right')
  if p.get_by_text('Yes, start shift',exact=True).count():press('Yes, start shift')
  press('^End shift')
  fill('[id^=wend_]',1200)
  shot('meter')
  press('^Next$')
  if p.get_by_text('Yes, it is right').count():press('Yes, it is right')
  if p.get_by_text('Close shift',exact=True).count():press('^Close shift')
  if p.get_by_text('Yes, it is right').count():press('Yes, it is right')
  if p.get_by_text('Yes, close shift',exact=True).count():press('Yes, close shift')
 elif login=='Counter':
  card=p.locator('article.sd-shiftcard').filter(has_text='Browser').first
  choice=card.locator('input[type=checkbox]')
  if choice.is_checked():
   choice.uncheck()
   p.get_by_label('Why it waits').fill('Recount')
   shot('choice')
   press('^Save$')
   press('Bring back')
  card.locator('button').first.click()
  shot('meters')
  press('^Confirm$')
  press('Meters are right')
  customer('deyn')
  p.locator('.o_fuel_check_deyn [aria-label=Petrol]').click()
  fill('#sd_deyn_litres',10)
  p.locator('.o_fuel_check_deyn button[type=submit]').click()
  shot('credit')
  press('^Next:')
  customer('pay')
  p.get_by_role('radio',name='USD').first.click()
  p.get_by_role('radio',name='ZAAD').first.click()
  fill('#sd_pay_amount',10)
  shot('allocation')
  p.locator('input[name=inside]').first.check()
  press('Add payment')
  press('^Next:')
  fill('#sd_money_cash_slsh',135000)
  shot('cash')
  press('^Next:')
  if p.locator('#sd_note:visible').count():p.locator('#sd_note').fill('Checked')
  press('Shift checked')
  boxes=p.locator('input[id^=sd_tick_]')
  boxes.first.wait_for(state='attached',timeout=25000)
  p.wait_for_timeout(2400)
  shot('ready')
  if boxes.count()!=4:raise ValueError('account count')
  for i in range(4):
   box=boxes.nth(i)
   if not box.is_checked():box.locator('..').click()
   p.wait_for_timeout(1450)
   shot('tick'+str(i))
  p.set_default_timeout(22000)
  shot('settlement')
  press('Approve all')
  if p.locator('.modal-dialog button.btn-primary:visible').count():
   p.locator('.modal-dialog button.btn-primary:visible').last.click()
   p.wait_for_timeout(4500)
   shot('approved')

def somali(p,login,shot):
 p.set_default_timeout(6000)
 def click(label):
  p.get_by_role('button',name=re.compile('^'+label,re.I)).first.click()
  shot(re.sub('[^A-Za-z]','',label)[:17])
 if login=='WorkerOne' and p.get_by_text('Bilow shiftiga',exact=True).count():
  click('Bilow shiftiga')
  p.locator('[id^=wtyped_]').first.fill('1200')
  for label in ['Xiga','Haa, waa sax','Akhrisyadu','Haa, bilow shiftiga','Dhammee shiftiga']:click(label)
  p.locator('[id^=wend_]').first.fill('1220')
  for label in ['Xiga','Haa, waa sax','Xir shiftiga','Haa, xir shiftiga']:click(label)
 if login=='Counter' and p.locator('article.sd-shiftcard').count():
  p.locator('article.sd-shiftcard button').first.click()
  shot('meters')
  if p.locator('.sd-confirm-reading').count():
   p.locator('.sd-confirm-reading').first.click()
   shot('confirmed')
  for i in range(1,5):
   step=p.locator('nav.sd-stepper button').nth(i)
   if step.is_enabled():
    step.click()
    shot('step'+str(i+1))

import datetime
def compare(label,value,want):
 ok=abs(value-want)<.005 if isinstance(want,(float,int)) else value==want
 say('PASS' if ok else 'FAIL',label,value,'expected',want)
def totals(label,gross,net):
 d=datetime.date.fromisoformat(day)
 try:
  with env.cr.savepoint():
   data={'date_from':day,'date_to':day}
   pdf=env['ir.actions.report'].with_user(admin)._render_qweb_pdf('fuel_station.action_report_profit_loss',[],data=data)[0]
   (out/(mode+'PL'+label.replace(' ','')+'.pdf')).write_bytes(pdf)
 except Exception as e:error(e)
 snap('position '+label)
 pl=env['report.fuel_station.report_profit_loss'].with_user(admin)._profit_loss(d,d)
 dash=screen.dashboard_data('today')['approved_profit']
 chart=screen.chart_profit(day,day)
 costs=model('money').cost_lines(day,day,True)
 say(label,'chart',chart,'costs',costs['figure'],'P&L',[(i,pl.get(i)) for i in ['gross','net','gross_usd','net_usd','loss_total_usd']])
 for key,expected in [('gross',gross),('net',net)]:
  compare('P&L '+key,pl[key+'_usd'],expected)
  compare('dash '+key,dash[key],expected)
 compare('cost alignment',costs['figure'],dash['costs'])
def variants(u,w,p,x):
 for cur,factor in [('usd',1),('slsh',13500)]:
  for amount in (5,10,30):
   say('CASE',cur,amount)
   try:
    s=assign('Morning',u,p,1010)
    check.add_deyn(s.id,x.id,False,'petrol',10)
    check.add_payment(s.id,x.id,cur,amount*factor,'zaad',extra='advance' if amount>10 else False)
    approve(s,False)
    report(s,'single'+cur+str(amount))
    compare('balance',x.owes_usd,10-amount)
    compare('advance',x.advance_usd,max(0,amount-10))
    compare('due',s.expected,13500*amount)
    compare('variance',s.difference,0)
    totals('single'+cur+str(amount),3,3)
   except Exception as e:error(e)
   finally:env.cr.rollback()
 say('CASE normal')
 try:
  env.company.fuel_short_debt_from=20000
  s=assign('Morning',u,p,1102)
  check.correct_dip_test(s.period_ids.id,2,2,'Test fuel returned')
  compare('stock',p.tank_id.ledger_stock,9900)
  check.add_expense(s.id,'Supplies','usd',2)
  check.set_money(s.id,'cash_usd',96)
  checked(s)
  check.set_money(s.id,'cash_usd',97)
  say('after change',s.check_done,s.review_note,s.correction_ids.mapped('what'))
  approve(s,False)
  totals('first',30,27)
  supplier=env['res.partner'].create(dict(name='Supplier',supplier_rank=1))
  unit=env.ref('uom.product_uom_litre').id
  product=env['product.product'].create(dict(name='Petrol',station_fuel_type='petrol',uom_id=unit))
  po=env['purchase.order'].with_user(admin).create(dict(partner_id=supplier.id,currency_id=env.ref('base.USD').id,order_line=[(0,0,dict(product_id=product.id,product_qty=9900,price_unit=.9,product_uom_id=unit))]))
  po.button_confirm()
  model('delivery').create(dict(name='Delivery',tank_id=p.tank_id.id,litres=9900,purchase_line_id=po.order_line.id))
  say('received',p.tank_id.ledger_stock,po.order_line.price_subtotal)
  model('staff.pay').create(dict(user_id=u.id,currency='usd',kind='daily',amount=4,date_from=day))
  model('money').expense_save(dict(name='Utilities',cat='other',currency='usd',amount=3,freq='once',day=day,paid=True,method='cash',request='utilities'))
  n=assign('Noon',w,p,1182)
  check.set_shift_rate(n.id,10800,'Noon rate')
  check.set_money(n.id,'cash_slsh',1090800)
  snap('waiting')
  totals('waiting',30,20)
  approve(n,False)
  totals('both',66,57)
  report(n,'normal')
  model('reading.fix').create(dict(period_id=n.period_ids.id,new_closing=1183,mode='closing',reason='End reading verified')).action_apply()
  snap('meter correction')
  report(n,'corrected')
  say('corrected status',n.check_done,n.review_note,[(c.what,c.why) for c in n.correction_ids])
  say('history',n.correction_ids.mapped('what'))
  totals('corrected',66.45,56.20)
  if os.environ['SERIES']=='reconciliation':
   compare('new check required',n.check_done,False)
   compare('stale note',bool(n.review_note),False)
   env.cr.commit()
   (out/'normal-ok.txt').write_text('ready')
 except Exception as e:error(e)
 finally:env.cr.rollback()

def linked(u,w,p,x,y,reverse):
 say('linked reverse',reverse)
 try:
  s=assign('Morning',u,p,1100)
  n=assign('Noon',w,p,1180)
  for customer in [x,y]:check.add_deyn(s.id,customer.id,False,'petrol',10)
  check.add_payment(s.id,y.id,'usd',30,'zaad',extra='advance')
  check.add_payment(n.id,x.id,'slsh',135000,'zaad')
  for shift in [s,n]:check.set_money(shift.id,'cash_slsh',1080000)
  r=model('repayment').search([('session_id','=',n.id)],limit=1)
  say('allocation',[(part.kind,part.credit_id.session_id.name,part.usd) for part in r.part_ids])
  snap('both before')
  if reverse:
   check.choose_shifts([s.id],[],'Tomorrow')
   approve(n,False)
   report(n,'reverse')
   totals('noon first',24,24)
   return
  check.choose_shifts([n.id],[],'Tomorrow')
  approve(s,False)
  report(s,'linkedMorning')
  compare('one linked',x.owes_usd,0)
  check.choose_shifts([],[n.id])
  class Printed(Exception):pass
  try:
   with env.cr.savepoint():
    check.remove_line('payment',r.id)
    compare('separate removal',x.owes_usd,10)
    report(s,'reprintremove')
    totals('linkedremove',30,30)
    raise Printed()
  except Printed:pass
  for tag,op,owed in [('remove',lambda:check.remove_line('payment',r.id),10),('undo',lambda:check.undo_remove('payment',r.id),0),('rerate',lambda:check.set_shift_rate(n.id,15000,'New rate'),0),('restore',lambda:check.set_shift_rate(n.id,13500,'Original rate'),0)]:
   old=set(s.correction_ids.ids)
   op()
   env.flush_all()
   s.invalidate_recordset()
   changes=[(l.what,l.why) for l in s.correction_ids if l.id not in old]
   say('linked',tag,'history',changes)
   compare('linked '+tag,x.owes_usd,owed)
   compare('morning rate',s.usd_rate,13500)
   if tag in ('remove','undo'):compare('linked history '+tag,bool(changes),True)
   snap('linked '+tag)
   if tag!='remove':report(s,'reprint'+tag)
   if tag!='remove':totals('linked'+tag,30,30)
  approve(n,False)
  report(n,'linkedNoon')
 except Exception as e:error(e)
 finally:env.cr.rollback()

import datetime
def compare(label,value,want):
 ok=abs(value-want)<.005 if isinstance(want,(float,int)) else value==want
 say('PASS' if ok else 'FAIL',label,value,'expected',want)
def totals(label,gross,net):
 d=datetime.date.fromisoformat(day)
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
    compare('balance',x.owes_usd,10-amount)
    compare('advance',x.advance_usd,max(0,amount-10))
    compare('due',s.expected,13500*amount)
    compare('variance',s.difference,0)
    totals('single',3,3)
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
  model('delivery').create(dict(name='Delivery',tank_id=p.tank_id.id,litres=9900,cost_input=.9,cost_currency='usd'))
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
  say('history',n.correction_ids.mapped('what'))
  totals('corrected',66.45,56.20)
 except Exception as e:error(e)
 finally:env.cr.rollback()

import os,json,traceback,re
from pathlib import Path
from lxml import html
out=Path(os.environ['OUT'])
mode=os.environ['MODE']
log=out/(mode+'.txt')
def say(*a):
 with log.open('a',encoding='utf8') as stream: print(*a,file=stream)
def error(e):
 say('STOP',type(e).__name__,[(Path(t.filename).name,t.lineno,t.name) for t in traceback.extract_tb(e.__traceback__)[-8:]],str(e).replace(os.environ['AUTH'],'***')[:350] if type(e).__name__ in ('UserError','ValidationError','AccessError','KeyError','AttributeError','ValueError','TypeError') else '')
admin=env.ref('base.user_admin')
def model(name,u=admin):return env['fuel.'+name].with_user(u).with_context(lang='en_US')
screen=model('screen')
check=model('check')
day=screen.station_today()['today']
def stock():
 return model('tank').search([]).mapped('ledger_stock')
def snap(tag):
 env.flush_all()
 data=[stock(),[(s.name,s.state,s.expected,s.actual,s.difference,s.usd_rate) for s in model('session').search([])],[(p.name,p.owes_usd,p.advance_usd) for p in model('customer').search([])],screen.dashboard_data('today')['approved_profit']]
 say(tag,data,'estimate',screen.dashboard_data('today').get('worked_profit'),'chart',screen.chart_profit(day,day))
 return data
def checked(s):
 for p in s.period_ids: check.confirm_meter(p.id,p._meter_signature())
 for step in ['deyn','paid','money']:check.see_step(s.id,step)
 check.mark_checked(s.id,'Count verified')
def approve(s,commit=True):
 checked(s)
 for key in ['zaad_usd','zaad_slsh','edahab_usd','edahab_slsh']:check.tick(key,True)
 say('blockers',check._blockers())
 check.approve_night()
 if commit:env.cr.commit()
 snap('approved')
def report(s,label):
 b=model('review.batch').search([('session_ids','in',[s.id])],limit=1)
 for kind in ['mail','print']:
  try:
   with env.cr.savepoint():
    if kind=='mail':body=str(b._owner_body())
    else:body=env['ir.actions.report'].with_user(admin)._render_qweb_html('fuel_station.action_report_night_owner',b.ids)[0]
    tree=html.fromstring(body)
    for style in tree.xpath('//style|//script'):style.drop_tree()
    text=' '.join(' '.join(tree.itertext()).split())
    (out/(mode+label+kind+'.txt')).write_text(text,encoding='utf8')
    if label in ('linkedMorning','morning'):
     compare(label+kind+' advance',all(w in text for w in ('Customer Two','30.00 USD','20.00 USD kept for next time')),True)
    if label in ('linkedNoon','reverse'):
     compare(label+kind+' linked',all(w in text for w in ('Customer One','135,000','For fuel of the Morning shift, in another check')),True)
    say(label,kind,'advance',bool(re.search(r'20[.]00 USD kept for next time',text,re.I)),'cross','another check' in text.lower())
  except Exception as e:error(e)
 try:
  with env.cr.savepoint():
   pdf=env['ir.actions.report'].with_user(admin)._render_qweb_pdf('fuel_station.action_report_night_owner',b.ids)[0]
   (out/(mode+label+'.pdf')).write_bytes(pdf)
 except Exception as e:error(e)
def user(login,group):
 return env['res.users'].with_context(no_reset_password=True).create(dict(name=login,login=login,password=os.environ['AUTH']+login,group_ids=[(6,0,[env.ref('fuel_station.group_'+group).id])]))
def assign(title,u,pump,closing):
 st=model('shift.type').search([('name','=',title)],limit=1) or model('shift.type').create({'name':title})
 s=model('session').create(dict(name=title,day=day,attendant_id=u.id,shift_type_id=st.id,pump_ids=[(6,0,[pump.id])]))
 if closing:
  s.with_user(u).action_start()
  model('screen',u).close_shift_readings(s.id,[dict(period_id=s.period_ids.id,closing=closing)])
 return s
exec((Path(os.environ['TESTROOT'])/'scenarios.py').read_text(encoding='utf8'))
def audit():
 if mode=='upgrade':
  after=snap('after')
  say('matches before',json.dumps(after,default=str)==(out/'before.json').read_text())
  (out/'upgrade-ok.txt').write_text('compared')
  return
 admin.with_context(no_reset_password=True).write({'password':os.environ['AUTH']+'admin'})
 env.company.write(dict(name='Test Station',fuel_meter_photos=False,fuel_simple_attendant=False,fuel_night_count=False,fuel_closing_sheet_required=False))
 u=user('WorkerOne','attendant')
 w=user('WorkerTwo','attendant')
 a=user('Counter','accountant')
 env.cr.commit()
 model('rate').create(dict(day=day,usd_rate=13500))
 t=model('tank').create(dict(name='Petrol',capacity=25000,opening_stock=10000,opening_cost=0.7,fuel_type='petrol'))
 p=model('pump').create(dict(name='Petrol',tank_id=t.id,initial_meter=1000))
 model('price.change').create(dict(pump_id=p.id,new_price=13500,reading=1000,reason='Opening')).action_apply()
 x,y=model('customer').create([dict(name='Customer '+i) for i in ['One','Two']])
 env.cr.commit()
 say('languages',env['res.lang'].search([]).mapped('code'))
 for reverse in (True,False):linked(u,w,p,x,y,reverse)
 if mode=='fresh':variants(u,w,p,x)
 if os.environ['SERIES']=='reconciliation':
  if (out/'normal-ok.txt').exists():(out/'fresh-ok.txt').write_text('reconciled')
  return
 s=assign('Morning',u,p,1100)
 n=assign('Noon',w,p,1180)
 env.cr.commit()
 snap('closed')
 for customer in [x,y]:check.add_deyn(s.id,customer.id,False,'petrol',10)
 check.add_payment(s.id,y.id,'usd',30,'zaad',extra='advance')
 for shift in [s,n]:check.set_money(shift.id,'cash_slsh',1080000)
 check.choose_shifts([n.id],[],'Wait for second review')
 approve(s)
 report(s,'morning')
 for person in [u,a]:
  for name,call in [('premature',lambda:model('check',person).approve_night()),('chart',lambda:model('screen',person).chart_profit(day,day)),('cost',lambda:t.with_user(person).read(['opening_cost'])),('profit',lambda:model('screen',person).dashboard_data('today').get('approved_profit')),('write',lambda:model('check',person).set_money(s.id,'cash_slsh',1)),('approve',lambda:s.with_user(person).action_approve())]:
   try:
    with env.cr.savepoint():
     result=call()
     say(person.name,name,'returned',str(result)[:200])
     raise RuntimeError('rollback')
   except RuntimeError:pass
   except Exception as e:say(person.name,name,type(e).__name__)
 check.choose_shifts([],[n.id])
 check.add_payment(n.id,x.id,'slsh',135000,'zaad')
 r=model('repayment').search([('session_id','=',n.id)],limit=1)
 class Printed(Exception):pass
 try:
  with env.cr.savepoint():
   check.remove_line('payment',r.id)
   compare('separate removal',x.owes_usd,10)
   report(s,'postremove')
   totals('postremove',30,30)
   raise Printed()
 except Printed:pass
 for tag,op,owed in [('pay',lambda:None,0),('remove',lambda:check.remove_line('payment',r.id),10),('undo',lambda:check.undo_remove('payment',r.id),0),('rerate',lambda:check.set_shift_rate(n.id,15000,'Exchange correction'),1),('restore',lambda:check.set_shift_rate(n.id,13500,'Original rate'),0)]:
  before=set(s.correction_ids.ids)
  op()
  s.invalidate_recordset()
  say('delta',tag,[(r.what,r.why) for r in s.correction_ids if r.id not in before])
  snap(tag)
  if tag!='remove':totals('post'+tag,30,30)
  if tag!='remove':report(s,'post'+tag)
  compare(tag,x.owes_usd,owed)
  compare(tag+' variance',n.difference,0)
  compare(tag+' approved history',bool(set(s.correction_ids.ids)-before),True) if tag!='pay' else None
  say('debt',owed,x.owes_usd,'history',model('correction').search([('session_id','=',s.id)]).mapped('what'))
 approve(n)
 report(n,'noon')
 totals('combined',54,54)
 if mode=='fresh':
  (Path(os.environ['RUNNER_TEMP'])/'actions.json').write_text(json.dumps({k:env.ref('fuel_station.action_'+k).id for k in ('dashboard','check_tonight','corrections','money_costs')}))
  model('shift.type').create(dict(name='Browser',sequence=100))
  assign('Browser',u,p,None)
  env.cr.commit()
 (out/(mode+'-ok.txt')).write_text('completed')
try:audit()
except Exception as e:
 error(e)
 env.cr.rollback()
if mode=='base':
 (out/'before.json').write_text(json.dumps(snap('before'),default=str))

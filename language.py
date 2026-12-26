users=env['res.users'].search([('login','in',['WorkerOne','Counter','admin'])])
if env['res.lang'].search([('code','=','so_SO')]):
 users.write({'lang':'so_SO'})
 env.cr.commit()
 print('Somali selected')
else:print('No active Somali language')
print([(u.login,u.lang) for u in users])
from pathlib import Path
import os
results=Path(os.environ['OUT'])/'browser-record.txt'
s=env['fuel.session'].search([('name','=','Browser')],limit=1)
if s:
 data=env['fuel.screen'].with_user(env.ref('base.user_admin')).dashboard_data('today')
 results.write_text(str([s.state,s.expected,s.actual,s.difference,s.pump_ids.tank_id.ledger_stock,[(c.name,c.owes_usd,c.advance_usd) for c in env['fuel.customer'].search([])],data.get('approved_profit')]),encoding='utf8')
 if s.state=='approved':
  t=env['fuel.shift.type'].create(dict(name='Somali',sequence=101))
  env['fuel.session'].with_user(env.ref('base.user_admin')).create(dict(name='Somali',day=s.day,attendant_id=s.attendant_id.id,shift_type_id=t.id,pump_ids=[(6,0,s.pump_ids.ids)]))
  env.cr.commit()

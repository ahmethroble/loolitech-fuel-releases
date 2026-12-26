users=env['res.users'].search([('login','in',['WorkerOne','Counter','admin'])])
if env['res.lang'].search([('code','=','so_SO')]):
 users.write({'lang':'so_SO'})
 env.cr.commit()
 print('Somali selected')
else:print('No active Somali language')
print([(u.login,u.lang) for u in users])

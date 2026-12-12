from test_owner import *
import trainer as t, tempfile, os
os.environ['LOCALAPPDATA']=tempfile.mkdtemp()
x.clear()
x.m[MODE]=0
x.m[u+0x21c]=h
x.m[0xA8EB60]=1
a=t.App()
assert not a.indicators
a.mode='mo_live'
a.target=x
a.update_session()
assert a.ready==0 and set(n for n,b in a.indicators)==set(t.omega.ACTIONS)
a.query.set('Build limit')
assert not a.indicators
a.combo.current(2)
a.quick()
assert all(n in t.omega.ALLOWED for n,b in a.quickbuttons)
a.go('Shortcuts')
a.go('Profiles')
a.go('Overview')
with patch.object(Yuri,'put',write):
 before=x.cash(h)
 x.add_credits(100)
 assert x.cash(h)==before+100
 x.game_speed(4)
 assert x.game_speed()==4
 deny(lambda:x.put(ai+0x30c,500))
 x.m[ai+0x1ec]=1
 deny(lambda:x.add_credits(1))
 x.m[ai+0x1ec]=0
x.m[MODE]=4
deny(lambda:Yuri.put(x,h+0x30c,12))
deny(x.check)
x.m[MODE]=5
deny(x.check)
assert not x.session and not x.enabled
a.update_session()
assert a.ready==5
a.target=None
a.quit()
print('Campaign, UI filters, network block, session change passed')

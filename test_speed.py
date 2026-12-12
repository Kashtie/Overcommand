from test_owner import *
import trainer as t,tempfile,os
os.environ['LOCALAPPDATA']=tempfile.mkdtemp()
addr=0xA8EB60
x.m[addr]=1
with patch.object(Yuri,'put',write):
 for n in range(7):
  x.game_speed(n)
  assert x.m[addr]==6-n
 x.reset();assert x.game_speed()==5
 deny(lambda:x.game_speed(7))
 x.m[MODE]=3;deny(lambda:x.game_speed(2));x.m[MODE]=5
 a=t.App();a.mode='mo_live';a.target=x;a.update_session();a.draw()
 assert a.tempo_bar.get()==5
 a.tempo('Slower');assert a.tempo_bar.get()==4
 a.tempo('Faster');assert a.tempo_bar.get()==5
 a.tempo(2);a.tempo('restore');assert x.game_speed()==5
 a.target=None;a.quit()
 print('Speed levels, menu, reset and offline check passed')

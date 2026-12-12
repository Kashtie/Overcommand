from test_owner import *
x.clear()
x.m[u+0x21c]=h
b=55000000
x.m.update({b:BUILD,b+0x21c:h,b+IC:-1,b+IC+8:0,u+IC:-1,u+IC+8:0})
x.g[0xA8EC78]=units+[b]
x.g[0xA8ECB8]=units+[b]
with patch.object(Yuri,'put',write):
 for mode in (0,5):
  x.m[MODE]=mode
  x.m[0xA8ED84]=10
  assert x.apply_selection(SHIELD)==2
  x.g[0xA8ECB8]=[u]
  for frame in range(11,1000,11):
   x.m[0xA8ED84]=frame
   x.tick()
   for obj in [u,b]:assert x.m[obj+IC]+x.m[obj+IC+8]>frame
  x.apply_selection('Remove protection')
  assert x.shield_timer(u+IC)==(-1,0) and x.shield_timer(b+IC)[1]==LEASE
  x.reset()
  assert x.shield_timer(b+IC)==(-1,0)
  x.g[0xA8ECB8]=units+[b]
print('Building, unit, refresh and separate removal in campaign and skirmish passed')

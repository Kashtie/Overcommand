from yuri import *
from unittest.mock import Mock
import trainer as t
class Fake(Yuri):
 def __init__(self):
    self.field=SimpleNamespace(rapid={},factories={});self.clear()
    self.mem={};self.groups={}
 def val(self,p,f='I'):return self.mem.get(p,0)
 def vec(self,p):return self.groups.get(p,[])
 def put(self,p,v,f='i'):self.mem[p]=v
 def tag(self,p):return self.tags[p]
y=Fake()
h=10000000;p=20000000;a=30000000;b=a+10000;c=b+10000;d=c+10000;u=40000000
y.groups={0xA80228:[h],0xA8EC78:[p],0xA8ECB8:[p],0xA8EB00:[a,b,c,d],0xA83E30:[u]}
y.tags={a:b'GACNST',b:b'GAPOWR',c:b'GAAIRC',d:b'GASPYSAT'}
y.mem={HOUSE:h,MODE:5,h+0x1ec:1,h+0x1ed:1,0xA8B230:123,0xA8ED84:4,p:0x7F5C70,p+0x21c:h,p+0x580:1.,p+0x158:1.,a:BT,b:BT,c:BT,d:BT,c+0x16a4:1,d+0x16a5:1,h+0x53ac:u,u+0x6c:h,u+0x58:p,u+0x34:10,u+0x38:10,u+0x71:1}
for m in [0,3,4,6]:
 y.mem[MODE]=m
 try:y.add_credits(1);raise AssertionError
 except ValueError:pass
y.mem[MODE]=5
assert y.add_credits(25000)==25000
for n in t.DESCRIPTIONS:
 if n!='All factions':y.set(n,True)
y.mem[h+0x30c]=555
y.special('Rapid fire');y.tick()
assert y.cash(h)==25000 and y.mem[u+0x24]==53
for n in t.SELECTION_ACTIONS[:5]:assert y.apply_selection(n)==1
for n in list(y.enabled):y.set(n,False)
assert y.mem[p+0x158]==1 and y.mem[p+0x580]==1 and y.mem[a+0xeb4]==0
print('Simulated offline commands, reset and mode checks passed')

for kind in (BUILD,*MOBILE):
 for manual in (0,1):
  for paused,hold,foreign,ready in [(0,0,0,0),(1,0,0,0),(0,1,0,0),(0,0,1,0),(0,0,0,1)]:
   for buildings,units in [(True,False),(False,True),(True,True)]:
    y.mem.update({p:kind,u+0x71:manual,u+0x70:paused,u+0x5c:hold,u+0x6c:h+foreign,u+0x24:54 if ready else 3,u+0x34:30})
    wanted=(buildings if kind==BUILD else units) and not any([paused,hold,foreign,ready])
    assert y.produce(buildings,units)==int(wanted)
    assert y.val(u+0x34)==(1 if wanted else 30)
    assert y.val(u+0x24)==(53 if wanted else 54 if ready else 3)
print('120 production cases passed')

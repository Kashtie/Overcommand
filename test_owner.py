from unittest.mock import patch
from omega import Omega
from yuri import *
from types import SimpleNamespace
class Test(Omega):
 def __init__(self):
  self.field=SimpleNamespace(rapid={},factories={});self.clear()
  self.m={};self.g={}
 def val(self,p,f='I'):return self.m.get(p,0)
 def vec(self,p):return self.g.get(p,[])
def deny(fn):
 try:fn()
 except ValueError:return
 raise AssertionError('unexpected success')
def write(self,p,v,f='i'):self.m[p]=v
x=Test()
h,ai,ally=10000000,20000000,30000000
units=[40000000,41000000,42000000]
queues=[50000000,51000000,52000000]
x.g={0xA80228:[h,ai,ally],0xA8EC78:units,0xA8ECB8:units,0xA83E30:queues}
x.m={HOUSE:h,MODE:5,h+0x1ec:1,h+0x1ed:1,0xA8B230:123,0xA8ED84:4}
for player,u,q in zip([h,ai,ally],units,queues):
 x.m.update({u:0x7F5C70,u+0x21c:player,q+0x58:u,q+0x6c:player,q+0x34:10,q+0x38:10})
with patch.object(Yuri,'put',write):
 before=x.m.copy()
 x.add_credits(25000);x.apply_selection('Make elite');x.produce(True,True)
 assert {p:v for p,v in x.m.items() if before.get(p)!=v}=={h+0x30c:25000,units[0]+0x150:2.,queues[0]+0x24:53,queues[0]+0x34:1}
 for a in [ai+0x30c,ally+0x30c,queues[1]+0x24,queues[2]+0x24]:deny(lambda:x.put(a,53))
 for n in ['All factions','Build beyond base','Radar always on','Build limit off']:deny(lambda:x.set(n,True))
 x.m[ai+0x1ec]=1;deny(lambda:x.add_credits(5))
 x.m[ai+0x1ec]=0;x.m[MODE]=3;deny(lambda:x.add_credits(5))
 print('Ownership, allied and AI isolation, shared rule and multiplayer blocks passed')

x.m[MODE]=5
u=units[0]
for obj in units:x.m.update({obj+0x158:1.,obj+0x580:1.,obj+0x2f4:50})
x.m[h+0x53a4]=300
with patch.object(Yuri,'put',write):
 before=x.m.copy()
 for n in ['Unlimited energy']:x.set(n,True)
 for n in ['Protect selection','Speed increase']:assert x.apply_selection(n)==1
 x.special('Veteran factory');x.special('Rapid fire');x.tick()
 expected={h+0x53a4:999999,h+0x2bf:1,h+0x2c0:1,u+0x158:1000.,u+0x580:2.5,u+0x2f4:1}
 assert {p:v for p,v in x.m.items() if before.get(p)!=v}==expected
 for enemy in [ai,ally]:
  for off,f in [(0x53a4,'i'),(0x577a,'B'),(0x2bf,'B'),(0x2c0,'B')]:deny(lambda:x.put(enemy+off,1,f))
 for n in ['Remove protection','Normal speed']:x.apply_selection(n)
 for n in ['Unlimited energy']:x.set(n,False)
 x.special('Veteran factory');x.special('Rapid fire')
 for p in expected:
  if p!=u+0x2f4:assert x.m[p]==before.get(p,0)
 x.apply_selection('Protect selection');x.special('Rapid fire')
 x.m[u+0x21c]=ai;x.m[u+0x2f4]=45
 before=x.m.copy();x.tick();x.reset()
 assert x.m==before and not x.field.rapid
 print('Power, protection, speed, rapid fire, veteran, ownership change and reset passed')

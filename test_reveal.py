from test_owner import *
from reveal import TABLE,COUNT,CELL
x.m[MODE]=5
base=0x10000000
x.m[TABLE]=base;x.m[TABLE+4]=COUNT
def read(p,n):
 if p==base:return struct.pack('<262144I',*(x.m.get(base+4*i,0) for i in range(COUNT)))
 return bytes(x.m.get(p+i,0) for i in range(n))
x.read=read
for i in range(32):
 p=base+0x200000+512*i
 x.m[base+4*i]=p;x.m[p]=CELL;x.m[p+0x24]=i;x.m[p+0x140]=4;x.m[p+0x120]=254
x.m[p+0x134]=1
with patch.object(Yuri,'put',write):
 x.set('Reveal map',True)
 while x.reveal.done<32:x.tick()
 assert x.reveal.updated==31 and x.m[p+0x120]==254 and x.m[p-512+0x140]==7
 x.set('Reveal map',False)
 x.set('Reveal map',True);x.tick();assert x.reveal.updated==0
 x.m[TABLE]=0;deny(lambda:x.reveal.step(x))
 x.m[MODE]=3;deny(lambda:x.set('Reveal map',True))
 print('Map updates, existing flags, gap exclusion, repeat scan, session guards passed')

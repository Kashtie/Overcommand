import struct,time
from yuri import require,Yuri
TABLE=0x87f924
COUNT=0x40000
CELL=0x7e4eec
class Reveal:
    def __init__(self,t):
        self.h=t.check()
        self.session=t.session
        self.base=t.val(TABLE)
        require(0x10000<=self.base<0xffe00000 and t.val(TABLE+4)==COUNT,'Unsupported map table')
        cells=struct.unpack('<262144I',t.read(self.base,4*COUNT))
        self.cells=[(i,p) for i,p in enumerate(cells) if p]
        require(len(self.cells)>=16,'Map not ready')
        self.done=self.updated=0
        for i,p in self.cells[::max(1,len(self.cells)//12)]:self.validate(t,i,p)
    def validate(self,t,i,p):
        require(0x10000<=p<0xffff0000 and p%4==0 and t.val(p)==CELL and t.val(p+0x24)==((i>>9)<<16 | (i&511)),'Unexpected map cell')
    def step(self,t):
        require(t.check()==self.h and self.session==t.session and t.val(TABLE)==self.base,'Map changed')
        deadline=time.monotonic()+0.012
        while self.done<len(self.cells):
            i,p=self.cells[self.done]
            self.validate(t,i,p)
            # Local shroud graphics only. Preserve gap generators, occupation and AI data.
            buf=t.read(p+0x120,33)
            if not any(buf[20:24]) and (buf[0]!=255 or buf[12]&24!=24 or buf[32]&3!=3):
                require(t.val(self.base+i*4)==p and t.val(TABLE)==self.base,'Map changed')
                for offset,value in ((0x12c,buf[12]|24),(0x140,buf[32]|3),(0x120,255),(0x138,1)):
                    if offset in (0x12c,0x140):value|=t.val(p+offset,'B')
                    Yuri.put(t,p+offset,value,'B')
                require(t.val(p+0x120,'B')==255 and t.val(p+0x140,'B')&3==3,'Visibility update failed')
                self.updated+=1
            self.done+=1
            if time.monotonic()>=deadline:break
        return self.done==len(self.cells)

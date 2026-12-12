"""Yuri 1.001 offline data adapter. Field layouts informed by local YRpp headers."""
import struct,hashlib,ctypes as C
from pathlib import Path
from types import SimpleNamespace
YR_HASH='b969cfc718781ff79bb5720b419949ead47ade19356deedcbc75b6d9ffc3f496'
HOUSE=0xA83D4C
MODE=0xA8B238
BT=0x7E4570
BUILD=0x7E3EBC
MOBILE={0x7F5C70,0x7EB058,0x7E22A4}
TYPES={BT,0x7F6218,0x7EB610,0x7E2868}
def require(ok,msg='Unexpected game data. Command stopped.'):
    if not ok:raise ValueError(msg)
# YRpp TechnoClass.IronCurtainTimer follows three 12-byte timers.
SHIELD='Protect selection'
IC=0x18c
LEASE=181
class Yuri:
    modes=(5,)
    fast_units=False
    fast_buildings=False
    energy_house=None
    def __init__(self,pid,api):
        self.api=api;self.pid=pid
        path=Path(api.process_path(pid))
        require(path.name.lower()=='gamemd.exe' and hashlib.sha256(path.read_bytes()).hexdigest()==YR_HASH,'Unsupported Yuri version')
        self.handle=api.open_process(0x438,False,pid)
        if not self.handle:raise C.WinError()
        self.field=SimpleNamespace(active=False,rapid={},factories={},toggle_selection=self.special)
        self.clear()
    def clear(self):
        self.enabled=set();self.original={};self.session=None;self.last=0;self.floor=0
        self.field.rapid.clear();self.field.factories.clear()
    def alive(self):return self.api.Target.alive(self)
    def read(self,p,n):return self.api.Target.read(self,p,n)
    def val(self,p,f='I'):return struct.unpack('<'+f,self.read(p,struct.calcsize('<'+f)))[0]
    def vec(self,p):return self.api.objects(self,p)
    def check(self):
        mode=self.val(MODE)
        require(mode in self.modes,'Waiting for offline single player')
        h=self.val(HOUSE)
        require(0x10000<h<0xff000000 and h in self.vec(0xA80228),'Waiting for a local player')
        require(self.val(h+0x1ec,'B')==1 and self.val(h+0x1ed,'B')==1,'Human player unavailable')
        frame=self.val(0xA8ED84)
        key=(h,self.val(h+16),self.val(0xA8B230),mode)
        require(key[2] and frame>0,'Waiting for match')
        if self.session and (key!=self.session or frame<self.last):
            self.clear();raise ValueError('New match detected. Controls reset.')
        self.session=key;self.last=frame
        return h
    player_house=check
    def put(self,p,v,f='i'):
        require(self.session and self.val(MODE)==self.session[3] in self.modes and self.val(HOUSE)==self.session[0] and self.val(0xA8B230)==self.session[2])
        data=struct.pack('<'+f,v)
        if self.read(p,len(data))==data:return
        count=C.c_size_t();buf=C.create_string_buffer(data)
        if not self.api.write_memory(self.handle,p,buf,len(data),C.byref(count)) or count.value!=len(data):raise C.WinError()
    def remember(self,n,p,v,f='i',obj=0):
        current=self.val(p,f)
        if current==v:return
        key=(n,p)
        identity=(self.val(obj),self.val(obj+16)) if obj else None
        if key not in self.original or self.original[key][3:]!=(obj,identity):
            self.original[key]=(current,v,f,obj,identity)
        self.put(p,v,f)
    def shield_valid(self,obj,identity,h):
        return (self.val(obj) in MOBILE|{BUILD} and self.val(obj+0x21c)==h
                and (self.val(obj),self.val(obj+16))==identity)
    def shield_timer(self,a):
        return self.val(a,'i'),self.val(a+8,'i')
    def protect(self,obj):
        h=self.check()
        a=obj+IC
        identity=(self.val(obj),self.val(obj+16))
        require(self.shield_valid(obj,identity,h))
        key=(SHIELD,a)
        record=self.original.get(key)
        if record and record[4]==identity and self.shield_timer(a)==record[1]:return
        start,length=self.shield_timer(a)
        require(-1<=start<=self.last and 0<=length<=100000000,'Unexpected protection timer')
        # Do not extend a pre-existing game effect when removing our protection.
        old=(start,length) if length and (start==-1 or start+length>self.last) else (start,0)
        self.original[key]=(old,(self.last,LEASE),'i',obj,identity)
        try:
            self.put(a,self.last)
            self.put(a+8,LEASE)
        except Exception:
            if self.shield_valid(obj,identity,h) and self.val(a,'i')==self.original[key][1][0]:
                self.put(a,start)
            self.original.pop(key,None)
            raise
    def refresh_shields(self,h):
        entries=[(k,r) for k,r in self.original.items() if k[0]==SHIELD]
        if not entries:return
        actors=set(self.vec(0xA8EC78))
        for key,(old,new,f,obj,identity) in entries:
            a=key[1]
            if obj not in actors or not self.shield_valid(obj,identity,h):
                self.original.pop(key,None)
                continue
            current=self.shield_timer(a)
            if current!=new:
                self.original.pop(key,None)
                if current[1]==0:self.protect(obj)
                continue
            if self.last-new[0]>=60:
                self.original[key]=(old,(self.last,LEASE),f,obj,identity)
                self.put(a,self.last)
    def restore(self,n,only=0):
        for key,record in list(self.original.items()):
            label,p=key;old,new,f,obj,identity=record
            if n!=label or (only and only!=obj):continue
            if obj and identity[0] in MOBILE|{BUILD} and obj not in self.vec(0xA8EC78):
                del self.original[key];continue
            if label==SHIELD:
                if self.shield_valid(obj,identity,self.check()) and self.shield_timer(p)==new:
                    self.put(p+8,0)
                    self.put(p,old[0])
                    if old[1]:self.put(p+8,old[1])
                del self.original[key]
                continue
            if not obj or (self.val(obj),self.val(obj+16))==identity:
                if self.val(p,f)==new:self.put(p,old,f)
            del self.original[key]
    def cash(self,h):
        v=self.val(h+0x30c,'i');require(0<=v<=100000000,'Check player credits');return v
    def add_credits(self,amount):
        h=self.check();v=self.cash(h)+amount;require(0<=v<=100000000)
        self.put(h+0x30c,v);return v
    def produce(self,buildings,units):
        h=self.check();changed=0
        # A manual order (+71) is normally running. Suspension is a separate flag.
        for p in set(self.vec(0xA83E30)):
            if not p or self.val(p+0x6c)!=h:continue
            item=self.val(p+0x58)
            if not item or self.val(p+0x70,'B') or self.val(p+0x5c,'B'):continue
            kind=self.val(item)
            if not ((buildings and kind==BUILD) or (units and kind in MOBILE)):continue
            stage=self.val(p+0x24,'i')
            duration=self.val(p+0x34,'i')
            rate=self.val(p+0x38,'i')
            if not (0<=stage<54 and 0<rate<100000 and 0<=duration<100000):continue
            if self.val(p+0x58)!=item or self.val(p+0x6c)!=h or self.val(p+0x70,'B'):continue
            # Let the game charge the outstanding balance and release the order.
            if stage<53 and self.val(p+0x24,'i')<53:
                self.put(p+0x24,53);changed+=1
            if duration>1 and self.val(p+0x58)==item and self.val(p+0x24,'i')==53:
                self.put(p+0x34,1)
        return changed
    def finish_construction(self):return self.produce(True,True)
    def selected(self):
        h=self.check();items=set(self.vec(0xA8EC78))
        result=[p for p in self.vec(0xA8ECB8) if p in items and self.val(p) in MOBILE|{BUILD} and self.val(p+0x21c)==h]
        require(result,'Select your own units or buildings first.')
        return result
    def apply_selection(self,action):
        count=0
        for p in self.selected():
            if action in ('Make elite','Speed increase','Normal speed') and self.val(p)==BUILD:continue
            if action=='Make elite':
                require(-1<=self.val(p+0x150,'f')<=10);self.put(p+0x150,2.,'f')
            elif action in ('Speed increase','Normal speed'):
                require(0<self.val(p+0x580,'d')<=10)
                if action=='Speed increase':self.remember(action,p+0x580,2.5,'d',p)
                else:self.restore('Speed increase',p)
            elif action=='Protect selection':
                self.protect(p)
            elif action=='Remove protection':self.restore('Protect selection',p)
            else:raise ValueError(action)
            count+=1
        return count
    def tag(self,p):return self.read(p+0x24,24).split(b'\0')[0]
    def special(self,n):
        h=self.check();selected=self.selected()
        if n=='Rapid fire':
            d=self.field.rapid
            for p in selected:
                if p in d:d.pop(p)
                else:d[p]=self.val(p+16)
            return f'Fast reload: {len(d)}'
        targets=set()
        for p in selected:
            if self.val(p)!=BUILD:continue
            t=self.val(p+0x520)
            if not t or self.val(t)!=BT:continue
            k=self.tag(t)
            if k in (b'GAPILE',b'NAHAND',b'YABRCK'):targets.add(0x2bf)
            if k in (b'GAWEAP',b'NAWEAP',b'YAWEAP'):targets.add(0x2c0)
        require(targets,'Select barracks or war factory')
        for offset in targets:
            addr=h+offset; require(self.val(addr,'B') in (0,1))
            if (n,addr) in self.original:
                old,new,f,_,_=self.original.pop((n,addr));self.put(addr,old,f)
            else:self.remember(n,addr,1,'B')
        return 'Veteran production by factory category updated'
    def state(self,n):return n in self.enabled
    def set(self,n,on):
        if not on and n not in self.enabled:return
        h=self.check()
        if not on:
            self.restore(n);self.enabled.discard(n)
            if n=='Unlimited energy':self.put(h+0x5778,1,'B')
            if n in ('Reveal map','Radar always on'):self.put(h+0x5779,1,'B')
            return
        try:
            if n=='Free spending':self.floor=self.cash(h)
            elif n=='All factions':raise ValueError('Use Yuri > All factions before a new Skirmish.')
            elif n in ('Build beyond base','Build limit off','Reveal map','Radar always on'):
                types=[p for p in self.vec(0xA8EB00) if p and self.val(p) in TYPES]
                buildings={self.tag(p):p for p in types if self.val(p)==BT}
                require(b'GACNST' in buildings and b'GAPOWR' in buildings,'Building definitions unavailable')
                if n=='Build limit off':
                    for p in types:
                        if -10000<self.val(p+0x3b8,'i')<10000:self.remember(n,p+0x3b8,2147483647,'i',p)
                elif n=='Build beyond base':
                    for p in buildings.values():
                        if 0<=self.val(p+0xeb4,'i')<100:self.remember(n,p+0xeb4,120,'i',p)
                else:
                    flag=0x16a5 if n=='Reveal map' else 0x16a4
                    marker=b'GASPYSAT' if n=='Reveal map' else b'GAAIRC'
                    require(marker in buildings and self.val(buildings[marker]+flag,'B')==1 and self.val(buildings[b'GAPOWR']+flag,'B')==0,'Radar layout not verified')
                    for tag in (b'GACNST',b'NACNST',b'YACNST'):
                        if tag in buildings:self.remember(n,buildings[tag]+flag,1,'B',buildings[tag])
                    require(self.val(h+0x5779,'B') in (0,1));self.put(h+0x5779,1,'B')
            elif n=='Unlimited energy':self.power(h)
            elif n not in ('Instant buildings','Instant units'):raise ValueError(n)
            self.enabled.add(n)
        except Exception:
            self.restore(n);raise
    def power(self,h):
        output=self.val(h+0x53a4,'i');drain=self.val(h+0x53a8,'i')
        require(0<=output<=1000000 and 0<=drain<1000000 and self.val(h+0x5778,'B') in (0,1))
        if output<999999:self.remember('Unlimited energy',h+0x53a4,999999)
    def tick(self):
        if not self.enabled and not self.field.rapid and not self.original:return
        h=self.check()
        self.refresh_shields(h)
        if 'Free spending' in self.enabled:
            cash=self.cash(h)
            if cash<self.floor:self.put(h+0x30c,self.floor)
            else:self.floor=cash
        if 'Unlimited energy' in self.enabled:self.power(h)
        if self.enabled & {'Instant buildings','Instant units'}:self.produce('Instant buildings' in self.enabled,'Instant units' in self.enabled)
        if self.field.rapid:
            actors=set(self.vec(0xA8EC78))
            for p,uid in list(self.field.rapid.items()):
                if p not in actors or self.val(p+16)!=uid or self.val(p+0x21c)!=h:self.field.rapid.pop(p);continue
                if 1<self.val(p+0x2f4,'i')<100000:self.put(p+0x2f4,1)
    def reset(self):
        if self.original:
            self.check()
            for n in {k[0] for k in self.original}:self.restore(n)
        self.clear()
    def close(self):
        try:
            if self.handle and self.alive():self.reset()
        except (ValueError,OSError):pass
        finally:
            if self.handle:self.api.close_handle(self.handle);self.handle=None


"""Mental Omega offline controls. No changes to lobby settings or shared rules."""
from pathlib import Path
import re,sys,hashlib
from yuri import Yuri,require,HOUSE,MOBILE,BUILD
def root():
    path=Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve()
    return next((d/'MO336-Offline' for d in path.parents if (d/'MO336-Offline').is_dir()),path.parent/'MO336-Offline')
def version(d):
    try:
        m=re.search(rb'(?m)^Version=([0-9.]+)\r?$',(d/'version').read_bytes()[:256])
        if m:return m[1].decode()
    except OSError:pass
    return 'unknown'
ACTIONS=('+ $25,000','+ $100,000','+ $500,000','Free spending','Credit floor','Instant buildings','Instant units','Finish current construction','Auto finish','Make elite')
ACTIONS+=('Unlimited energy','Protect selection','Remove protection','Speed increase','Normal speed','Rapid fire','Veteran factory','Reveal map')
ALLOWED=set(ACTIONS)|{'Connect','Command menu','All off','Selection menu'}
class Omega(Yuri):
    def __init__(self,pid,api):
        d=Path(api.process_path(pid)).parent
        require(version(d)=='3.3.6','Unsupported Mental Omega')
        for name,digest in [('Ares.dll','93ce890f387a6c1b3240a2dd7b674f25fec5a0e96f0b0d0306796b2edf7b5b83'),('cncnet5mo.dll','3a7ab9168bec02aca54337c6cbf2e97ed3911c2f83618fae091a5b994fbf0a54'),('Resources/GameOptions.ini','93a3f539a5b341c583c62b69338ced84ab3b37c61618a18f293bd7232593fd4a')]:
            require(hashlib.sha256((d/name).read_bytes()).hexdigest()==digest,'Unknown or modified MO files')
        super().__init__(pid,api)
    def check(self):
        h=super().check()
        require([x for x in self.vec(0xA80228) if x and self.val(x+0x1ec,'B')]==[h],'Single human Skirmish required')
        return h
    player_house=check
    def set(self,n,on):
        require(n in ('Free spending','Instant buildings','Instant units','Unlimited energy','Reveal map'),'Shared options disabled')
        if n!='Reveal map':return super().set(n,on)
        if on:
            from reveal import Reveal
            self.reveal=Reveal(self)
            self.enabled.add(n)
        else:
            self.reveal=None
            self.enabled.discard(n)
    def clear(self):
        self.reveal=None
        super().clear()
    def special(self,n):
        if n=='Rapid fire':return super().special(n)
        require(n=='Veteran factory','Unsupported MO option')
        h=self.check()
        if any(k[0]==n for k in self.original):
            self.restore(n)
            return 'Veteran production restored'
        fields=[h+0x2bf,h+0x2c0]
        require(all(self.val(a,'B') in (0,1) for a in fields))
        try:
            for a in fields:self.remember(n,a,1,'B')
        except Exception:
            self.restore(n)
            raise
        return 'Veteran production / infantry and vehicles'
    def apply_selection(self,n):
        require(n in ('Make elite','Speed increase','Normal speed','Protect selection','Remove protection'),'Unsupported MO option')
        return super().apply_selection(n)
    def prune(self):
        tracked=[(key,r) for key,r in self.original.items() if r[3]]
        if not tracked:return
        actors=set(self.vec(0xA8EC78))
        h=self.check()
        for key,(_,_,_,obj,identity) in tracked:
            if obj not in actors or self.val(obj+0x21c)!=h or (self.val(obj),self.val(obj+16))!=identity:
                self.original.pop(key,None)
    def restore(self,n,only=0):
        self.prune()
        super().restore(n,only)
    def tick(self):
        self.prune()
        super().tick()
        if self.reveal and self.reveal.done<len(self.reveal.cells):self.reveal.step(self)
    def object_write(self,p,v,f,h):
        if f=='d':
            for off,name,new in [(0x158,'Protect selection',1000.),(0x580,'Speed increase',2.5)]:
                record=self.original.get((name,p))
                if not record or record[3]!=p-off:continue
                obj=record[3]
                require(obj in self.vec(0xA8EC78) and self.val(obj+0x21c)==h and record[4]==(self.val(obj),self.val(obj+16)),'Selection changed')
                require(v in (new,record[0]) and (off==0x158 or self.val(obj) in MOBILE))
                return True
        if f=='i' and v==1 and p-0x2f4 in self.field.rapid:
            obj=p-0x2f4
            require(obj in self.vec(0xA8EC78) and self.val(obj) in MOBILE|{BUILD} and self.val(obj+0x21c)==h and self.val(obj+16)==self.field.rapid[obj],'Selection changed')
            return True
        return False
    def put(self,p,v,f='i'):
        session=self.session
        h=self.check()
        require(session and session==self.session and self.val(HOUSE)==h,'Player changed')
        if p==h+0x30c and f=='i' and 0<=v<=100000000:pass
        elif f=='i' and p==h+0x53a4 and 0<=v<=1000000:pass
        elif f=='B' and p-h in (0x5778,0x2bf,0x2c0) and v in (0,1):pass
        elif self.object_write(p,v,f,h):pass
        elif f=='f' and v==2.:
            obj=p-0x150
            require(obj in self.selected() and self.val(obj) in MOBILE and self.val(obj+0x21c)==h,'Not your unit')
        else:
            require(f=='i' and v in (53,1),'Shared write blocked')
            factory=p-(0x24 if v==53 else 0x34)
            require(factory in self.vec(0xA83E30) and self.val(factory+0x6c)==h,'Not your factory')
            item=self.val(factory+0x58)
            require(item and self.val(item) in MOBILE|{BUILD} and self.val(item+0x21c)==h,'Not your order')
            require(not self.val(factory+0x70,'B') and not self.val(factory+0x5c,'B') and self.val(factory+0x6c)==h,'Queue changed')
        super().put(p,v,f)

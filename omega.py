"""Mental Omega offline controls. No changes to lobby settings or shared rules."""
from pathlib import Path
import re,sys,hashlib,ctypes,time
from yuri import Yuri,require,HOUSE,MOBILE,BUILD,SHIELD,IC,LEASE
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
RANGE='Build beyond base'
MOTION_HASH="cdf85a5205c3f177f58f2cabfb59c060bbed76cb1dc5fd1459a4f0bc4dd59557"
RANGE_HASH='716a571e9e1d671359c54fe0c1dedd863599e2f5fb84be98e38e24089cee5395'
ALLOWED=set(ACTIONS)|{RANGE,'Connect','Command menu','All off','Selection menu'}
class Omega(Yuri):
    modes=(0,5)
    def __init__(self,pid,api):
        d=Path(api.process_path(pid)).parent
        require(version(d)=='3.3.6','Unsupported Mental Omega')
        for name,digest in [('Ares.dll','93ce890f387a6c1b3240a2dd7b674f25fec5a0e96f0b0d0306796b2edf7b5b83'),('cncnet5mo.dll','3a7ab9168bec02aca54337c6cbf2e97ed3911c2f83618fae091a5b994fbf0a54'),('Resources/GameOptions.ini','93a3f539a5b341c583c62b69338ced84ab3b37c61618a18f293bd7232593fd4a')]:
            require(hashlib.sha256((d/name).read_bytes()).hexdigest()==digest,'Unknown or modified MO files')
        super().__init__(pid,api)
        self.clone_log=self.range_dir=None
        try:
            log=d/'OvercommandClone.log'
            digest=hashlib.sha256((d/'OvercommandClone.dll').read_bytes()).hexdigest()
            if digest in (RANGE_HASH,MOTION_HASH):self.range_dir=d
            if (digest in (MOTION_HASH,RANGE_HASH,'3fb2d04e85dc9476ed9e1441e152e4297c96222e7fadfeaf92fd45406b88857d')
                and b'OvercommandClone=1099' in (d/'KeyboardMD.ini').read_bytes().splitlines()
                and log.stat().st_mtime_ns >= (d/'OvercommandClone.dll').stat().st_mtime_ns):
                self.clone_log=log
                keys=(d/'KeyboardMD.ini').read_bytes().splitlines()
                if digest==MOTION_HASH and all(k in keys for k in (b'OCPhoneClone=124',b'OCChrono=125',b'OCRestore=126',b'OCRestoreAll=127',b'OCChronoKey=1102',b'OCRestoreKey=1110')):
                    self.motion_dir=d
        except OSError:pass
    def clone_result(self):
        try:
            with self.clone_log.open('rb') as stream:
                stream.seek(max(0,stream.seek(0,2)-65536))
                lines=stream.read().splitlines()
            start=next(i for i in range(len(lines)-1,-1,-1) if lines[i].startswith((b'local ',b'registered ')))
            if lines[start]!=b'local 1':return None
            tail=lines[start+1:]
            if not tail or not tail[0].startswith(b'candidates '):return None
            return tail.count(b'spawn 1'),int(tail[0].split()[1])
        except (OSError,ValueError,StopIteration,IndexError,AttributeError):return None
    def check(self):
        h=super().check()
        require([x for x in self.vec(0xA80228) if x and self.val(x+0x1ec,'B')]==[h],'Exactly one local human required')
        return h
    player_house=check
    def range_ready(self):
        if not getattr(self,'range_dir',None):return False
        try:return (self.range_dir/'OvercommandRange.ready').read_text().strip()==str(self.pid)
        except OSError:return False
    def range_pulse(self):
        self.check()
        require(self.range_ready(),'Restart the offline game with the range extension')
        clock=ctypes.windll.kernel32.GetTickCount64
        clock.restype=ctypes.c_ulonglong
        data=' '.join(map(str,(self.pid,*self.session[:3],clock())))
        path=self.range_dir/'OvercommandRange.state'
        temp=path.with_suffix('.tmp')
        temp.write_text(data,encoding='ascii')
        temp.replace(path)
        self.next_range=time.monotonic()+1
    def stop_range(self):
        if RANGE in getattr(self,'enabled',set()) and self.range_ready():
            try:(self.range_dir/'OvercommandRange.state').unlink(missing_ok=True)
            except OSError:pass
        self.enabled.discard(RANGE)
    def set(self,n,on):
        if n==RANGE:
            if not on:return self.stop_range()
            self.range_pulse()
            self.enabled.add(n)
            return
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
        if hasattr(self,'enabled'):self.stop_range()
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
        if n=="Game speed":return self.restore_speed()
        self.prune()
        super().restore(n,only)
    def tick(self):
        self.prune()
        super().tick()
        if RANGE in self.enabled and time.monotonic()>=self.next_range:self.range_pulse()
        if self.reveal and self.reveal.done<len(self.reveal.cells):self.reveal.step(self)
    def object_write(self,p,v,f,h):
        if f=='i':
            for index,delta in enumerate((0,8)):
                record=self.original.get((SHIELD,p-delta))
                if not record:continue
                old,new,_,obj,identity=record
                require(obj+IC==p-delta and obj in self.vec(0xA8EC78) and self.shield_valid(obj,identity,h))
                require(new[1]==LEASE and v in (old[index],new[index],0))
                return True
        if f=='d':
            for off,name,new in [(0x580,'Speed increase',2.5)]:
                record=self.original.get((name,p))
                if not record or record[3]!=p-off:continue
                obj=record[3]
                require(obj in self.vec(0xA8EC78) and self.val(obj+0x21c)==h and record[4]==(self.val(obj),self.val(obj+16)),'Selection changed')
                require(v in (new,record[0]) and self.val(obj) in MOBILE)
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
    def game_speed(self,level=None):
        self.check()
        address=0xA8EB60
        raw=self.val(address,'i')
        require(0<=raw<=6,'Unknown game speed')
        if level is None:return 6-raw
        require(type(level) is int and 0<=level<=6,'Speed must be 0 to 6')
        if level!=6-raw:
            Yuri.put(self,address,6-level)
            self.original.setdefault(('Game speed',address),(raw,6-level,'i',0,None))
            first=self.original[('Game speed',address)][0]
            self.original[('Game speed',address)]=(first,6-level,'i',0,None)
            require(self.val(address,'i')==6-level,'Speed change rejected')
        return level
    def restore_speed(self):
        rec=self.original.get(('Game speed',0xA8EB60))
        if rec:
            if self.game_speed()==6-rec[1]:Yuri.put(self,0xA8EB60,rec[0])
            self.original.pop(('Game speed',0xA8EB60),None)
        return self.game_speed()

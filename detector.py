from pathlib import Path
import hashlib
from functools import lru_cache
KNOWN={
'0a279098555fa593aaa66b5d6041ed7215bb097a9142fc72b0db0cf9785861e5':('game.exe','RA2 1.006','1.08','live'),
'06f994965ebde56116d5d53b2e8ffb0c999124166ad99032566cc33d7f83ccdb':('game.exe','RA2 alternate','1.08','unsupported'),
'b969cfc718781ff79bb5720b419949ead47ade19356deedcbc75b6d9ffc3f496':('gamemd.exe','Yuri 1.001','1.11','rules'),
'f717f43a6d63abddef23c4aa98626a80f7bc830092158f4c573e50d5161fc553':('gamemd-spawn.exe','CnCNet','1.23','blocked')}
NAMES=tuple(set(k[0] for k in KNOWN.values()))+('game-spawn.exe',)
@lru_cache(16)
def fingerprint(path,mtime,size):
    with open(path,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def identify(path):
    p=Path(path)
    if p.name.lower()=='gamemd.exe' and any((p.parent/n).exists() for n in ('MentalOmegaClient.exe','RA2MO.ini','expandmo99.mix')):
        from omega import version
        return ('Mental Omega',version(p.parent),'mo_live' if version(p.parent)=='3.3.6' else 'unsupported'),'Skirmish'
    st=p.stat()
    sha=fingerprint(p,st.st_mtime_ns,st.st_size)
    info=KNOWN.get(sha)
    if info and info[0]==p.name.lower():return info[1:],sha
    return (p.name,'unknown','unsupported'),sha
def choose(items):
    if not items:return ('','idle',None)
    if len(items)>1:return ('Multiple games','blocked',None)
    pid,path=items[0]
    (game,version,mode),sha=identify(path)
    if mode=='mo_live':return (f'{game} {version}',mode,pid)
    return (f'{game}  /  File {version}  /  {sha[:8]}',mode,pid)

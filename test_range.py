from test_owner import *
from pathlib import Path
from tempfile import TemporaryDirectory
from omega import RANGE
with TemporaryDirectory() as tmp:
 x.clear();x.range_dir=Path(tmp);x.pid=42
 state=x.range_dir/'OvercommandRange.state'
 ready=x.range_dir/'OvercommandRange.ready'
 deny(lambda:x.set(RANGE,True))
 ready.write_text('42')
 for mode in (0,5):
  x.clear();x.m[MODE]=mode
  x.set(RANGE,True)
  assert x.state(RANGE) and list(map(int,state.read_text().split()[:4]))==[42,*x.session[:3]]
  x.set(RANGE,False)
  assert not state.exists()
  x.set(RANGE,True);x.reset();assert not state.exists()
 for mode in (3,4):
  x.m[MODE]=mode
  deny(lambda:x.set(RANGE,True))
 x.m[MODE]=5;x.m[ai+0x1ec]=1
 deny(lambda:x.set(RANGE,True))
 assert not state.exists()
 print('Range on/off, session, multiplayer and local ownership tests passed')

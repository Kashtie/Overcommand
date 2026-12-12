from test_owner import *
import trainer as t,tempfile,os
os.environ['LOCALAPPDATA']=tempfile.mkdtemp()
x.clear();x.m[MODE]=0;x.field.active=False
a=t.App();a.scan=lambda:None;a.mode='mo_live';a.target=x;a.update_session()
a.combo.current(1);a.quick()
for dense in (True,False):
 a.dense=dense;a.draw()
 n='Free spending'
 for b in [dict(a.indicators)[n],dict(a.quickbuttons)[n]]:
    base=b.master['bg']
    a.flags[n].set(True);a.refresh()
    assert b.master['bg']=='#10523F' and b['text']==t.tr('ON')
    a.flags[n].set(False);a.refresh()
    assert b.master['bg']==base and b['text']==t.tr('OFF')
 x.field.rapid[1]=2
 x.original[('Protect selection',2)]=(0,1,'i',0,None)
 a.refresh()
 for name in ('Rapid fire','Protect selection'):assert dict(a.indicators)[name].lit
 assert not dict(a.indicators)['Make elite'].lit
 x.clear();a.refresh()
 assert not any(b.lit for n,b in a.indicators)
a.target=None;a.quit()
print('Active, idle, one-time, selection, reset and overlay colors passed')

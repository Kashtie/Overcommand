from test_owner import *
import trainer as t,tempfile,os
from pathlib import Path
os.environ['LOCALAPPDATA']=tempfile.mkdtemp()
x.range_ready=lambda:True;x.clear();x.m[MODE]=0;x.clone_log=Path('OvercommandClone.log')
a=t.App();a.scan=lambda:None;x.field.active=False;a.mode='mo_live';a.target=x;a.update_session()
a.root.update()
for lang in ['English','עברית']:
 t.LANG=lang
 for size in ['1120x820','1024x720','760x1370','760x640','760x530','1366x680']:
    a.root.geometry(size);a.root.update();a.draw();a.root.update()
    clipped=[]
    for n,b in a.indicators:
        for w in b.master.winfo_children():
            if isinstance(w,t.tk.Label) and w.winfo_reqwidth()>w.winfo_width()+1:clipped.append(w['text'])
    print(lang,size,a.body.winfo_reqheight(),a.canvas.winfo_height(),a.density(),clipped)
    assert 1<a.body.winfo_reqheight()<=a.canvas.winfo_height() and not clipped and len(a.indicators)==19
a.switch_view();assert len(a.indicators)==19
a.target=None;a.quit()


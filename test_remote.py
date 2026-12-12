from test_owner import *
import sys,os,tempfile,time,threading,traceback,http.client,json

import trainer as t,remote
from playwright.sync_api import sync_playwright
os.environ['LOCALAPPDATA']=tempfile.mkdtemp()
x.clear();x.m[MODE]=0;x.m[0xA8EB60]=2;x.field.active=False;x.pid=123;x.alive=lambda:True
x.motion_dir=True
x.range_ready=lambda:True
received=[]
a=t.App();a.native_command=received.append;a.scan=lambda:None;a.mode='mo_live';a.target=x;a.profiles={'Fast':['Instant units']};a.update_session()
r=a.remote=remote.Remote('127.0.0.1',testing=True)
code=r.code
def post(route,key,data={},origin=None):
 c=http.client.HTTPConnection(r.host,timeout=5)
 c.request('POST','/'+route,json.dumps(data),{'Content-Type':'application/json','Origin':origin or r.url,'Authorization':'Bearer '+key})
 resp=c.getresponse();result=resp.status,json.loads(resp.read());c.close();return result
errors=[]
def work():
 try:
  assert post('pair','bad')[0]==403 and post('pair',code,origin='http://other')[0]==403
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='chrome',headless=True,timeout=10000)
   page=browser.new_page(viewport={'width':360,'height':780},is_mobile=True,has_touch=True)
   page.set_default_timeout(5500)
   page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(r.url+'/#'+code)
   page.wait_for_selector('.act')
   assert page.locator('.act').count()==22
   for name in t.NATIVE:
    page.locator('.act').filter(has_text=t.NATIVE[name][1]).click()
    time.sleep(.32)
    assert received[-1]==name
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   assert post('pair',code)[0]==403
   token=r.token
   assert post('act',token,dict(epoch='old',kind='off'))[0]==409
   time.sleep(.25)
   page.locator('.act[aria-pressed=false]').first.click()
   page.wait_for_selector('.on')
   time.sleep(.25)
   page.locator('#off').click()
   page.wait_for_selector('.on',state='detached')
   time.sleep(.25)
   page.select_option('#profiles','Fast')
   page.wait_for_selector('.on')
   a.notice_queue.put(('action','Instant units'))
   page.wait_for_selector('.on',state='detached')
   page.locator('.star').first.click()
   page.wait_for_selector('.star.fav')
   time.sleep(.3)
   page.locator('#speed').focus()
   page.keyboard.press('ArrowRight')
   page.wait_for_function("document.getElementById('level').textContent=='5 / 6'")
   time.sleep(.8)
   assert x.game_speed()==5
   page.set_viewport_size({'width':1280,'height':800})
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   print('Browser pairing, mobile and tablet layout, profiles and two-way controls passed')
   browser.close()
 except Exception:errors.append(traceback.format_exc())
th=threading.Thread(target=work,daemon=True)
with patch.object(Yuri,'put',write):
 th.start()
 while th.is_alive():a.root.update();time.sleep(.01)
 a.target=None;a.quit()
if errors:raise AssertionError(errors)

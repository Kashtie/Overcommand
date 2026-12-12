import os,tempfile,trainer as t,remote,http.client
os.environ['LOCALAPPDATA']=tempfile.mkdtemp()
a=t.App()
try:
 a.phone_panel()
 r=a.remote
 assert r and len(a.qr.find_all())>100
 c=http.client.HTTPConnection(r.host,timeout=3)
 c.request('GET','/')
 response=c.getresponse()
 assert response.status==200 and r.code.encode() not in response.read()
 a.start_remote()
 assert r.stopped and a.remote.code
 a.stop_remote()
 print('QR drawing, local IPv4, regeneration and disconnect passed')
finally:a.quit()

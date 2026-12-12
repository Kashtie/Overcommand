"""Opt-in LAN remote. Only the Tk thread touches the trainer."""
import ipaddress,json,queue,secrets,socket,threading,time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

def private(ip):
    addr=ipaddress.IPv4Address(ip)
    return any(addr in ipaddress.ip_network(block) for block in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))

def addresses():
    try:return sorted({ip for ip in socket.gethostbyname_ex(socket.gethostname())[2] if private(ip)})
    except OSError:return []

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,code,data=None):
        page=isinstance(data,bytes)
        raw=data if page else json.dumps(data,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',('text/html' if page else 'application/json')+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def valid(self):
        return self.headers.get('Host')==self.server.host and not self.server.stopped
    def do_GET(self):
        if not self.valid() or self.path!='/':return self.reply(404)
        self.reply(200,self.server.page)
    def do_POST(self):
        r=self.server
        if not self.valid() or self.headers.get('Origin')!=r.url or self.headers.get('Content-Type')!='application/json':return self.reply(403)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=2048:return self.reply(400)
            data=json.loads(self.rfile.read(size))
            if type(data)!=dict:return self.reply(400)
        except (ValueError,RecursionError):return self.reply(400)
        auth=self.headers.get('Authorization','')
        ip=self.client_address[0]
        with r.lock:
            now=time.monotonic()
            if self.path=='/pair':
                if not r.code or now>r.deadline or not secrets.compare_digest(auth.encode(),('Bearer '+r.code).encode()):return self.reply(403)
                r.code=None
                r.token=secrets.token_urlsafe(32)
                r.peer=ip
                r.last=now
                return self.reply(200,{'key':r.token})
            if not r.token or ip!=r.peer or now-r.last>900 or not secrets.compare_digest(auth.encode(),('Bearer '+r.token).encode()):return self.reply(403)
            r.last=now
            if self.path not in ('/state','/act'):return self.reply(404)
            if self.path=='/act':
                if now-r.last_action<.14:return self.reply(429)
                r.last_action=now
        answer=queue.Queue(1)
        try:
            r.jobs.put_nowait((now,self.path,data,answer))
            status,result=answer.get(timeout=2)
        except (queue.Full,queue.Empty):return self.reply(503)
        self.reply(status,result)

class Remote(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,ip,testing=False):
        if not private(ip) and not (testing and ip=='127.0.0.1'):raise ValueError('Choose a private IPv4 address')
        self.page=Path(__file__).with_name('remote.html').read_bytes()
        self.lock=threading.Lock()
        self.slots=threading.BoundedSemaphore(8)
        self.stopped=False
        self.jobs=queue.Queue(4)
        self.code=secrets.token_urlsafe(24)
        self.deadline=time.monotonic()+120
        self.token=self.peer=None
        self.last=self.last_action=0
        super().__init__((ip,0),Handler)
        self.host='%s:%d'%self.server_address
        self.url='http://'+self.host
        threading.Thread(target=self.serve_forever,args=(.1,),daemon=True).start()
    def verify_request(self,request,address):
        request.settimeout(3)
        return private(address[0]) or self.server_address[0]==address[0]=='127.0.0.1'
    def process_request(self,request,address):
        if self.slots.acquire(False):super().process_request(request,address)
        else:self.shutdown_request(request)
    def process_request_thread(self,*args):
        try:super().process_request_thread(*args)
        finally:self.slots.release()
    def handle_error(self,*args):pass
    def stop(self):
        self.stopped=True
        self.token=self.code=None
        self.shutdown()
        self.server_close()
    def pump(self,callback):
        for _ in range(4):
            try:when,path,data,answer=self.jobs.get_nowait()
            except queue.Empty:return
            if self.stopped or time.monotonic()-when>1.5:answer.put((503,{}));continue
            try:answer.put((200,callback(path,data)))
            except (ValueError,OSError,KeyError,TypeError):answer.put((409,{}))
            except Exception:answer.put((500,{}))

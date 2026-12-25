"""One-command, loopback-only dashboard. No network feeds or research-project imports."""
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from threading import Thread,RLock
import argparse,json,time,os,uuid,hashlib
from datetime import datetime,timezone
from replay import Replay
HERE=Path(__file__).resolve().parent
class Journal:
    def __init__(self,root):self.root=Path(root);self.path=None
    def __call__(self,record):
        if record['type']=='reset':
            self.root.mkdir(exist_ok=True);self.path=self.root/('session_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8]+'.jsonl')
        with self.path.open('a',encoding='utf8') as f:f.write(json.dumps(record,separators=(',',':'),allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())
class Session:
    def __init__(self):self.journal=Journal(HERE/'sessions');self.replay=Replay(journal=self.journal);self.lock=RLock();self.next_tick=time.monotonic()+1;self.stop=False;self.error=None
    def clock(self):
        while not self.stop:
            with self.lock:
                now=time.monotonic()
                if self.replay.playing and now>=self.next_tick:
                    try:self.replay.control('tick');self.next_tick=now+1/self.replay.speed
                    except Exception as e:self.replay.playing=False;self.error='Journal/replay stopped safely: '+str(e)
            time.sleep(.025)
    def control(self,name,value):
        with self.lock:
            if self.error and name in {'play','step','tick'}:raise ValueError(self.error+' Resolve the issue and reset before playing.')
            try:result=self.replay.control(name,value)
            except Exception as e:self.replay.playing=False;self.error=str(e);raise
            if name=='reset':self.error=None
            self.next_tick=time.monotonic()+1/self.replay.speed;return result

def make_server(port=8765):
    session=Session()
    class Handler(BaseHTTPRequestHandler):
        def handle(self):
            try:super().handle()
            except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError):pass # closed test/client tab, not a replay failure
        def safe_host(self):return self.headers.get('Host','').split(':')[0] in {'localhost','127.0.0.1'}
        def send(self,code,data,kind='application/json; charset=utf-8'):
            body=json.dumps(data,allow_nan=False).encode() if kind.startswith('application/json') else data
            self.send_response(code);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('Content-Security-Policy',"default-src 'self' data: blob:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'");self.end_headers();self.wfile.write(body)
        def do_GET(self):
            if not self.safe_host():return self.send(403,{'error':'Loopback host required.'})
            route=self.path.split('?')[0]
            if route=='/api/state':
                with session.lock:state=session.replay.snapshot()
                state['logging']={'durable_before_next_reveal':not bool(session.error),'error':session.error};return self.send(200,state)
            if route=='/api/export':
                with session.lock:return self.send(200,session.replay.export())
            files={'/':('web/index.html','text/html; charset=utf-8'),'/app.js':('web/app.js','text/javascript; charset=utf-8'),'/styles.css':('web/styles.css','text/css; charset=utf-8'),'/demo':('docs/index.html','text/html; charset=utf-8')}
            if route not in files:return self.send(404,{'error':'Not found.'})
            path,kind=files[route];p=HERE/path
            if not p.exists():return self.send(404,{'error':'Synthetic portable demo has not yet been built.'})
            return self.send(200,p.read_bytes(),kind)
        def do_POST(self):
            if not self.safe_host():return self.send(403,{'error':'Loopback host required.'})
            origin=self.headers.get('Origin');allowed={f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'}
            if origin and origin not in allowed:return self.send(403,{'error':'Same-origin local request required.'})
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=16384:raise ValueError('Invalid request size.')
                arg=json.loads(self.rfile.read(size))
                if self.path=='/api/control':return self.send(200,session.control(arg['action'],arg.get('value')))
                return self.send(404,{'error':'Not found.'})
            except (ValueError,KeyError,AssertionError,OSError,RuntimeError) as e:return self.send(400,{'error':str(e)})
        def log_message(self,format,*args):pass
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler);server.session=session;Thread(target=session.clock,daemon=True).start();return server

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8765);arg=parser.parse_args();server=make_server(arg.port)
    print(f'5K Labs Market Replay v0.1: http://127.0.0.1:{server.server_port}',flush=True);print('Synthetic only at launch. Localhost only; no broker or market-data connection. Ctrl+C to stop.',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.session.stop=True;server.server_close()

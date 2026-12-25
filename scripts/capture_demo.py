"""Capture the actual synthetic terminal using isolated headless Chrome.
No existing browser profile, desktop applications, broker or external service is used.
The complete standard replay is shown; no trade outcomes select frames.
"""
from pathlib import Path
import base64,io,json,os,shutil,subprocess,time,urllib.request,hashlib
import websocket
from PIL import Image
HERE=Path(__file__).resolve().parents[1];OUT=HERE/'assets';PROFILE=HERE/'.browser-profile-capture'
class Browser:
    def __init__(self):
        PROFILE.mkdir(exist_ok=True);portfile=PROFILE/'DevToolsActivePort'
        if portfile.exists():portfile.unlink()
        chrome=Path(os.environ.get('CHROME_BINARY') or shutil.which('google-chrome') or shutil.which('chromium') or 'C:/Program Files/Google/Chrome/Application/chrome.exe')
        self.process=subprocess.Popen([str(chrome),'--headless=new','--disable-gpu','--disable-background-networking','--disable-sync','--no-first-run','--no-default-browser-check','--remote-debugging-address=127.0.0.1','--remote-debugging-port=0','--user-data-dir='+str(PROFILE),'about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        end=time.monotonic()+25
        while not portfile.exists() and time.monotonic()<end:time.sleep(.1)
        if not portfile.exists():raise RuntimeError('Isolated Chrome did not expose a loopback DevTools endpoint.')
        self.port=int(portfile.read_text().splitlines()[0]);self.i=0;self.events=[]
        tabs=json.load(urllib.request.urlopen(f'http://127.0.0.1:{self.port}/json/list'))
        tab=next(t for t in tabs if t['type']=='page');self.ws=websocket.create_connection(tab['webSocketDebuggerUrl'],timeout=15,suppress_origin=True)
        self.call('Page.enable');self.call('Runtime.enable');self.call('Network.enable')
    def call(self,method,params=None):
        self.i+=1;ident=self.i;self.ws.send(json.dumps({'id':ident,'method':method,'params':params or {}}))
        while True:
            x=json.loads(self.ws.recv())
            if x.get('id')==ident:
                if 'error' in x:raise RuntimeError(x['error'])
                return x.get('result',{})
            self.events.append(x)
    def js(self,code):
        r=self.call('Runtime.evaluate',{'expression':code,'returnByValue':True,'awaitPromise':True})
        if r.get('exceptionDetails'):raise RuntimeError(r['exceptionDetails'])
        return r.get('result',{}).get('value')
    def device(self,w,h,mobile=False):
        self.call('Emulation.setDeviceMetricsOverride',{'width':w,'height':h,'deviceScaleFactor':1,'mobile':mobile});time.sleep(.15)
    def navigate(self,url):
        self.call('Page.navigate',{'url':url});end=time.monotonic()+20
        while time.monotonic()<end:
            try:
                if self.js('Boolean(window.replayDebug)'):return
            except RuntimeError:pass
            time.sleep(.15)
        raise RuntimeError('Replay UI did not render.')
    def screenshot(self,path=None):
        data=base64.b64decode(self.call('Page.captureScreenshot',{'format':'png','captureBeyondViewport':False})['data'])
        if path:Path(path).write_bytes(data)
        return data
    def click(self,id):self.js(f"document.getElementById({json.dumps(id)}).click()");time.sleep(.25)
    def until(self,condition):
        end=time.monotonic()+8
        while time.monotonic()<end:
            if self.js(condition):return
            time.sleep(.1)
        raise AssertionError('UI condition not reached: '+condition)
    def close(self):
        try:self.call('Browser.close')
        except Exception:pass
        self.ws.close()
        try:self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:self.process.terminate()

def capture():
 b=Browser();states=[];images=[];durations=[];checks=[]
 try:
  b.device(1440,1000);b.navigate((HERE/'docs/index.html').as_uri())
  assert b.js('window.replayDebug.cursor')==30
  checks.append('Browser-only file launch without backend')
  b.click('step');assert b.js('window.replayDebug.cursor')==31
  b.js("document.getElementById('speed').value='8';document.getElementById('speed').dispatchEvent(new Event('change',{bubbles:true}))")
  b.click('play');time.sleep(.6);b.click('play');n=b.js('window.replayDebug.cursor');time.sleep(.3);assert b.js('window.replayDebug.cursor')==n and n>31
  b.click('reset');assert b.js('window.replayDebug.cursor')==30 and not b.js('window.replayDebug.playing')
  checks.append('Step, adjustable speed, play/pause and reset verified')
  # Recording segment: every chronological candle from the standard warm-up to EOF.
  # Recorder canvas is hidden; pixels come from actual browser screenshots, unmodified.
  mime=b.js("['video/mp4;codecs=avc1.42001E','video/mp4'].find(t=>MediaRecorder.isTypeSupported(t))")
  if not mime:raise RuntimeError('Installed Chrome lacks MP4 MediaRecorder support')
  b.js("""window.captureCanvas=document.createElement('canvas');captureCanvas.width=1440;captureCanvas.height=1000;window.captureContext=captureCanvas.getContext('2d');window.captureStream=captureCanvas.captureStream(0);window.captureChunks=[];window.captureRecorder=new MediaRecorder(captureStream,{mimeType:"""+json.dumps(mime)+""",videoBitsPerSecond:1600000});captureRecorder.ondataavailable=e=>{if(e.data.size)captureChunks.push(e.data)};captureRecorder.start();true""")
  last=time.monotonic()
  for i in range(331):
   if i>0:b.js("document.getElementById('step').click()")
   # Show the same uninterrupted replay, then scroll to its explanation and journal.
   if i==190:b.js("window.scrollTo(0,document.querySelector('.accountability').getBoundingClientRect().top+scrollY-16)")
   if i==275:b.js('window.scrollTo(0,0)')
   raw=b.screenshot();debug=b.js('window.replayDebug');states.append(debug)
   if i%50==0:print('Captured cursor',debug['cursor'],flush=True)
   b.js("new Promise(resolve=>{const im=new Image();im.onload=()=>{captureContext.drawImage(im,0,0);captureStream.getVideoTracks()[0].requestFrame();resolve(true)};im.src='data:image/png;base64,"+base64.b64encode(raw).decode()+"'})")
   if i%3==0:
    image=Image.open(io.BytesIO(raw)).convert('RGB');image.thumbnail((720,500));images.append(image.quantize(colors=48));now=time.monotonic();durations.append(max(60,int((now-last)*100)*10));last=now
   if i==0:b.screenshot(OUT/'desktop-hero.png')
   time.sleep(.045)
  assert [s['cursor'] for s in states]==list(range(30,361))
  assert set(['observe','hypothesis','confirmation','simulated entry','exit/invalidation','review'])<=set(s['stage'] for s in states)
  payload=b.js("new Promise(resolve=>{captureRecorder.onstop=async()=>{const a=new Uint8Array(await new Blob(captureChunks,{type:'video/mp4'}).arrayBuffer());let s='';for(let i=0;i<a.length;i+=8192)s+=String.fromCharCode(...a.subarray(i,i+8192));resolve(btoa(s))};captureRecorder.stop()})")
  (OUT/'desktop-walkthrough.mp4').write_bytes(base64.b64decode(payload))
  images[0].save(OUT/'desktop-replay.gif',save_all=True,append_images=images[1:],duration=120,loop=0,optimize=True,disposal=1)
  checks.append('Uncut standard fixture recorded from cursor30 through360; every candle retained in MP4')
  b.device(390,844,True);b.click('reset');b.screenshot(OUT/'mobile.png');assert b.js('document.documentElement.scrollWidth<=innerWidth+1')
  b.device(320,740,True);assert b.js('document.documentElement.scrollWidth<=innerWidth+1');checks.append('390px and320px layouts without horizontal overflow')
  # Verify the produced media in the actual browser, including silence.
  b.device(1440,1000);b.navigate((HERE/'docs/index.html').as_uri())
  media=b.js("new Promise((resolve,reject)=>{const v=document.createElement('video');v.muted=true;v.onloadedmetadata=()=>resolve({width:v.videoWidth,height:v.videoHeight,duration:v.duration,audioBytes:v.webkitAudioDecodedByteCount||0,audioTracks:v.audioTracks?v.audioTracks.length:0});v.onerror=()=>reject(Error('MP4 decode failed'));v.src='"+(OUT/'desktop-walkthrough.mp4').as_uri()+"';document.body.append(v)})")
  assert media['width']==1440 and media['height']==1000 and media['duration']>5 and media['audioTracks']==0
  checks.append('MP4 decoded in Chrome, 1440x1000, silent recording')
  exceptions=[e for e in b.events if e.get('method')=='Runtime.exceptionThrown'];assert not exceptions,exceptions
  urls=[e['params']['request']['url'] for e in b.events if e.get('method')=='Network.requestWillBeSent'];external=[u for u in urls if not u.startswith(('file:','data:','blob:'))];assert not external,external
  result={'status':'PASS','checks':checks,'fixture_seed':52301,'recorded_cursor_range':[30,360],'recorded_every_candle':True,'recorded_states':sorted(set(s['stage'] for s in states)),'browser_frames':len(states),'gif_frames':len(images),'gif_playback_seconds':len(images)*.12,'gif_timing':'Uniform 120ms/frame, every third captured candle; MP4 retains all331 frames','video':media,'video_mime':mime,'javascript_errors':0,'external_resource_requests':[],'synthetic_only':True,'capture_type':'Actual headless Chrome desktop viewport; screenshot frames encoded without annotations; no OS desktop/personal chrome captured','public_media':[p.name for p in OUT.glob('*') if p.suffix in ['.png','.gif','.mp4']]}
  (HERE/'docs/render-verification.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
 finally:b.close()
if __name__=='__main__':capture()

"""Build a browser-only synthetic demo from chronological engine snapshots."""
from pathlib import Path
import csv,hashlib,json
from dataclasses import asdict
from replay import Replay
HERE=Path(__file__).resolve().parent

def build():
 r=Replay(warmup=0);frames=[]
 while r._advance():
  s=r.snapshot()
  for key in ['candles','forecast','log','forecast_log','errors','rules']:s.pop(key,None)
  frames.append(s)
 rules=r.snapshot()['rules']
 for f in frames:f['rules']=rules
 bundle=dict(version='0.1',synthetic_only=True,frames=frames,candles=[b.chart() for b in r.rows],forecasts=[f.public() for f in r.forecasts],decisions=r.engine.logs,errors=r.errors,trades=r.engine.trades)
 data=json.dumps(bundle,separators=(',',':'),allow_nan=False).replace('</','<\/')
 html=(HERE/'web/index.html').read_text(encoding='utf8').replace('<link rel="stylesheet" href="/styles.css">','<style>'+(HERE/'web/styles.css').read_text(encoding='utf8')+'</style>').replace('<script src="/app.js"></script>','<script>window.REPLAY_BUNDLE='+data+';</script><script>'+(HERE/'web/app.js').read_text(encoding='utf8')+'</script>')
 (HERE/'docs/index.html').write_bytes(html.encode('utf8'))
 with (HERE/'fixtures/eurusd_synthetic.csv').open('w',newline='',encoding='utf8') as f:
  w=csv.DictWriter(f,fieldnames=list(asdict(r.rows[0])),lineterminator='\n');w.writeheader()
  for row in r.rows:w.writerow(asdict(row))
 m=dict(version='0.1',synthetic_only=True,fixture_seed=52301,candles=len(r.rows),paths_per_forecast=1000,displayed_paths_per_forecast=12,horizon_minutes=15,forecasts=len(r.forecasts),resolved_forecasts=len(r.errors),roundtrips=len(r.engine.trades),states=sorted(set(f['engine']['stage'] for f in frames)),fixture_sha256=hashlib.sha256((HERE/'fixtures/eurusd_synthetic.csv').read_bytes()).hexdigest(),source_sha256={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in ['data.py','forecast.py','engine.py','replay.py','web/index.html','web/app.js','web/styles.css']})
 (HERE/'docs/demo_manifest.json').write_bytes(json.dumps(m,indent=2).encode('utf8'))
 print(json.dumps(m,indent=2));return bundle
if __name__=='__main__':build()

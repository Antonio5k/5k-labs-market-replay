from pathlib import Path
import csv,json
from data import synthetic
ROOT=Path(__file__).resolve().parents[1]

def test_public_build_is_synthetic_and_self_contained():
 html=(ROOT/'docs/index.html').read_text(encoding='utf8')
 assert '"synthetic_only":true' in html
 assert '<script src=' not in html and '<link rel="stylesheet"' not in html
 assert 'importForm' not in html and '/api/import' not in html
 m=json.loads((ROOT/'docs/demo_manifest.json').read_text())
 assert m['fixture_seed']==52301 and m['candles']==360 and m['paths_per_forecast']==1000

def test_fixture_matches_seeded_generator():
 with (ROOT/'fixtures/eurusd_synthetic.csv').open() as f:rows=list(csv.DictReader(f))
 assert len(rows)==360
 for source,row in zip(synthetic(),rows):
  assert source.time.isoformat(' ')==row['time']
  for key in source.__dataclass_fields__:
   if key!='time':assert getattr(source,key)==float(row[key])

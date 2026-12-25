from dataclasses import replace
from datetime import datetime,timedelta,timezone
import json,csv
import numpy as np
import pytest
from data import synthetic,candle,validate,PIP
from engine import Engine,RULES
from forecast import create
from replay import Replay
T=datetime(2024,5,16,7,tzinfo=timezone.utc)

def test_fixture_seed_and_quotes():
    assert synthetic()==synthetic()
    x=validate(synthetic());assert len(x)==360
    assert all(abs((b.ask_open-b.bid_open)/PIP-.8)<1e-8 for b in x)

def test_future_suffix_cannot_change_current_state_or_paths():
    a=synthetic();b=a[:90]+[replace(x,**{k:getattr(x,k)*1.15 for k in x.__dataclass_fields__ if k!='time'}) for x in a[90:]]
    r1=Replay(a);r2=Replay(b)
    while r1.cursor<90:
        assert r1.snapshot()==r2.snapshot();r1.control('step');r2.control('step')
    assert r1.snapshot()==r2.snapshot()

def test_paths_reproducible_and_past_only():
    history=synthetic()[:60];a=create(history,60,0,1,history[-1].close+.0008,history[-1].close-.0004);b=create(history,60,0,1,history[-1].close+.0008,history[-1].close-.0004)
    assert a==b and a.paths==1000 and a.horizon==15 and len(a.median)==15
    assert a.target_first_count+a.invalidation_first_count+a.neither_count==1000
    assert a.target_first_probability==a.target_first_count/1000
    assert a.trailing_returns==59
    assert np.isclose(a.mu,np.diff(np.log([x.close for x in history])).mean())

def test_control_pause_step_speed_reset():
    r=Replay();initial=json.dumps(r.export(),sort_keys=True);c=r.cursor
    r.control('tick');assert r.cursor==c
    r.control('play');r.control('tick');assert r.cursor==c+1
    r.control('pause');r.control('tick');assert r.cursor==c+1
    r.control('step');assert r.cursor==c+2 and not r.playing
    r.control('speed',8);assert r.speed==8
    r.control('reset');assert r.cursor==30 and not r.playing and r.speed==8
    assert json.dumps(r.export(),sort_keys=True)==initial
    with pytest.raises(ValueError):r.control('speed',100)
    with pytest.raises(ValueError):r.control('seek',9999)

def test_immutable_snapshot_and_forecast_horizon():
    r=Replay();snap=r.snapshot();frozen=json.dumps(snap,sort_keys=True);forecast=r.forecasts[0];original=forecast.public();assert not r.errors
    while r.cursor<35:r.control('step')
    assert not r.errors;r.control('step');assert r.errors[0]['forecast_cursor']+15==r.errors[0]['resolved_cursor']
    for _ in range(40):r.control('step')
    assert json.dumps(snap,sort_keys=True)==frozen and forecast.public()==original
    assert all(f.cursor<=r.cursor for f in r.forecasts)
    assert all(x['resolved_cursor']<=r.cursor for x in r.errors)

@pytest.mark.parametrize('direction',[-1,1])
@pytest.mark.parametrize('movement',[-2,0,2])
def test_bid_ask_allowance_and_cash_ledger(direction,movement):
    e=Engine();e.pending={'direction':direction,'fill_index':0,'decision_time':(T-timedelta(minutes=1)).isoformat()}
    b0=candle(T,1.1,1.10001,1.09999,1.1);e.consume(b0,0,[b0]);assert e.position is not None
    assert e.cash<100000 and e.position.margin>0
    p=1.1+movement*PIP;b1=candle(T+timedelta(minutes=1),p,p+.00001,p-.00001,p);e.close(b1,1,b1.bid_close if direction==1 else b1.ask_close,'Unit-test liquidation')
    expected=direction*movement-1.3 #0.8pip quote spread +0.5pip extra allowance
    assert e.trades[-1]['net_pips']==pytest.approx(expected)
    assert e.cash-100000==pytest.approx(expected,abs=1e-8)
    assert e.position is None

@pytest.mark.parametrize('direction',[-1,1])
def test_double_touch_stop_first(direction):
    e=Engine();e.pending={'direction':direction,'fill_index':0,'decision_time':(T-timedelta(minutes=1)).isoformat()};b=candle(T,1.1,1.102,1.098,1.1);e.consume(b,0,[b])
    assert e.position is None and e.trades[-1]['reason'].startswith('Invalidation')
    assert e.trades[-1]['net_pips']==pytest.approx(-4.5)

def test_adverse_gap_never_gets_free_stop_fill():
    e=Engine();e.pending={'direction':1,'fill_index':0,'decision_time':(T-timedelta(minutes=1)).isoformat()};a=candle(T,1.1,1.10001,1.09999,1.1);e.consume(a,0,[a]);stop=e.position.stop
    b=candle(T+timedelta(minutes=1),1.0993,1.09931,1.09929,1.0993);e.consume(b,1,[a,b]);tr=e.trades[-1]
    assert tr['exit_fill']==b.bid_open<stop and tr['net_pips']<-4.5

def test_flat_abstains_and_terminal_liquidation_is_paid():
    flat=[candle(T+timedelta(minutes=i),1.1,1.10001,1.09999,1.1) for i in range(80)];r=Replay(flat)
    while r._advance():pass
    assert not r.engine.trades and r.engine.cash==100000
    r=Replay()
    while r._advance():pass
    assert r.engine.position is None and r.engine.pending is None and not r.playing
    assert r.engine.cash-100000==pytest.approx(sum(t['net_pnl_usd'] for t in r.engine.trades),abs=1e-7)
    assert all(datetime.fromisoformat(t['entry_time'])>datetime.fromisoformat(t['decision_time']) for t in r.engine.trades)
    assert set(x['cursor'] for x in r.engine.logs)==set(range(1,r.cursor+1)), 'Every revealed candle must have a decision/observation record'
    end=r.cursor;r.control('play');r.control('tick');assert r.cursor==end and not r.playing

def test_time_exit_and_review_have_no_free_reset():
    e=Engine();e.pending={'direction':1,'fill_index':0,'decision_time':(T-timedelta(minutes=1)).isoformat()};h=[]
    for i in range(16):
        b=candle(T+timedelta(minutes=i),1.1,1.10001,1.09999,1.1);h.append(b);e.consume(b,i,h)
    assert len(e.trades)==1 and '15-minute' in e.trades[0]['reason']
    assert e.cash==pytest.approx(99998.7) and e.stage=='review'

def test_missing_minutes_rejected():
    rows=synthetic()[:50];rows[20]=replace(rows[20],time=rows[19].time)
    with pytest.raises(AssertionError,match='Missing/duplicate'):validate(rows)

def test_durable_journal_commits_before_the_next_reveal(tmp_path):
    from app import Journal
    j=Journal(tmp_path);r=Replay(synthetic(n=50),journal=j)
    records=[json.loads(x) for x in j.path.read_text().splitlines()]
    assert records[0]['type']=='reset' and records[-1]['cursor']==30
    r.control('step');records=[json.loads(x) for x in j.path.read_text().splitlines()]
    assert [x['cursor'] for x in records[1:]]==list(range(1,32))
    assert records[-1]['forecast']['cursor']==31
    assert all(x['cursor']<=31 for x in records)
    old=j.path;r.control('reset');assert j.path!=old and old.exists()

def test_journal_failure_blocks_further_reveals():
    def failed(record):
        if record['type']=='reveal_commit' and record['cursor']==31:raise OSError('synthetic disk failure')
    r=Replay(journal=failed)
    with pytest.raises(OSError):r.control('step')
    assert r.fault and not r.playing and r.cursor==31
    with pytest.raises(RuntimeError,match='faulted'):r.control('step')
    assert r.cursor==31
    r.control('reset');assert r.cursor==30 and r.fault is None

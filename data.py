"""Seeded synthetic fixtures only. No market-data importer."""
from dataclasses import dataclass
from datetime import datetime,timedelta,timezone
import math
import numpy as np
PIP=.0001
@dataclass(frozen=True)
class Candle:
    time: datetime
    open: float
    high: float
    low: float
    close: float
    bid_open: float
    bid_high: float
    bid_low: float
    bid_close: float
    ask_open: float
    ask_high: float
    ask_low: float
    ask_close: float
    @property
    def end(self):return self.time+timedelta(minutes=1)
    def chart(self):return {'t':self.time.isoformat(),'o':round(self.open,6),'h':round(self.high,6),'l':round(self.low,6),'c':round(self.close,6)}

def candle(t,o,h,l,c,spread_pips=.8):
    s=spread_pips*PIP/2
    return Candle(t,o,h,l,c,o-s,h-s,l-s,c-s,o+s,h+s,l+s,c+s)

def synthetic(seed=52301,n=360):
    """Illustrative cyclical drift plus seeded noise. No real research observations."""
    rng=np.random.default_rng(seed);t=datetime(2024,5,16,6,45,tzinfo=timezone.utc);price=1.08425;rows=[]
    for i in range(n):
        drift=.19*math.sin(i/17)+.11*math.sin(i/41)
        move=(drift+rng.normal(0,.68))*PIP;o=price;c=max(.1,o+move)
        wick=rng.uniform(.12,.65)*PIP;h=max(o,c)+wick;l=min(o,c)-wick*rng.uniform(.6,1.4)
        rows.append(candle(t+timedelta(minutes=i),o,h,l,c));price=c
    return rows

def validate(rows):
    for i,b in enumerate(rows):
        assert b.time.tzinfo is not None and b.time.utcoffset()==timedelta(0),'UTC required'
        assert b.time.second==0 and b.time.microsecond==0,'Minute boundary required'
        fields=[getattr(b,n) for n in b.__dataclass_fields__ if n!='time']
        assert all(math.isfinite(x) and x>0 for x in fields),'Invalid price'
        for prefix in ['', 'bid_', 'ask_']:
            get=lambda f:getattr(b,prefix+f)
            assert get('low')<=min(get('open'),get('close'))<=max(get('open'),get('close'))<=get('high'),'Invalid OHLC'
        assert b.bid_open<=b.ask_open and b.bid_close<=b.ask_close,'Crossed quotes'
        if i:assert b.time-rows[i-1].time==timedelta(minutes=1),'Missing/duplicate M1 minute; no forward-fill'
    return rows

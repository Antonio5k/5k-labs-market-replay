"""Chronological replay controller. Forecasts are frozen before any subsequent reveal."""
from datetime import timedelta
from zoneinfo import ZoneInfo
import numpy as np
from data import synthetic,validate,PIP
from engine import Engine,RULES
from forecast import create

class Replay:
    def __init__(self,rows=None,metadata=None,warmup=30,journal=None):
        self.rows=validate(rows if rows is not None else synthetic());self.metadata=metadata or {'mode':'synthetic','label':'SYNTHETIC · SEED 52301','seed':52301};self.warmup=min(warmup,len(self.rows));self.speed=1.;self.journal=journal;self.reset()
    def reset(self):
        self.cursor=0;self.playing=False;self.engine=Engine();self.history=[];self.forecasts=[];self.errors=[];self.current_forecast=None;self.fault=None
        if self.journal:self.journal({'type':'reset','source':self.metadata,'rules':RULES,'cursor':0})
        for _ in range(self.warmup):self._advance()
        return self.snapshot() if self.history else None
    def _advance(self):
        if self.fault:raise RuntimeError('Replay is faulted; resolve the journal error and reset before revealing more candles.')
        if self.cursor>=len(self.rows):self.playing=False;return False
        old_log=len(self.engine.logs);old_errors=len(self.errors);old_trades=len(self.engine.trades)
        b=self.rows[self.cursor];index=self.cursor;self.history.append(b);self.cursor+=1
        self.engine.consume(b,index,self.history)
        # At a predeclared replay end, scheduled liquidation costs are never waived.
        if self.cursor==len(self.rows):
            if self.engine.position:
                p=self.engine.position;self.engine.close(b,index,b.bid_close if p.direction==1 else b.ask_close,'Scheduled replay-end liquidation')
            if self.engine.pending:
                self.engine.log(index,b.end,'order_expired','Replay ended before the strictly later entry quote. No order was filled.');self.engine.pending=None;self.engine.hypothesis=None;self.engine.stage='review'
            self.playing=False
        for f in self.forecasts[-16:]:
            if f.cursor+f.horizon==self.cursor:
                actual=b.close;err=(actual-f.median[-1])/PIP
                self.errors.append(dict(forecast_id=f.id,forecast_cursor=f.cursor,resolved_cursor=self.cursor,asof=f.asof,resolved_at=b.end.isoformat(),predicted_median=f.median[-1],actual=actual,error_pips=err,absolute_error_pips=abs(err),inside_90_band=f.p05[-1]<=actual<=f.p95[-1]))
        d,t,s=self.engine.barriers();f=create(self.history,self.cursor,len(self.forecasts),d,t,s,quote_barriers=self.engine.position is not None)
        if f:self.forecasts.append(f);self.current_forecast=f
        if self.journal:
            try:self.journal(dict(type='reveal_commit',cursor=self.cursor,asof=b.end.isoformat(),decisions=self.engine.logs[old_log:],forecast=f.public() if f else None,resolved_forecasts=self.errors[old_errors:],trades=self.engine.trades[old_trades:]))
            except Exception as e:self.playing=False;self.fault=str(e);raise
        return True
    def control(self,action,value=None):
        if action=='step':self.playing=False;self._advance()
        elif action=='tick':
            if self.playing:self._advance()
        elif action=='play':self.playing=self.cursor<len(self.rows)
        elif action=='pause':self.playing=False
        elif action=='reset':return self.reset()
        elif action=='speed':
            value=float(value)
            if value not in {.5,1,2,4,8}:raise ValueError('Speed must be 0.5,1,2,4 or8 candles per second.')
            self.speed=value
        else:raise ValueError('Unknown replay control.')
        return self.snapshot()
    def snapshot(self):
        b=self.history[-1];now=b.end;ldn=now.astimezone(ZoneInfo('Europe/London'));ny=now.astimezone(ZoneInfo('America/New_York'));eu=7<=ldn.hour<16;us=8<=ny.hour<17
        session='EUROPE × US' if eu and us else 'EUROPE' if eu else 'US' if us else 'OFF-HOURS'
        f=self.current_forecast;resolved=self.errors[-30:]
        return dict(cursor=self.cursor,total=len(self.rows),now=now.isoformat(),playing=self.playing,speed=self.speed,source=self.metadata,candles=[x.chart() for x in self.history[-70:]],quote={'bid':b.bid_close,'ask':b.ask_close,'mid':b.close,'spread_pips':(b.ask_close-b.bid_close)/PIP},session=session,london=ldn.strftime('%H:%M'),new_york=ny.strftime('%H:%M'),engine=self.engine.public(b),forecast=f.public() if f else None,forecast_id=f.id if f else None,log=self.engine.logs[-20:],log_count=len(self.engine.logs),forecast_count=len(self.forecasts),forecast_log=[dict(id=x.id,cursor=x.cursor,asof=x.asof,median15=x.median[-1],seed=x.seed) for x in self.forecasts[-8:]],errors=self.errors[-5:],error_count=len(self.errors),forecast_metrics={'resolved':len(self.errors),'mae_pips':float(np.mean([x['absolute_error_pips'] for x in resolved])) if resolved else None,'band_coverage':float(np.mean([x['inside_90_band'] for x in resolved])) if resolved else None},rules=RULES)
    def export(self):return dict(version='0.1',source=self.metadata,cursor=self.cursor,observed_through=self.history[-1].end.isoformat(),rules=RULES,decisions=self.engine.logs,forecasts=[x.public() for x in self.forecasts],resolved_forecasts=self.errors,trades=self.engine.trades,account=self.engine.public(self.history[-1]))

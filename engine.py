"""Illustrative rule engine; a candle is received only when the replay clock reveals it."""
from dataclasses import dataclass,asdict
from datetime import timedelta
from data import PIP
RULES={'warmup':30,'lookback':5,'hypothesis_trigger_pips':1.5,'confirmation_closes':2,'confirmation_buffer_pips':.35,'hypothesis_expiry_bars':5,'opposing_move_pips':1.5,'stop_pips':4.,'target_pips':8.,'maximum_holding_minutes':15,'entry_latency_minutes':1,'units_eur':10000.,'capital_usd':100000.,'allowance_per_leg_pips':.25,'synthetic_spread_pips':.8}
@dataclass
class Position:
    direction:int
    entry:float
    entry_time:str
    entry_index:int
    decision_time:str
    target:float
    stop:float
    margin:float
    entry_fee:float

class Engine:
    def __init__(self):
        self.stage='observe';self.hypothesis=None;self.pending=None;self.position=None;self.logs=[];self.trades=[];self.cash=RULES['capital_usd'];self.review_until=-1;self.last_explanation='Observe completed candles. Staying flat during warm-up.';self.opposing='No hypothesis to oppose.'
    def log(self,index,time,event,message,**extra):
        self.logs.append(dict(id=len(self.logs),cursor=index+1,time=time.isoformat() if hasattr(time,'isoformat') else time,event=event,message=message,**extra));self.last_explanation=message
    def open(self,b,index):
        order=self.pending;d=order['direction'];fill=b.ask_open if d==1 else b.bid_open;u=RULES['units_eur'];margin=u*fill;fee=u*PIP*RULES['allowance_per_leg_pips']
        if self.cash<margin+fee:
            self.log(index,b.time,'abstain','Insufficient fully funded simulation collateral. Order cancelled.');self.pending=None;self.hypothesis=None;self.stage='review';self.review_until=index+1;return
        self.cash-=margin+fee;self.position=Position(d,fill,b.time.isoformat(),index,order['decision_time'],fill+d*RULES['target_pips']*PIP,fill-d*RULES['stop_pips']*PIP,margin,fee)
        self.pending=None;self.hypothesis=None;self.stage='simulated entry';self.log(index,b.time,'simulated_entry',f"Simulated {'long' if d==1 else 'short'} entered on the next strictly later opening quote. Both-side spread is already in the quotes.",fill=fill,direction=d,decision_time=order['decision_time'],entry_fee_usd=fee)
    def close(self,b,index,fill,reason,at_open=False):
        p=self.position;u=RULES['units_eur'];exit_fee=u*PIP*RULES['allowance_per_leg_pips'];quote=p.direction*u*(fill-p.entry);net=quote-p.entry_fee-exit_fee;self.cash+=p.margin+quote-exit_fee
        t=b.time if at_open else b.end
        self.trades.append(dict(id=len(self.trades),entry_cursor=p.entry_index+1,exit_cursor=index+1,entry_time=p.entry_time,decision_time=p.decision_time,reported_exit_time=t.isoformat(),exit_window_start=b.time.isoformat(),exit_window_end=b.end.isoformat(),exit_time_precision='opening quote' if at_open else 'M1 OHLC/close; exact intrabar touch time unknown',direction=p.direction,units_eur=u,entry_fill=p.entry,exit_fill=fill,quoted_pnl_usd=quote,entry_fee_usd=p.entry_fee,exit_fee_usd=exit_fee,net_pnl_usd=net,net_pips=net/(u*PIP),reason=reason,cash_after=self.cash))
        self.position=None;self.stage='exit/invalidation';self.review_until=index+1;self.log(index,t,'exit',f'{reason}. The simulated roundtrip is closed; both execution allowances are charged.',fill=fill,net_pnl_usd=net,reason=reason)
    def consume(self,b,index,history):
        """history ends at b. No fixture or future data is accepted by this engine."""
        assert history[-1] is b and len(history)==index+1
        if self.pending and index==self.pending['fill_index']:self.open(b,index)
        if self.position:
            p=self.position;long=p.direction==1;op=b.bid_open if long else b.ask_open;hi=b.bid_high if long else b.ask_high;lo=b.bid_low if long else b.ask_low
            if (long and op<=p.stop) or (not long and op>=p.stop):self.close(b,index,op,'Stop crossed at opening gap',True)
            elif (long and lo<=p.stop) or (not long and hi>=p.stop):self.close(b,index,p.stop,'Invalidation touched (stop-first if both barriers touch)')
            elif (long and hi>=p.target) or (not long and lo<=p.target):self.close(b,index,p.target,'Target touched (illustrative limit fill)')
            elif index-p.entry_index+1>=RULES['maximum_holding_minutes']:self.close(b,index,b.bid_close if long else b.ask_close,'Predeclared 15-minute time exit')
            else:
                self.stage='simulated entry';move=(b.close-b.open)/PIP*p.direction;self.opposing=f"Latest candle {'opposes' if move<0 else 'supports'} position by {abs(move):.1f} pips; fixed barriers remain unchanged."
                self.log(index,b.end,'hold','Hold the simulated position with its fixed target, stop and time exit. '+self.opposing)
            return
        if self.pending:
            self.stage='confirmation';self.opposing='Confirmed order is already scheduled; no hindsight cancellation.';self.log(index,b.end,'wait_for_quote','Confirmation is recorded. Await the strictly later opening quote; no fill at an already observed price.');return
        if index<=self.review_until:
            self.stage='review';self.opposing='Flat after exit. One-candle review cooldown.'
            self.log(index,b.end,'review','Review the completed decision and its costs. No new position during the cooldown.');return
        if len(history)<RULES['warmup']:
            self.stage='observe'
            self.log(index,b.end,'observe',f'Observe completed candle {len(history)}/30. Warm-up uses only revealed data; remain flat.')
            return
        last_move=(b.close-history[-2].close)/PIP
        if self.hypothesis:
            h=self.hypothesis;d=h['direction'];age=index-h['index'];against=(b.close-h['anchor'])/PIP*d
            self.opposing=f"Latest move {last_move:+.1f} pips; {'opposing' if last_move*d<0 else 'supporting'} the {('long' if d==1 else 'short')} idea."
            if against<=-RULES['opposing_move_pips'] or age>=RULES['hypothesis_expiry_bars']:
                why='Opposing move invalidated the idea' if against<=-RULES['opposing_move_pips'] else 'Confirmation window expired'
                self.log(index,b.end,'hypothesis_invalidated',why+'. Stayed flat; no fill or trading cost.');self.hypothesis=None;self.stage='exit/invalidation';self.review_until=index+1;return
            qualifies=against>=RULES['confirmation_buffer_pips'] and last_move*d>0
            h['confirmed']=h['confirmed']+1 if qualifies else 0
            if h['confirmed']>=RULES['confirmation_closes']:
                self.stage='confirmation';self.pending=dict(direction=d,fill_index=index+2,decision_time=b.end.isoformat());self.log(index,b.end,'confirmation','Two supporting closes confirmed the illustrative hypothesis. Order scheduled one minute after this decision; no current-price fill.',direction=d,fill_index=index+2)
            else:
                self.stage='hypothesis';self.log(index,b.end,'wait',f"Confirmation {h['confirmed']}/2. Wait for consecutive closes beyond the anchor; abstain until confirmed.")
            return
        drift=(b.close-history[-1-RULES['lookback']].close)/PIP
        if abs(drift)>=RULES['hypothesis_trigger_pips']:
            d=1 if drift>0 else -1;self.hypothesis=dict(direction=d,anchor=b.close,index=index,confirmed=0,created=b.end.isoformat(),expires=(b.end+timedelta(minutes=5)).isoformat(),target=b.close+d*RULES['target_pips']*PIP,stop=b.close-d*RULES['opposing_move_pips']*PIP)
            self.stage='hypothesis';self.log(index,b.end,'hypothesis',f"Observed five-minute drift {drift:+.1f} pips. Form a {'long' if d==1 else 'short'} hypothesis; this is not yet a position.",direction=d,anchor=b.close)
        else:
            self.stage='observe';self.opposing=f'Five-minute drift {drift:+.1f} pips is below the fixed 1.5-pip trigger.'
            self.log(index,b.end,'abstain','Evidence is below the predeclared trigger. Remain flat; no simulated costs.')
    def barriers(self):
        if self.position:return self.position.direction,self.position.target,self.position.stop
        if self.hypothesis:return self.hypothesis['direction'],self.hypothesis['target'],self.hypothesis['stop']
        return 0,None,None
    def marked_equity(self,b):
        p=self.position
        if p is None:return self.cash
        liq=b.bid_close if p.direction==1 else b.ask_close
        return self.cash+p.margin+p.direction*RULES['units_eur']*(liq-p.entry)-RULES['units_eur']*PIP*RULES['allowance_per_leg_pips']
    def public(self,b):
        d,target,stop=self.barriers();return dict(stage=self.stage,hypothesis=dict(self.hypothesis) if self.hypothesis else None,position=asdict(self.position) if self.position else None,pending=dict(self.pending) if self.pending else None,confirmation=(self.hypothesis or {}).get('confirmed',2 if self.pending or self.position else 0),direction=d,target=target,invalidation=stop,explanation=self.last_explanation,opposing=self.opposing,cash=self.cash,reserved=self.position.margin if self.position else 0,marked_equity=self.marked_equity(b),realized_pnl=sum(x['net_pnl_usd'] for x in self.trades),closed_trades=len(self.trades))

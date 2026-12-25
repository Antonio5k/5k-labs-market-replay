"""Seeded, past-only Gaussian log-return scenario fan. Not a trading signal."""
from dataclasses import dataclass,asdict
import numpy as np
from data import PIP
@dataclass(frozen=True)
class Forecast:
    id: int
    cursor: int
    asof: str
    seed: int
    paths: int
    horizon: int
    trailing_returns: int
    mu: float
    sigma: float
    origin: float
    median: tuple
    p05: tuple
    p95: tuple
    samples: tuple
    direction: int
    target: float|None
    invalidation: float|None
    barrier_basis: str
    target_first_probability: float|None
    target_first_count: int
    invalidation_first_count: int
    neither_count: int
    def public(self):return asdict(self)

def create(history,cursor,ident,direction=0,target=None,invalidation=None,base_seed=97001,quote_barriers=True):
    closes=np.asarray([b.close for b in history[-61:]],float);ret=np.diff(np.log(closes))
    if len(ret)<20:return None
    mu=float(ret.mean());sigma=float(ret.std(ddof=1));seed=base_seed+cursor*7919;rng=np.random.default_rng(seed)
    values=closes[-1]*np.exp(np.cumsum(rng.normal(mu,sigma,(1000,15)),axis=1));q=np.quantile(values,[.05,.5,.95],axis=0)
    wins=losses=0;prob=None
    if direction and target is not None and invalidation is not None:
        spread=(history[-1].ask_close-history[-1].bid_close)/2
        exits=values-direction*spread if quote_barriers else values
        a=exits>=target if direction==1 else exits<=target;b=exits<=invalidation if direction==1 else exits>=invalidation
        hit_a=np.where(a.any(axis=1),a.argmax(axis=1),16);hit_b=np.where(b.any(axis=1),b.argmax(axis=1),16)
        wins=int(((hit_a<hit_b)&(hit_a<16)).sum());losses=int(((hit_b<=hit_a)&(hit_b<16)).sum());prob=wins/1000
    rounded=lambda x:tuple(float(round(v,7)) for v in x)
    basis='quote-side' if direction and quote_barriers else 'midpoint hypothesis' if direction else 'no active barriers'
    return Forecast(ident,cursor,history[-1].end.isoformat(),seed,1000,15,len(ret),mu,sigma,float(closes[-1]),rounded(q[1]),rounded(q[0]),rounded(q[2]),tuple(rounded(p) for p in values[:12]),direction,target,invalidation,basis,prob,wins,losses,1000-wins-losses)

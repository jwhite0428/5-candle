import time, math, requests
from datetime import datetime
API='https://api.elections.kalshi.com/trade-api/v2'
def get(url,params=None):
 r=requests.get(url,params=params,timeout=10); r.raise_for_status(); return r.json()
def candles():
 now=int(time.time())//60*60
 rows=get('https://api.exchange.coinbase.com/products/BTC-USD/candles',{'granularity':60})
 c=sorted([r for r in rows if r[0]<now],key=lambda r:r[0])[-5:]
 if len(c)!=5 or [r[0] for r in c]!=list(range(now-300,now,60)): raise ValueError('Missing or stale completed candles')
 return c

def score(c):
 # Coinbase: timestamp, low, high, open, close, volume
 s={}; directions=[]
 for i,(_,l,h,o,k,v) in enumerate(c):
  span=max(h-l,1e-9); directions.append((k-o)/span)
 s['Weighted candle bodies']=sum((i+1)*v for i,v in enumerate(directions))/15*30
 s['Close progression']=sum(1 if b[4]>a[4] else -1 if b[4]<a[4] else 0 for a,b in zip(c,c[1:]))/4*20
 s['High / low structure']=sum((1 if b[2]>a[2] else -1 if b[2]<a[2] else 0)+(1 if b[1]>a[1] else -1 if b[1]<a[1] else 0) for a,b in zip(c,c[1:]))/8*20
 _,l,h,o,k,v=c[-1]; span=max(h-l,1e-9)
 s['Latest wick rejection']=((min(o,k)-l)-(h-max(o,k)))/span*15
 s['Five candle net move']=max(-1,min(1,(k-c[0][3])/max(sum(r[2]-r[1] for r in c)/5,1e-9)))*15
 return sum(s.values()),s

def stamp(t): return datetime.fromisoformat(t.replace('Z','+00:00')).timestamp()
def market():
 ms=get(API+'/markets',{'series_ticker':'KXBTC15M','status':'open','limit':100})['markets']; now=time.time()
 active=[m for m in ms if stamp(m['open_time'])<=now<stamp(m['close_time'])]
 if not active: raise ValueError('No active Kalshi BTC 15m market')
 return min(active,key=lambda m:stamp(m['close_time']))
def quote(m,side):
 x=m.get(side+'_ask_dollars'); return float(x) if x is not None else float(m.get(side+'_ask') or 0)/100

def decision(s,spot,target,left,threshold=35):
 if left<90: return 'WAIT','Less than 90 seconds left'
 if target is None: return 'WAIT','Official strike missing'
 if s>=threshold and spot>target: return 'YES','Bullish candles and above strike'
 if s<=-threshold and spot<target: return 'NO','Bearish candles and below strike'
 return 'WAIT','Candle score or strike alignment insufficient'

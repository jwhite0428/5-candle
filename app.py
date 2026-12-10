import streamlit as st, time, math, sqlite3, pandas as pd, plotly.graph_objects as go
from engine import *
st.set_page_config(page_title='BTC FIVE',layout='centered')
st.markdown('''<style>.block-container{padding:1.2rem .8rem;max-width:650px} [data-testid="stMetricValue"]{font-size:1.35rem} </style>''',unsafe_allow_html=True)
st.title('BTC FIVE · 15M')
st.caption('Five completed 1-minute candles • Paper only • Hold to settlement')
threshold=st.slider('Minimum candle score',20,80,35,5)
maxask=st.slider('Maximum entry price (¢)',20,95,75,5)/100
run=st.toggle('Automatic paper entries',value=True)
@st.fragment(run_every=10)
def dashboard():
 try:
  c=candles(); s,parts=score(c); m=market(); spot=float(get('https://api.exchange.coinbase.com/products/BTC-USD/ticker')['price']); left=int(stamp(m['close_time'])-time.time()); target=m.get('floor_strike'); target=float(target) if target is not None else None
  side,reason=decision(s,spot,target,left,threshold)
  a,b=st.columns(2); a.metric('BTC spot',f'${spot:,.2f}'); b.metric('Time left',f'{max(left,0)//60}:{max(left,0)%60:02d}')
  a,b=st.columns(2); a.metric('Kalshi strike',f'${target:,.2f}' if target is not None else 'Unavailable'); b.metric('Distance',f'${spot-target:+,.2f}' if target is not None else '—')
  st.subheader(f'{side} · {s:+.0f}/100'); st.caption(reason+' • Score is not a probability')
  fig=go.Figure(go.Candlestick(x=[datetime.fromtimestamp(r[0]).strftime('%H:%M') for r in c],open=[r[3] for r in c],high=[r[2] for r in c],low=[r[1] for r in c],close=[r[4] for r in c])); fig.update_layout(height=260,margin=dict(l=0,r=0,t=5,b=0),xaxis_rangeslider_visible=False,template='plotly_dark'); st.plotly_chart(fig,use_container_width=True)
  for k,v in parts.items(): st.write(f'{k}: **{v:+.1f}**')
  y,n=quote(m,'yes'),quote(m,'no'); st.write(f'YES ask: {y:.0%} · NO ask: {n:.0%}')
  with sqlite3.connect('paper.db') as db:
   db.execute('CREATE TABLE IF NOT EXISTS trades (ticker TEXT PRIMARY KEY, side TEXT, price REAL, qty INTEGER, fee REAL, score REAL, result TEXT, pnl REAL)')
   for ticker,sd,p,q,f in db.execute('SELECT ticker,side,price,qty,fee FROM trades WHERE result IS NULL').fetchall():
    try:
     result=get(API+'/markets/'+ticker)['market'].get('result')
     if result in ('yes','no'): db.execute('UPDATE trades SET result=?,pnl=? WHERE ticker=?',(result,q*((1 if sd==result else 0)-p)-f,ticker))
    except Exception: pass
   if run and side!='WAIT':
    p=quote(m,side.lower()); q=math.floor(10/p) if 0<p<1 else 0
    while q>0 and q*p+math.ceil(7*q*p*(1-p)-1e-9)/100>10: q-=1
    if 0<p<=maxask and q>0:
     fee=math.ceil(7*q*p*(1-p)-1e-9)/100; db.execute('INSERT OR IGNORE INTO trades VALUES (?,?,?,?,?,?,NULL,NULL)',(m['ticker'],side.lower(),p,q,fee,s))
    else: st.caption('Paper entry skipped: ask unavailable or above limit')
   df=pd.read_sql_query('SELECT * FROM trades ORDER BY rowid DESC',db)
  closed=df[df.result.notna()]; a,b=st.columns(2); a.metric('Paper P&L',f'${closed.pnl.sum():+.2f}'); b.metric('Win rate',f'{(closed.side==closed.result).mean():.0%}' if len(closed) else '—'); st.caption(f'{len(closed)} settled · {len(df)-len(closed)} open')
  st.dataframe(df,use_container_width=True,hide_index=True); st.download_button('Export history',df.to_csv(index=False),'btc_five_history.csv','text/csv')
 except Exception as e: st.warning(f'Data unavailable: {e}. No new trade recorded.')
dashboard()

import pandas as pd, plotly.express as px, streamlit as st
st.set_page_config(page_title='Zippto Night Owl', layout='wide')
@st.cache_data
def load():
    return pd.read_parquet('data/orders_clean.parquet')
d = load()
st.title(':violet[Zippto Night Owl] 🦉')
st.markdown(':red-background[Night 00:00-04:00]  :blue-background[Day]')
s = st.sidebar
city = s.multiselect('City', sorted(d.city.unique()))
band = s.multiselect('Hour band (IST)', sorted(d.hour_band.unique()))
grp = s.multiselect('Experiment group', ['control','free_delivery'])
weeks = sorted(pd.to_datetime(d.week).dt.date.unique())
lo, hi = s.select_slider('Week starting', weeks, value=(pd.Timestamp('2026-09-28').date(), weeks[-1]))
wk = pd.to_datetime(d.week).dt.date
f = d[(wk>=lo)&(wk<=hi)]
for col, sel in [('city',city),('hour_band',band),('experiment_group',grp)]:
    if sel: f = f[f[col].isin(sel)]
if f.empty: st.warning('No orders match these filters.'); st.stop()
n = f.groupby('customer_id').size()
k = st.columns(6)
for c,(label,val) in zip(k, [('Delivered orders',f'{len(f):,}'),('GMV',f'₹{f.gmv.sum()/1e7:.2f} Cr'),('AOV',f'₹{f.gmv.mean():.0f}'),
        ('Margin / order',f'₹{f.cm.mean():.1f}'),('Repeat rate',f'{(n>=2).mean():.1%}'),('On-time',f'{f.on_time.mean():.1%}')]):
    c.metric(label, val, border=True)
st.caption('Margin excludes refunds. Night store cost (₹2,300 per store-night) is split over that store-night’s orders, so with a group or partial-night filter only the matching share is charged. Repeat rate = customers with 2+ orders in this selection.')
def agg(x, by):
    g = x.groupby(by)
    r = g.agg(orders=('order_id','size'), gmv=('gmv','sum'), aov=('gmv','mean'), margin_per_order=('cm','mean'), on_time=('on_time','mean'))
    c = x.groupby(([by] if isinstance(by,str) else by)+['customer_id']).size()
    r['repeat_rate'] = (c>=2).groupby(level=0).mean()
    r['on_time'] *= 100; r['repeat_rate'] *= 100
    return r.reset_index()
metric = st.selectbox('Chart metric', ['margin_per_order','orders','gmv','aov','repeat_rate','on_time'])
a, b = st.columns(2)
hb = agg(f,'hour_band')
hb['period'] = ['Night' if h.startswith('00-04') else 'Day' for h in hb.hour_band]
a.plotly_chart(px.bar(hb, x='hour_band', y=metric, color='period', text_auto='.3s', title='By hour band',
    color_discrete_map={'Night':'#e4572e','Day':'#2e86ab'}).update_xaxes(type='category', categoryorder='category ascending'), width='stretch')
b.plotly_chart(px.line(agg(f,'week'), x='week', y=metric, markers=True, title='By week', color_discrete_sequence=['#7b2cbf']), width='stretch')
st.subheader('Drill-down: city → store → orders')
st.dataframe(agg(f,'city').round(1), hide_index=True, width='stretch')
c1 = st.selectbox('City to open', sorted(f.city.unique()))
x = f[f.city==c1]
st.dataframe(agg(x,'store_id').round(1), hide_index=True, width='stretch')
store = st.selectbox('Store to open', sorted(x.store_id.unique()))
st.dataframe(x[x.store_id==store].sort_values('ts', ascending=False).head(500)[['order_id','ts','experiment_group','gmv','discount','delivery_fee','rider','store_cost','cm','on_time']], hide_index=True, width='stretch')

import bonus
bonus.render(d)

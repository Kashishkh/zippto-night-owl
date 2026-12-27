import re
import pandas as pd, plotly.express as px, streamlit as st

METRICS = {'margin': r'margin|profit|loss|money', 'aov': r'aov|average order|basket', 'on_time': r'on.?time|late',
           'repeat': r'repeat|retention', 'refund': r'refund', 'gmv': r'gmv|sales|revenue', 'orders': r'orders?'}
CITIES = {'Bengaluru': r'bengaluru|bangalore|blr', 'Mumbai': r'mumbai|bombay',
          'Gurugram': r'gurugram|gurgaon', 'Hyderabad': r'hyderabad|hyd\b'}
GROUPS = {'city': r'by city|which city|per city|cities', 'hour_band': r'by hour', 'week': r'by week|weekly|trend',
          'experiment_group': r'by group|free.*control|control.*free'}

def value(x, m):
    if m == 'margin': return x.cm.mean()
    if m == 'aov': return x.gmv.mean()
    if m == 'on_time': return 100*x.on_time.mean()
    if m == 'repeat': return 100*(x.customer_id.value_counts() >= 2).mean()
    if m == 'refund': return 100*x.refund.sum()/x.gmv.sum()
    if m == 'gmv': return x.gmv.sum()
    return len(x)

def answer(d, question):
    t = question.lower()
    metric = next((k for k, p in METRICS.items() if re.search(p, t)), None)
    if not metric:
        return None
    x, used = d[d.since_launch], ['since launch']
    cities = [c for c, p in CITIES.items() if re.search(p, t)]
    if cities: x = x[x.city.isin(cities)]; used += cities
    night, day = re.search(r'\bnight', t), re.search(r'\bday\b|daytime', t)
    if bool(night) != bool(day):
        x = x[x.is_night == bool(night)]; used.append('night' if night else 'day')
    by = next((k for k, p in GROUPS.items() if re.search(p, t)), None)
    if night and day and not by: by = 'is_night'
    free, control = 'free' in t, 'control' in t
    if free != control:
        g = 'free_delivery' if free else 'control'; x = x[x.experiment_group == g]; used.append(g)
    if x.empty: return None
    if by:
        out = pd.DataFrame([{by: k, metric: round(value(part, metric), 2)} for k, part in x.groupby(by)])
    else:
        out = pd.DataFrame([{metric: round(value(x, metric), 2)}])
    return f"Read as: **{metric}** ({', '.join(used)}{', by ' + by if by else ''})", out

def render(d):
    st.divider()
    st.header('Bonus analysis')
    st.caption('This section covers all data since launch and ignores the sidebar filters.')

    st.subheader('Ask the data')
    q = st.text_input('Question', placeholder='margin by city at night')
    st.caption('Rule-based, not a language model. It knows orders, GMV, AOV, margin, on-time, repeat and refund, with city, night/day and group.')
    if q:
        res = answer(d, q)
        if res: st.markdown(res[0]); st.dataframe(res[1], hide_index=True)
        else: st.info('I can’t answer that. Try “refund rate night vs day” or “AOV in Mumbai by week”.')

    st.subheader('Do night users order more during the day?')
    users = pd.read_csv('data/experiment_assignment.csv').customer_id
    adopter = users.isin(d[d.is_night & d.since_launch].customer_id)
    day = d[~d.is_night]
    rows = []
    for label, mask in [('Ordered at night', adopter), ('Never ordered at night', ~adopter)]:
        ids = users[mask]
        for period, part in [('Before launch', day[~day.since_launch]), ('After launch', day[day.since_launch])]:
            rows.append(dict(users=label, period=period, day_orders_per_week=round(part.customer_id.isin(ids).sum()/len(ids)/8, 3)))
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.write('Day ordering was almost the same before and after for both groups, so there is no clear sign of an extra daytime habit. This is observational, not proof.')

    st.subheader('4-week night demand forecast')
    actual = d[d.is_night & d.since_launch].groupby(pd.to_datetime(d.ts).dt.normalize()).size()
    fc = pd.read_csv('data/forecast.csv', parse_dates=['date']).set_index('date').night_orders
    both = pd.concat([actual.rename('orders').to_frame().assign(type='actual'), fc.rename('orders').to_frame().assign(type='forecast')])
    st.plotly_chart(px.line(both, y='orders', color='type'), width='stretch')
    st.caption('Flat recent level with a weekday pattern. Daily error on a 14-day holdout was 3.3%. Holidays and fee changes are not modelled.')

    st.subheader('Which nights of the week do better?')
    n = d[d.is_night & d.since_launch]
    # 00:00-04:00 on Saturday counts as Friday night
    night_of = (pd.to_datetime(n.ts) - pd.Timedelta(hours=4)).dt.day_name()
    t = n.groupby(night_of).agg(orders=('order_id', 'size'), aov=('gmv', 'mean'), margin_per_order=('cm', 'mean'))
    t = t.reindex(['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'])
    t.insert(1, 'orders_per_store_night', t.orders / (16 * 8))
    st.plotly_chart(px.bar(t, y='margin_per_order', title='Night margin per order by night of week'), width='stretch')
    st.dataframe(t.round(1))
    st.caption('Each weekday has 8 nights and 16 night stores. The data does not say whether a customer is a student or employee.')

    st.subheader('Which stores break even at night?')
    n = d[d.is_night & d.since_launch]
    n = n.assign(pre=n.net_revenue.astype(float) - n.rider.astype(float) - n.packaging.astype(float))
    g = n.groupby(['city', 'store_id']).agg(orders_per_night=('pre', 'size'), pre=('pre', 'mean'), total_margin=('cm', 'sum'))
    g['orders_per_night'] /= 56
    g['breakeven_orders'] = 2300 / g.pre
    g['status'] = ['Profit' if m > 0 else 'Loss' for m in g.total_margin]
    st.dataframe(g.drop(columns='pre').round(1))
    st.caption('At the current mix of waived and paid fees, over 56 nights. Assumes the full ₹2,300 is saved if a store closes at night.')

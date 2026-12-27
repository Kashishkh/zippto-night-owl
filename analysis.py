import builtins, os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
_log = open('results.txt', 'w', encoding='utf-8')
def print(*a):  # screen and results.txt, so no shell redirect is needed
    builtins.print(*a); builtins.print(*a, file=_log)
import numpy as np, pandas as pd
from scipy import stats
from etl import con, counts
q = lambda s: con.sql(s).df()
show = lambda title, d: print(f'\n## {title}\n{d.to_string()}')
print(counts)
checks = {
 'order_id unique': "select count(*)-count(distinct order_id) from orders",
 'every city mapped': "select count(*) from valid where city is null",
 'no test customers': "select count(*) from orders where customer_id='C_TEST_QA'",
 'every refund matches a delivered order': "select count(*) from refunds where order_id not in (select order_id from orders)",
 'no night orders before launch': "select count(*) from orders where is_night and not since_launch",
 'every order has a group': "select count(*) from orders where experiment_group is null",
 'store cost adds up': "select (abs(sum(store_cost)-16*56*2300)>1)::int from orders"}
for name, sql in checks.items():
    bad = con.sql(sql).fetchall()[0][0]
    if bad: sys.exit(f'CHECK FAILED: {name} ({bad})')
    print('check passed:', name)
show('Status after cleaning', q("select status,count(*) n from valid group by 1"))
show('Data quality', q("""select (select count(*) from raw where is_test) test_raw,
 (select count(*) from dedup where is_test) test_after_dedup,
 (select count(*) from raw where city not in ('Mumbai','Bengaluru','Gurugram','Hyderabad')) city_variants,
 (select count(*) from valid where status='REFUNDED') refunds, (select count(*) from valid where status='CANCELLED') cancelled"""))
for block in open('sql/02_questions.sql').read().split('-- Q')[1:]:
    head, sql = block.split('\n', 1)
    show('Q' + head, q(sql))
o = q('select * from orders'); p = o[o.since_launch]
cols = ['gmv','discount','net_revenue','rider','packaging','store_cost','cm','refund']
for k in ['hour_band', 'city', ['city','is_night']]:
    show(f'Unit economics by {k}', p.groupby(k)[cols].mean().assign(orders=p.groupby(k).size()).round(2))
sn = p[p.is_night].groupby(['store_id', p.ts.dt.date]).size()
print('\nstore-nights with orders', len(sn), 'min', sn.min(), 'mean', sn.mean())

# ---- experiment: unit of analysis = assigned user ----
a = pd.read_csv('data/experiment_assignment.csv').merge(pd.read_csv('data/customers.csv'), on='customer_id')
def per_user(d, name):
    g = d.groupby('customer_id')
    return pd.DataFrame({name+'n': g.size(), name+'gmv': g.gmv.sum(), name+'cm': (g.net_revenue.sum()-g.rider.sum()-g.packaging.sum()),
                         name+'refund': g.refund.sum()})
u = a.set_index('customer_id')
for name, d in [('pre_', o[~o.since_launch]), ('night_', p[p.is_night]), ('day_', p[~p.is_night]), ('all_', p)]:
    u = u.join(per_user(d, name))
u = u.fillna({c: 0 for c in u.columns if c.startswith(('pre_','night_','day_','all_'))})
u['converted'] = (u.night_n > 0).astype(float)
u['signup_days'] = (pd.to_datetime('2026-09-28') - pd.to_datetime(u.signup_date)).dt.days
T, C = u[u.experiment_group=='free_delivery'], u[u.experiment_group=='control']
def diff(t, c):
    d = t.mean()-c.mean(); se = np.sqrt(t.var()/len(t)+c.var()/len(c))
    return dict(control=c.mean(), free=t.mean(), diff=d, lo=d-1.96*se, hi=d+1.96*se, lift_pct=100*d/c.mean(), p=2*stats.norm.sf(abs(d/se)))
def ratio(num, den):  # delta method, clustered by user
    def m(x):
        r = x[num].sum()/x[den].sum(); return r, ((x[num]-r*x[den]).var()/len(x))/x[den].mean()**2
    (rt,vt),(rc,vc) = m(T), m(C); d, se = rt-rc, np.sqrt(vt+vc)
    return dict(control=rc, free=rt, diff=d, lo=d-1.96*se, hi=d+1.96*se, lift_pct=100*d/abs(rc), p=2*stats.norm.sf(abs(d/se)))
print('\nSRM p', stats.chisquare([len(T), len(C)]).pvalue, 'city balance p', stats.chi2_contingency(pd.crosstab(u.city, u.experiment_group))[1])
show('Balance (pre-launch)', pd.DataFrame({m: diff(T[m], C[m]) for m in ['pre_n','pre_gmv','pre_cm','signup_days']}).T.round(4))
res = {m: diff(T[m], C[m]) for m in ['converted','night_n','night_cm','day_n','day_cm','all_n','all_cm']}
res['night_aov'] = ratio('night_gmv','night_n'); res['night_cm_per_order_ex_store'] = ratio('night_cm','night_n')
show('Effects', pd.DataFrame(res).T.round(4))
u['all_cm_after_refunds'] = u.all_cm - u.all_refund
show('All-day CM per user after refunds', pd.DataFrame({'x': diff(u[u.experiment_group=='free_delivery'].all_cm_after_refunds, u[u.experiment_group=='control'].all_cm_after_refunds)}).T.round(3))

p = p.assign(wk=((p.ts - pd.Timestamp('2026-09-28')).dt.days//7)+1)
w = p[p.is_night].groupby(['customer_id','wk']).size().unstack(fill_value=0).reindex(u.index, fill_value=0)
g = u.experiment_group=='free_delivery'
show('Novelty: weekly night orders/user', pd.DataFrame({k: diff(w.loc[g,k], w.loc[~g,k]) for k in w}).T.round(4))
change = w[[5,6,7,8]].sum(axis=1) - w[[1,2,3,4]].sum(axis=1)
show('Novelty test: (wk5-8 minus wk1-4), free vs control', pd.DataFrame({'x': diff(change[g], change[~g])}).T.round(4))

# ---- bonus 1: day ordering of night adopters (difference-in-differences, observational) ----
adopt = u.converted==1
dd = u.day_n/8 - u.pre_n/8
show('DiD weekly day orders, night adopters vs not', pd.DataFrame({'x': diff(dd[adopt], dd[~adopt])}).T.round(4))
show('pre / post day orders per week', pd.DataFrame({'pre': u.pre_n.groupby(adopt).mean()/8, 'post_day': u.day_n.groupby(adopt).mean()/8}).round(3))

# ---- bonus 2: 4-week night demand forecast ----
daily = p[p.is_night].groupby(p.ts.dt.normalize()).size()
def forecast(train, idx):  # weekday pattern x level of last 2 weeks (flat: no trend extrapolation)
    last = train.iloc[-28:]; f = last.groupby(last.index.dayofweek).mean()/last.mean()
    return pd.Series(train.iloc[-14:].mean()*f.reindex(idx.dayofweek).values, index=idx)
bt = forecast(daily.iloc[:-14], daily.index[-14:])
print('\nbacktest MAPE %', round(100*(abs(bt-daily[-14:])/daily[-14:]).mean(), 1))
fc = forecast(daily, pd.date_range(daily.index[-1]+pd.Timedelta('1D'), periods=28))
show('Weekly night orders actual', daily.resample('W-SUN').sum())
show('Forecast', fc.resample('W-SUN').sum().round())
fc.round(1).rename('night_orders').to_csv('data/forecast.csv', index_label='date')

# ---- robustness: regression adjustment for signup age and pre-period behaviour ----
X = np.column_stack([np.ones(len(u)), g.astype(float)] + [u[c]-u[c].mean() for c in ['signup_days','pre_n','pre_cm']]).astype(float)
show('Adjusted effects', pd.Series({m: np.linalg.lstsq(X, u[m].values.astype(float), rcond=None)[0][1] for m in ['converted','night_n','night_cm','day_n','all_cm']}).to_frame('effect'))
# ---- scenario: every user pays the night fee (behaves like control) ----
sc = []
for city in ['Bengaluru','Mumbai','Gurugram','Hyderabad']:
    cu = u[u.city==city]; c = cu[cu.experiment_group=='control']
    orders = c.night_n.sum()/len(c)*len(cu); pre = c.night_cm.sum()/c.night_n.sum(); fixed = 4*56*2300
    sc.append(dict(city=city, orders_per_store_night=orders/224, breakeven=2300/pre, cm_per_order=pre-fixed/orders, total_cm=pre*orders-fixed))
show('No-waiver scenario by city', pd.DataFrame(sc).round(1))

rng = np.random.default_rng(42); ci = []
for city in ['Bengaluru','Mumbai','Gurugram','Hyderabad']:
    cu = u[u.city==city]; c = cu[cu.experiment_group=='control'][['night_n','night_cm']].to_numpy()
    b = np.array([c[rng.integers(0,len(c),len(c))].mean(axis=0) for _ in range(2000)])
    per = (b[:,1]*len(cu) - 4*56*2300) / (b[:,0]*len(cu))
    ci.append(dict(city=city, lo=np.percentile(per,2.5), hi=np.percentile(per,97.5), chance_profitable=(per>0).mean()))
show('No-waiver margin per order: 95% bootstrap interval (users resampled)', pd.DataFrame(ci).round(2))

md = ['# The 12 answers and their queries', 'Tables `orders`, `raw`, `dedup` are built by `sql/01_clean.sql`.']
for block in open('sql/02_questions.sql').read().split('-- Q')[1:]:
    head, sql = block.split('\n', 1)
    md += [f'## Q{head}', f'```sql\n{sql.strip()}\n```', f'```\n{q(sql).to_string(index=False)}\n```']
open('ANSWERS.md','w',encoding='utf-8').write('\n\n'.join(md))

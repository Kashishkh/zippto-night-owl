import duckdb
con = duckdb.connect()
con.execute(open('sql/01_clean.sql').read())
con.execute("COPY orders TO 'data/orders_clean.parquet' (FORMAT parquet, COMPRESSION zstd)")
counts = {t: con.sql(f'select count(*) from {t}').fetchall()[0][0] for t in ['raw','dedup','valid','orders']}

"""Aggregate EIA-930 hourly demand (PUDL nightly) into GridFuture's 12 US region groups.
Usage: python scripts/eia930_regions.py <core_eia930__hourly_operations.parquet> <out.json>
Download: https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/nightly/core_eia930__hourly_operations.parquet"""
import json
import sys

import duckdb

R = {"ERCOT": ["ERCO"], "PJM": ["PJM"], "MISO": ["MISO"], "SPP": ["SWPP", "SPA"], "CAISO": ["CISO"], "NYISO": ["NYIS"], "ISO-NE": ["ISNE"],
     "Southeast": ["SOCO", "TVA", "DUK", "CPLE", "CPLW", "SC", "SCEG", "AECI", "LGEE"],
     "Florida": ["FMPP", "FPC", "FPL", "GVL", "HST", "JEA", "SEC", "TAL", "TEC"],
     "California (non-CAISO)": ["BANC", "IID", "LDWP", "TIDC"],
     "Northwest & Mountain West": ["AVA", "BPAT", "CHPD", "DOPD", "GCPD", "IPCO", "NEVP", "NWMT", "PACE", "PACW", "PGE", "PSCO", "PSEI", "SCL", "TPWR"],
     "Southwest": ["AZPS", "EPE", "PNM", "SRP", "TEPC", "WALC"]}
c = duckdb.connect()
c.sql("create table m(region varchar, ba varchar)")
c.executemany("insert into m values (?,?)", [(k, b) for k, v in R.items() for b in v])
q = c.sql(f"""with o as (select balancing_authority_code_eia ba, datetime_utc t, demand_adjusted_mwh d from '{sys.argv[1]}'),
 lim as (select ba, year(t) y, quantile_cont(d, 0.99) q99 from o group by 1, 2),
 cl as (select o.ba, o.t, case when o.d > 1.25 * lim.q99 or o.d < 0 then null else o.d end d, (o.d > 1.25 * lim.q99) bad
        from o join lim on o.ba = lim.ba and year(o.t) = lim.y),
 h as (select m.region, cl.t, sum(cl.d) d, sum(case when bad then 1 else 0 end) nbad from cl join m on cl.ba = m.ba group by 1, 2)
 select region, year(t) y, round(sum(d) / 1e6, 2) twh, round(max(d) / 1e3, 2) peak, count(*) as n_hours, sum(nbad) nbad from h group by 1, 2 order by 1, 2""").fetchall()
out = {}
for r, y, t, p, n, nb in q:
    out.setdefault(r, []).append(dict(year=y, twh=t, peak_gw=p, hours=n, ba_hours_removed=int(nb)))
json.dump(dict(regions=R, data=out), open(sys.argv[2], "w"))

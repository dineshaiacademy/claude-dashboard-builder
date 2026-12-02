"""Synthetic retail star schema (SQLite) for demos, coaching and testing without HANA.

Tables mirror a typical HANA retail reporting layer (calculation-view style):
  DIM_STORE, DIM_PRODUCT, DIM_CUSTOMER, DIM_PROMO, FACT_SALES, FACT_INVENTORY
"""
import datetime as _dt
import os
import sqlite3

import numpy as np
import pandas as pd

REGIONS = {
    "North": ["Delhi", "Gurugram", "Noida", "Chandigarh", "Jaipur", "Lucknow"],
    "South": ["Bengaluru", "Chennai", "Hyderabad", "Kochi", "Mysuru", "Coimbatore"],
    "West": ["Mumbai", "Pune", "Ahmedabad", "Surat", "Nagpur", "Goa"],
    "East": ["Kolkata", "Bhubaneswar", "Patna", "Guwahati", "Ranchi"],
    "Central": ["Indore", "Bhopal", "Raipur"],
}
CATS = {
    "Grocery": (["Staples", "Beverages", "Snacks", "Dairy"], 40, 0.18),
    "Fresh": (["Fruits", "Vegetables", "Bakery"], 60, 0.30),
    "Home & Personal Care": (["Skin Care", "Hair Care", "Cleaning"], 220, 0.32),
    "Apparel": (["Menswear", "Womenswear", "Kidswear", "Footwear"], 900, 0.48),
    "Electronics": (["Mobiles", "Audio", "Appliances"], 6500, 0.14),
    "Home & Living": (["Kitchen", "Furnishing", "Decor"], 1200, 0.38),
}
BRANDS = ["Aarna", "Bluefin", "Coastline", "Dhara", "Everleaf", "Fableworks", "Ganga Foods", "Harbor",
          "Indigo Loom", "Jivana", "Kestrel", "Lumen", "Monsoon", "Nimbus", "Orchard", "Pebble"]
CHANNELS = ["Store", "Online", "Click & Collect"]


def build(path, sales_rows=300_000, months=18, seed=7, log=print):
    rng = np.random.default_rng(seed)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if os.path.exists(path):
        os.remove(path)
    con = sqlite3.connect(path)

    # stores
    stores = []
    sid = 100
    for reg, cities in REGIONS.items():
        for c in cities:
            for fmt in rng.choice(["Hypermarket", "Supermarket", "Express"], size=rng.integers(1, 4), replace=False):
                sid += 1
                stores.append({"STORE_ID": f"S{sid}", "STORE_NAME": f"{c} {fmt}", "REGION": reg, "CITY": c,
                               "FORMAT": fmt, "SQFT": int({"Hypermarket": 60000, "Supermarket": 22000, "Express": 6000}[fmt] * rng.uniform(.8, 1.2)),
                               "OPEN_DATE": str(_dt.date(2012, 1, 1) + _dt.timedelta(days=int(rng.integers(0, 3800))))})
    st = pd.DataFrame(stores)
    st_w = st["SQFT"].to_numpy() / st["SQFT"].sum()

    # products
    prods, pid = [], 1000
    for cat, (subs, price, margin) in CATS.items():
        for sub in subs:
            for i in range(int(rng.integers(12, 22))):
                pid += 1
                lp = round(float(price * rng.lognormal(0, .45)), 0) + 0.0
                prods.append({"PRODUCT_ID": f"P{pid}", "SKU": f"SKU-{pid}", "PRODUCT_NAME": f"{rng.choice(BRANDS)} {sub} {i+1}",
                              "CATEGORY": cat, "SUBCATEGORY": sub, "BRAND": str(rng.choice(BRANDS)),
                              "LIST_PRICE": max(lp, 10.0), "UNIT_COST": round(max(lp, 10.0) * (1 - margin * rng.uniform(.8, 1.2)), 2)})
    pr = pd.DataFrame(prods)
    cat_pull = {"Grocery": 70, "Fresh": 45, "Home & Personal Care": 14, "Apparel": 3.2, "Electronics": .22, "Home & Living": 1.4}
    pop = rng.zipf(1.6, len(pr)).astype(float).clip(max=60) * pr["CATEGORY"].map(cat_pull).to_numpy()
    pr_w = pop / pop.sum()

    # customers
    nc = 200_000
    cu = pd.DataFrame({
        "CUSTOMER_ID": [f"C{100000+i}" for i in range(nc)],
        "SEGMENT": rng.choice(["Value", "Mainstream", "Premium"], nc, p=[.45, .4, .15]),
        "LOYALTY_TIER": rng.choice(["None", "Silver", "Gold", "Platinum"], nc, p=[.4, .33, .2, .07]),
        "CITY": rng.choice(sum(REGIONS.values(), []), nc),
        "JOIN_DATE": [str(_dt.date(2019, 1, 1) + _dt.timedelta(days=int(d))) for d in rng.integers(0, 2500, nc)],
    })

    # promos
    end = _dt.date.today() - _dt.timedelta(days=1)
    start = (pd.Timestamp(end) - pd.DateOffset(months=months)).date()
    promos = []
    for i in range(24):
        span = (end - start).days - 14
        s = start + _dt.timedelta(days=int(i * span / 24 + rng.integers(0, max(1, span // 30))))
        promos.append({"PROMO_ID": f"PR{i+1:03d}", "PROMO_NAME": f"{rng.choice(['Festive', 'Weekend', 'Mega', 'Flash', 'Payday', 'Monsoon'])} Sale {i+1}",
                       "PROMO_TYPE": str(rng.choice(["% Off", "BOGO", "Bundle", "Cashback"])),
                       "START_DATE": str(s), "END_DATE": str(s + _dt.timedelta(days=int(rng.integers(3, 15)))),
                       "DISCOUNT_PCT": float(rng.choice([.1, .15, .2, .25, .3]))})
    pm = pd.DataFrame(promos)

    # sales (vectorised; seasonality + growth + weekend uplift)
    days = pd.date_range(start, end, freq="D")
    dw = np.array([1 + .25 * (d.dayofweek >= 5) + .35 * (d.month in (10, 11)) + .15 * (d.month == 12) for d in days])
    dw *= np.linspace(.85, 1.15, len(days))
    dw /= dw.sum()
    n = int(sales_rows)
    di = rng.choice(len(days), n, p=dw)
    si = rng.choice(len(st), n, p=st_w)
    pi = rng.choice(len(pr), n, p=pr_w)
    qty = rng.choice([1, 1, 1, 2, 2, 3, 4, 6], n)
    qty = np.where(np.isin(pr["CATEGORY"].to_numpy()[pi], ["Grocery", "Fresh"]), qty * 2, qty)
    price = pr["LIST_PRICE"].to_numpy()[pi]
    cost = pr["UNIT_COST"].to_numpy()[pi]
    dates = days[di]
    # promo assignment
    promo_id = np.array([None] * n, dtype=object)
    disc_pct = np.zeros(n)
    for _, p in pm.iterrows():
        m = (dates >= pd.Timestamp(p.START_DATE)) & (dates <= pd.Timestamp(p.END_DATE)) & (rng.random(n) < .55)
        promo_id[m] = p.PROMO_ID
        disc_pct[m] = p.DISCOUNT_PCT
        qty[m] = qty[m] + rng.choice([0, 1, 1, 2], int(m.sum()))
    base_disc = np.where(disc_pct > 0, disc_pct, rng.choice([0, 0, 0, .05], n))
    gross = np.round(qty * price, 2)
    disc = np.round(gross * base_disc, 2)
    net = gross - disc
    cogs = np.round(qty * cost, 2)
    cidx = np.minimum((nc * rng.beta(.6, 2.5, n)).astype(int), nc - 1)   # realistic skew: loyal core + long tail
    cust = np.where(rng.random(n) < .78, cu["CUSTOMER_ID"].to_numpy()[cidx], None)
    order = np.array([f"O{int(x):08d}" for x in (di * 10000 + si * 37 + rng.integers(0, 2600, n))])
    sales = pd.DataFrame({
        "SALES_DATE": dates.strftime("%Y-%m-%d"), "STORE_ID": st["STORE_ID"].to_numpy()[si],
        "PRODUCT_ID": pr["PRODUCT_ID"].to_numpy()[pi], "CUSTOMER_ID": cust, "ORDER_ID": order,
        "CHANNEL": rng.choice(CHANNELS, n, p=[.68, .24, .08]), "QTY": qty,
        "GROSS_SALES": gross, "DISCOUNT": disc, "NET_SALES": np.round(net, 2), "COGS": cogs,
        "MARGIN": np.round(net - cogs, 2), "PROMO_FLAG": (promo_id != None).astype(int),  # noqa: E711
        "PROMO_ID": promo_id,
    })

    # inventory: weekly snapshots for last 12 weeks per store x top products
    snaps = pd.date_range(end - _dt.timedelta(weeks=11), end, freq="7D")
    top_p = pr.iloc[np.argsort(-pr_w)[:180]]
    inv = []
    for d in snaps:
        k = len(st) * len(top_p)
        ads = rng.gamma(1.4, 1.6, k)
        oh = np.maximum(0, np.round(ads * rng.normal(18, 9, k))).astype(int)
        oh[rng.random(k) < .04] = 0
        inv.append(pd.DataFrame({
            "SNAPSHOT_DATE": d.strftime("%Y-%m-%d"),
            "STORE_ID": np.repeat(st["STORE_ID"].to_numpy(), len(top_p)),
            "PRODUCT_ID": np.tile(top_p["PRODUCT_ID"].to_numpy(), len(st)),
            "ON_HAND_QTY": oh, "ON_HAND_VALUE": np.round(oh * np.tile(top_p["UNIT_COST"].to_numpy(), len(st)), 2),
            "AVG_DAILY_SALES": np.round(ads, 2), "DAYS_OF_SUPPLY": np.round(oh / np.maximum(ads, .05), 1),
            "STOCKOUT_FLAG": (oh == 0).astype(int), "AGE_DAYS": rng.integers(1, 240, k),
        }))
    inv = pd.concat(inv)

    for name, df in [("DIM_STORE", st), ("DIM_PRODUCT", pr), ("DIM_CUSTOMER", cu), ("DIM_PROMO", pm)]:
        df.to_sql(name, con, index=False)
    for i in range(0, len(sales), 100_000):
        sales.iloc[i:i + 100_000].to_sql("FACT_SALES", con, index=False, if_exists="append")
    inv.to_sql("FACT_INVENTORY", con, index=False, chunksize=100_000)
    cur = con.cursor()
    for sql in ["CREATE INDEX ix_s_date ON FACT_SALES(SALES_DATE)", "CREATE INDEX ix_s_store ON FACT_SALES(STORE_ID)",
                "CREATE INDEX ix_s_prod ON FACT_SALES(PRODUCT_ID)"]:
        cur.execute(sql)
    con.commit()
    con.close()
    log(f"Demo retail DB: {path}  ({len(st)} stores, {len(pr)} products, {n:,} sales lines, {len(inv):,} inventory rows, {start}..{end})")
    return path

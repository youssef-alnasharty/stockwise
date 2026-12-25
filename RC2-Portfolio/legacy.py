import numpy as np


def features(k, a, end, h):
    assert 28 <= end <= len(a) and 1 <= h <= 7
    s, f, discount, activity, temp, rain, lost = a[end - 28 : end].transpose(2, 0, 1)
    x = dict(zip(["store", "sku", "city", "category"], k.T))
    x.update(h=np.full(len(k), h), dow=np.full(len(k), (end + h - 1 + 3) % 7))
    for n in [1, 7, 14, 28]:
        x[f"lag{n}"] = s[-n]
    x["match"] = s[h - 8]
    for n in [7, 14, 28]:
        x[f"mean{n}"] = s[-n:].mean(0)
        x[f"sd{n}"] = s[-n:].std(0)
        x[f"flag{n}"] = f[-n:].mean(0)
        x[f"extra{n}"] = lost[-n:].mean(0)
    x.update(
        flag1=f[-1],
        full=(f[-7:] == 16).mean(0),
        extra1=lost[-1],
        promo=discount[-7:].mean(0),
        active=activity[-7:].mean(0),
        temp=temp[-1],
        rain=rain[-1],
    )
    return x


def matrix(k, a, c, train):
    dates = []
    for d in range(28, c) if train else range(c, c + 7):
        h = 2 + d % 6
        dates.extend(
            [(d, 1), (d - h + 1, h)]
            if train and d - h + 1 >= 28
            else [(d, 1)] if train else [(d, 1), (c, d - c + 1)]
        )
    for i, (end, h) in enumerate(dates):
        x = features(k, a, end, h)
        if i == 0:
            X = np.empty((len(dates), len(k), len(x)), "f")
        X[i] = np.column_stack(list(x.values()))
    labels = np.concatenate([a[e + h - 1, :, 0] for e, h in dates]) if train else None
    return X.reshape(-1, len(x)), list(x), labels


def fields(names, mode):
    def ok(n):
        if n.startswith("extra"):
            return mode == "recovered"
        if n in ("promo", "active"):
            return mode == "promotion"
        if n in ("temp", "rain"):
            return mode == "weather"
        if mode == "raw" and n.startswith(("flag", "full")):
            return False
        if mode == "no_ids" and n in names[:4]:
            return False
        if mode == "no_calendar" and n == "dow":
            return False
        if mode == "no_roll" and n.startswith(("mean", "sd")):
            return False
        if mode == "no_lags" and n.startswith(("lag", "match")):
            return False
        return True

    return [i for i, n in enumerate(names) if ok(n)]


SCHEMA = {
    **dict.fromkeys(
        [
            "city_id",
            "store_id",
            "management_group_id",
            "first_category_id",
            "second_category_id",
            "third_category_id",
            "product_id",
        ],
        "BIGINT",
    ),
    "dt": "VARCHAR",
    "sale_amount": "DOUBLE",
    "hours_sale": "DOUBLE[]",
    "stock_hour6_22_cnt": "INTEGER",
    "hours_stock_status": "BIGINT[]",
    **dict.fromkeys(
        ["discount", "precpt", "avg_temperature", "avg_humidity", "avg_wind_level"],
        "DOUBLE",
    ),
    "activity_flag": "INTEGER",
    "holiday_flag": "INTEGER",
}
BLOCKING = [
    "invalid_dates",
    "invalid_ids",
    "invalid_sales",
    "invalid_lists",
    "invalid_flags",
    "status_mismatch",
    "sales_mismatch",
    "invalid_context",
    "duplicate_keys",
    "short_series",
    "ambiguous_stores",
    "ambiguous_products",
]


def one(con, sql):
    cur = con.execute(sql)
    return dict(zip([d[0] for d in cur.description], cur.fetchone()))

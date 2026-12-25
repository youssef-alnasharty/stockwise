from .source import LOCK, ROOT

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


def sql_file(name):
    return (ROOT / "sql" / name).read_text(encoding="utf-8")


def audit(con, expected=None):
    expected = LOCK["train_profile"] if expected is None else expected
    actual = {r[0]: r[1] for r in con.execute("DESCRIBE raw").fetchall()}
    if actual != SCHEMA:
        raise ValueError(f"Schema drift: {actual}")
    nulls = one(
        con,
        "SELECT "
        + ",".join(f'count(*)-count({s}) AS "{s}"' for s in SCHEMA)
        + " FROM raw",
    )
    if any(nulls.values()):
        raise ValueError(f"Nulls: {nulls}")
    q = one(con, sql_file("01_audit.sql"))
    q.update(
        one(
            con,
            f"""
    WITH series AS (SELECT store_id, product_id, count(*) n, count(DISTINCT dt) AS d FROM raw GROUP BY 1,2)
    SELECT count(*) AS pairs, sum(n-d) AS duplicate_keys,countif(d<>{int(expected["days"])}) AS short_series,
      (SELECT count(*) FROM (SELECT store_id FROM raw GROUP BY 1 HAVING count(DISTINCT city_id)>1)) AS ambiguous_stores,
      (SELECT count(*) FROM (SELECT product_id FROM raw GROUP BY 1 HAVING count(DISTINCT
         (management_group_id, first_category_id, second_category_id, third_category_id))>1)) AS ambiguous_products
    FROM series""",
        )
    )
    errors = {k: q[k] for k in BLOCKING if q[k] != 0}
    errors.update({k: q[k] for k, v in expected.items() if q[k] != v})
    if errors:
        raise ValueError(f"Quality gate failed: {errors}")
    q["null_counts"] = nulls
    q["observed_norm"] = str(q["observed_norm"])
    return q

"""Optional scalar fact for Power BI. Build after the reference report is verified."""

import tempfile
from pathlib import Path

from .pipeline import BUILD, compare, connect
from .quality import sql_file
from .source import LOCK, RAW, verify


def export():
    verify(RAW)
    compare()
    path = BUILD / "FactDaily.parquet"
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp, connect() as con:
        stage = Path(tmp) / path.name
        con.execute(sql_file("02_daily.sql"))
        con.sql("""SELECT day_key,store_id,product_id, sales_norm,window_sales_norm,flagged,
        affected,full_window,zero_days,price_band,holiday_flag,activity_flag,rain_flag,avg_temperature
        FROM daily""").write_parquet(str(stage), compression="snappy")
        con.read_parquet(str(stage)).create_view("bi_fact")
        totals = con.execute("""SELECT count(*),sum(flagged),sum(affected),sum(full_window),sum(sales_norm)
                         FROM bi_fact JOIN (SELECT DISTINCT store_id FROM daily) USING(store_id)
                         JOIN (SELECT DISTINCT product_id FROM daily) USING(product_id)
                         JOIN (SELECT DISTINCT day_key FROM daily) USING(day_key)""").fetchone()
        baseline = con.execute(
            "SELECT count(*),sum(flagged),sum(affected),sum(full_window),sum(sales_norm) FROM daily"
        ).fetchone()
        if totals != baseline or totals[0] != LOCK["train_profile"]["n"]:
            raise ValueError("Scalar extract failed reconciliation")
        stage.replace(path)
    print(f"Power BI extract written: {path} | reconciled {totals}")

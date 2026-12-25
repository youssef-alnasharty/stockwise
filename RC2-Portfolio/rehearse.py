from job import *


def spec(p):
    return dict(bytes=p.stat().st_size, sha256=sha(p))


def split(p):
    verify(TRAIN, LOCK["files"]["train"])
    with duckdb.connect() as c:
        c.read_parquet(str(TRAIN)).filter("dt >= '2024-06-05'").write_parquet(str(p))
    return p, spec(p)


def fixture(p, change="select * from raw", days=15):
    with duckdb.connect() as c:
        c.execute(
            f"""create table raw as select 1+i%2 city_id,i store_id,1::bigint management_group_id,
  1::bigint first_category_id,2::bigint second_category_id,3::bigint third_category_id,4::bigint product_id,
  strftime(date '2024-03-28'+d::int,'%Y-%m-%d') dt,
  v::double sale_amount,list_transform(range(24),x->if(x=8,v,0)::double) hours_sale,
  (i%3)::int stock_hour6_22_cnt,list_transform(range(24),x->(x>=6 and x<6+i%3)::bigint) hours_stock_status,
  1.0::double discount,0::int activity_flag,0::int holiday_flag,0::double precpt,
  20::double avg_temperature,50::double avg_humidity,1::double avg_wind_level
  from (select i,d,(i*d)%11 v from range(60) t(i),range(42,{42+days}) u(d))"""
        )
        c.sql(change).write_parquet(str(p))
    return p, spec(p)


def synth(folder):
    i = np.arange(60, dtype="int64")
    meta = np.column_stack(
        [i, 0 * i + 4, 1 + i % 2, 0 * i + 3, 0 * i + 1, 0 * i + 1, 0 * i + 2]
    )
    hist = np.zeros((42, len(i), 7), "f")
    hist[:, :, 0] = np.arange(42)[:, None] * i % 11
    hist[:, :, 1] = i % 3
    # CI exercises issue timing and validation without estimating any weights.
    if os.getenv("SW_SYNTHETIC_FIT") != "1":
        class FixtureModel:
            def feature_name(self):
                return json.loads((HERE / "status90.json").read_text())["features"]

            def predict(self, X, **kwargs):
                return X.mean(axis=1)

        (folder / "tiny.txt").write_text("fixture")
        return meta, hist, FixtureModel()
    p = folder / "tiny.txt"
    m = fit(meta, hist, p)
    return meta, hist, load_model(meta, hist, p, m)


if __name__ == "__main__":
    import tempfile
    WORK.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        tmp = Path(tmp)
        s = split(tmp / "portion.parquet")
        once(WORK / "pseudo", "TRAIN REHEARSAL", lambda: setup_train(69), lambda: s)
        f = fixture(tmp / "fixture.parquet")
        for j in (1, 2):
            once(
                WORK / f"synth{j}",
                "SYNTHETIC",
                lambda: synth(WORK / f"synth{j}"),
                lambda: f,
            )
        h = lambda j: json.loads((WORK / f"synth{j}/complete.json").read_text())[
            "hashes"
        ]
        check(all(h(1)[k] == v for k, v in h(2).items() if k != "start.json"), "repeat")
        print("Synthetic outputs identical except start time")

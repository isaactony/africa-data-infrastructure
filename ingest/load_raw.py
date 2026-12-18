"""Load the raw files into warehouse.duckdb as raw.* tables.

Only the PeeringDB columns the analysis needs are loaded, so contact names, emails and phone numbers in the
PeeringDB records never reach the warehouse.

    python -I ingest/load_raw.py
"""
import json
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"


def peeringdb(con):
    cols = {
        "fac": ["id", "org_id", "name", "city", "country", "region_continent", "latitude", "longitude", "net_count",
                "ix_count", "carrier_count", "status", "created", "updated"],
        "ix": ["id", "org_id", "name", "city", "country", "region_continent", "net_count", "fac_count", "status",
               "created", "updated"],
        "ixlan": ["id", "ix_id", "status"],
        "netixlan": ["id", "net_id", "ix_id", "ixlan_id", "asn", "speed", "operational", "status", "created"],
    }
    for obj, keep in cols.items():
        df = pd.DataFrame(json.loads((RAW / "peeringdb" / f"{obj}.json").read_text()))[keep]
        con.execute(f"create or replace table raw.peeringdb_{obj} as select * from df")


def pricing(con):
    rows = []
    for f in sorted((RAW / "pricing").glob("aws_*.json")):
        _, service, region = f.stem.split("_", 2)
        d = json.loads(f.read_text())
        for sku, p in d["products"].items():
            a = p["attributes"]
            for term in d["terms"]["OnDemand"].get(sku, {}).values():
                for dim in term["priceDimensions"].values():
                    rows.append({"service": service, "region": region, "sku": sku, "usagetype": a.get("usagetype"),
                                 "volume_type": a.get("volumeType"), "transfer_type": a.get("transferType"),
                                 "from_location": a.get("fromLocation"), "to_location": a.get("toLocation"),
                                 "begin_range": dim["beginRange"], "end_range": dim["endRange"], "unit": dim["unit"],
                                 "usd": float(dim["pricePerUnit"]["USD"]), "description": dim["description"],
                                 "effective_date": term["effectiveDate"], "publication_date": d["publicationDate"]})
    aws = pd.DataFrame(rows)
    con.execute("create or replace table raw.aws_prices as select * from aws")
    items = []
    for name in ("azure_vm_d4s_v5", "azure_blob_hot_lrs", "azure_bandwidth"):
        for i in json.loads((RAW / "pricing" / f"{name}.json").read_text()):
            items.append({"file": name, **{k: i.get(k) for k in (
                "armRegionName", "location", "serviceName", "productName", "skuName", "armSkuName", "meterName",
                "unitOfMeasure", "tierMinimumUnits", "retailPrice", "currencyCode", "type", "effectiveStartDate")}})
    az = pd.DataFrame(items)
    con.execute("create or replace table raw.azure_prices as select * from az")


def worldbank(con):
    rows = []
    for f in (RAW / "worldbank").glob("*.json"):
        if f.stem == "countries":
            continue
        for r in json.loads(f.read_text()):
            rows.append({"indicator": f.stem, "iso3": r["countryiso3code"], "country_name": r["country"]["value"],
                         "year": int(r["date"]), "value": r["value"]})
    wb = pd.DataFrame(rows)
    con.execute("create or replace table raw.worldbank_indicators as select * from wb")
    c = pd.DataFrame([{"iso3": r["id"], "iso2": r["iso2Code"], "name": r["name"], "region": r["region"]["value"],
                       "income_level": r["incomeLevel"]["value"]}
                      for r in json.loads((RAW / "worldbank" / "countries.json").read_text())])
    con.execute("create or replace table raw.worldbank_countries as select * from c")


def atlas(con):
    a = RAW / "atlas"
    con.execute(f"create or replace table raw.atlas_anchors as select * from read_parquet('{a / 'anchors.parquet'}')")
    con.execute(f"create or replace table raw.atlas_mesh_measurements as select * from read_parquet('{a / 'mesh_ping_measurements.parquet'}')")
    if not list(a.glob("ping_*.parquet")):
        print("no ping results yet")
        return
    con.execute(f"create or replace table raw.atlas_pings as select *, regexp_extract(filename, 'ping_(.*)\\.parquet', 1) as sample_day "
                f"from read_parquet('{a / 'ping_*.parquet'}', filename = true)")


def main():
    con = duckdb.connect(str(ROOT / "warehouse.duckdb"))
    con.execute("create schema if not exists raw")
    for f in (peeringdb, pricing, worldbank, atlas):
        f(con)
    for (t,) in con.execute("select table_name from information_schema.tables where table_schema = 'raw' order by 1").fetchall():
        print(t, con.execute(f"select count(*) from raw.{t}").fetchone()[0])


if __name__ == "__main__":
    main()

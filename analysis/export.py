"""Export the aggregate marts the app and the article use: Parquet to app/data/ (read by the Streamlit app with
DuckDB) and CSV to docs/data/ (the article's downloads).

Only country and continent totals leave the warehouse. PeeringDB's acceptable use policy does not allow its records
to be passed on, so no facility or exchange rows are exported, and RIPE Atlas results are exported as country pairs,
not anchor pairs.

    python -I analysis/export.py
"""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
TABLES = {
    "country_infrastructure": "select * from marts.mart_country_infrastructure order by facilities desc, country",
    "continent_summary": "select * from marts.mart_continent_summary order by facilities desc",
    "africa_share": "select * from marts.mart_africa_share",
    "listing_growth": "select * from marts.mart_listing_growth order by kind, continent, listed_year",
    "cloud_regions": "select * from staging.stg_cloud__regions order by provider, region",
    "cloud_prices": "select * from marts.mart_cloud_prices order by metric, provider, usd",
    "latency_country": "select * from marts.mart_latency_country order by source_country, best_rtt_ms",
    "african_routing": "select * from marts.mart_african_routing order by source_country, target_country",
    "checks": "select * from marts.mart_checks order by status desc, check_name, subject",
}


def main():
    con = duckdb.connect(str(ROOT / "warehouse.duckdb"), read_only=True)
    (ROOT / "app" / "data").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs" / "data").mkdir(parents=True, exist_ok=True)
    for name, sql in TABLES.items():
        con.execute(f"copy ({sql}) to '{ROOT / 'app' / 'data' / name}.parquet' (format parquet)")
        con.execute(f"copy ({sql}) to '{ROOT / 'docs' / 'data' / name}.csv' (header)")
        print(name, con.execute(f"select count(*) from ({sql})").fetchone()[0])


if __name__ == "__main__":
    main()

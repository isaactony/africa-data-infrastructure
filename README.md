# Where Africa's data can live

Data centres, internet exchanges, public cloud regions, cloud prices and network latency for Africa's 55 countries,
modelled in dbt on DuckDB and shown in a Streamlit app. The question: if an African government, hospital or startup
wants to keep its data on the continent, where can it go, what does it cost, and how far does its traffic travel?

![Africa's share of the world's people, internet users, listed data centres, exchange capacity and cloud regions](docs/charts/africa_share.png)

## What it found

Africa has 18.8% of the world's people and 10.1% of its internet users, but 3.2% of the data centres listed in
PeeringDB, 3.2% of internet exchange capacity and 6 of the 206 public cloud regions run by AWS, Azure, Google Cloud
and Oracle (2.9%). Five of those six regions are in South Africa and one, Oracle's, is in Casablanca.

PeeringDB lists 189 data centres and 86 internet exchanges in Africa. South Africa, Nigeria, Tanzania and Kenya hold
40% of the data centres, and South Africa alone has 68% of the continent's exchange capacity. 13 countries have no
data centre listed, including Algeria with 36.7 million internet users and Niger with 11.0 million.

Keeping data in an African cloud region costs more. Sending a gigabyte to the internet costs $0.154 from AWS Cape
Town and $0.181 from Azure in South Africa, 1.7 and 2.1 times the cheapest European region. A 4 vCPU, 16 GB Linux
server costs $241 a month in Azure Cape Town and $185 in Johannesburg, against $156 in Ireland.

Over seven days of RIPE Atlas pings between 51 anchors in 16 African countries, 42 of 120 pairs of countries (35%)
had a direct round trip about as slow as going out to a hub in Europe or the Gulf and back. Between countries in the
same African Union region it was 4 of 30. Between regions it was 38 of 90. From Kenya, Paris answers faster than
Ghana, Burkina Faso, Libya, Sierra Leone and Cameroon.

## Sources

| Source | What | Terms |
| --- | --- | --- |
| [PeeringDB](https://www.peeringdb.com/) API, December 2026 | Facilities, exchanges and the networks connected to them, with port speeds | Downloaded for research under the [PeeringDB AUP](https://www.peeringdb.com/aup). Not republished: this repo, the app and the CSVs hold country and continent totals only |
| [RIPE Atlas](https://atlas.ripe.net/) anchoring mesh | IPv4 pings between anchors, 12:00 to 13:00 UTC on 10 to 16 December 2026 | Research use under the RIPE Atlas terms of service. Published as country pairs only |
| [AWS ip-ranges.json](https://ip-ranges.amazonaws.com/ip-ranges.json), [Google cloud.json](https://www.gstatic.com/ipranges/cloud.json), [Oracle public_ip_ranges.json](https://docs.oracle.com/en-us/iaas/tools/public_ip_ranges.json) | Region lists | Public |
| [AWS Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/index.json) bulk files | Amazon S3 and AWS data transfer prices for 8 regions | Public |
| [Azure Retail Prices API](https://prices.azure.com/api/retail/prices) | D4s v5 VM, Hot LRS blob storage and bandwidth prices, and the Azure region list | Public |
| [World Bank](https://data.worldbank.org/) | Population, internet use, GDP per person and electricity access | CC BY 4.0 |

## Pipeline

```
ingest/peeringdb.py      PeeringDB fac, ix, ixlan, netixlan -> data/raw/peeringdb (gitignored)
ingest/atlas.py          RIPE Atlas anchors, mesh measurements and one hour of results a day -> data/raw/atlas
ingest/cloud.py          region lists, AWS and Azure prices, World Bank indicators -> data/raw
ingest/load_raw.py       raw.* tables in warehouse.duckdb (PeeringDB contact fields are never loaded)
dbt/                     seeds, staging views, marts, tests and mart_checks
analysis/charts.py       matplotlib charts -> docs/charts
analysis/export.py       aggregate marts -> app/data (Parquet) and docs/data (CSV)
app/streamlit_app.py     the app, reading app/data with DuckDB
```

| Mart | Grain |
| --- | --- |
| `mart_country_infrastructure` | African country: listed data centres, exchanges, networks and capacity at exchanges, cloud regions, Atlas anchors, World Bank figures |
| `mart_continent_summary` | continent: data centres, exchanges, exchange capacity and cloud regions, with world shares |
| `mart_africa_share` | Africa's share of the world's people, internet users, data centres, exchange capacity and cloud regions |
| `mart_listing_growth` | continent and year first listed in PeeringDB, for data centres and exchanges |
| `mart_cloud_prices` | provider, region and price: storage, data out and a 4 vCPU server, against the cheapest European region |
| `mart_latency_pairs` | source and target anchor: median of the fastest of three pings over seven days (not exported) |
| `mart_latency_country` | African country and target country or hub city: fastest anchor pair's median |
| `mart_african_routing` | pair of African countries: direct round trip against the fastest detour through one hub |
| `mart_checks` | 14 checks, 9 pass and 5 explained |

## Data notes

PeeringDB holds what operators choose to list, so it undercounts, most of all in countries where few operators use
it. Its listing date is when a site was added to PeeringDB, not when it was built. PeeringDB files Egypt under the
Middle East, so Africa here means the 55 African Union countries in `dbt/seeds/african_countries.csv`, and the
exchange in Reunion is left out. Cloud regions exclude government, sovereign and China regions. AWS also has a Local
Zone in Lagos run from its Cape Town region, and has announced Local Zones in Nairobi and Johannesburg, which are not
counted as regions. AWS EC2 price files run to 184 to 444 MB per region, so server prices come from Azure only.

Round-trip times are the median over seven days of the fastest of three pings, which estimates the path without
queueing. For each country and target the fastest anchor pair is used. The detour test adds two countries' round
trips to the same hub city and calls a pair routed through the hub when the direct round trip is at least 90% of that
sum. That is an inference from timing, not a traceroute. One anchor registered at Chuka answers Nairobi in under 1 ms,
so it is hosted in Nairobi. Pairs inside one country are not used. One South African anchor returned no results.

## Run it

```bash
uv venv --python 3.13 && uv pip install dbt-duckdb duckdb pandas pyarrow matplotlib streamlit altair websocket-client requests
.venv/bin/python -I ingest/peeringdb.py
.venv/bin/python -I ingest/atlas.py 2026-12-10 7
.venv/bin/python -I ingest/cloud.py
.venv/bin/python -I ingest/load_raw.py
cd dbt && ../.venv/bin/dbt build --profiles-dir . && cd ..
.venv/bin/python -I analysis/charts.py
.venv/bin/python -I analysis/export.py
.venv/bin/streamlit run app/streamlit_app.py
```

## Charts

![Cloud regions by continent](docs/charts/cloud_regions.png)
![Data centres against internet users by country](docs/charts/country_facilities.png)
![Cloud prices by region](docs/charts/cloud_prices.png)
![Growth in listed data centres](docs/charts/listing_growth.png)
![Round-trip times from Kenya](docs/charts/latency_from_kenya.png)
![Direct round trips against detours through hubs](docs/charts/routing.png)

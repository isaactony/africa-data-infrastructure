"""Where Africa's data can live: data centres, internet exchanges, cloud regions, cloud prices and latency.

Reads the aggregate Parquet exports in app/data with DuckDB. Run locally with `streamlit run app/streamlit_app.py`.
"""
from pathlib import Path

import pandas as pd  # load pandas fully before Altair inspects it (Streamlit Cloud on Python 3.14)

_ = pd.Timestamp

import altair as alt  # noqa: E402
import duckdb  # noqa: E402
import streamlit as st  # noqa: E402

DATA = Path(__file__).parent / "data"
AFRICA, EUROPE, OTHER = "#c8553d", "#2a6fdb", "#9ca3af"
REGIONS = ["North", "West", "Central", "East", "Southern"]
REGION_SCALE = alt.Scale(domain=REGIONS, range=["#2a6fdb", "#e0a100", "#7a5195", "#2e8b57", "#c8553d"])
CONT_SCALE = alt.Scale(domain=["Africa", "Europe", "Middle East", "Asia-Pacific", "North America"],
                       range=[AFRICA, EUROPE, OTHER, OTHER, OTHER])

st.set_page_config(page_title="Where Africa's data can live", layout="wide")


@st.cache_resource
def db():
    con = duckdb.connect()
    for f in DATA.glob("*.parquet"):
        con.execute(f"create view {f.stem} as select * from read_parquet('{f}')")
    return con


def q(sql, params=None):
    return db().execute(sql, params or []).df()


st.title("Where Africa's data can live")
st.caption("Data centres and internet exchanges listed in PeeringDB, public cloud regions from AWS, Azure, Google Cloud and "
           "Oracle, list prices from the AWS Price List and Azure Retail Prices API, and round-trip times between RIPE Atlas "
           "anchors, December 2026. Country totals only. Built with dbt and DuckDB. "
           "Source code: github.com/isaactony/africa-data-infrastructure")

share = q("select * from africa_share").set_index("measure").africa_share
c1, c2, c3, c4 = st.columns(4)
c1.metric("Africa's share of the world's internet users", f"{share['internet users'] * 100:.1f}%")
c2.metric("Share of listed data centres", f"{share['listed data centres'] * 100:.1f}%")
c3.metric("Share of internet exchange capacity", f"{share['internet exchange capacity'] * 100:.1f}%")
c4.metric("Share of public cloud regions", f"{share['public cloud regions'] * 100:.1f}%")

tabs = st.tabs(["Countries", "Cloud regions", "Cloud prices", "Latency", "Routing between African countries", "Checks"])

with tabs[0]:
    measures = {"Data centres listed": "facilities", "Internet exchanges": "exchanges",
                "Networks at exchanges": "exchange_networks", "Exchange capacity, Gbps": "exchange_capacity_gbps",
                "Data centres per 10 million internet users": "facilities_per_10m_users", "RIPE Atlas anchors": "atlas_anchors"}
    left, right = st.columns([1, 3])
    label = left.radio("Measure", list(measures))
    regions = left.multiselect("Regions", REGIONS, default=REGIONS)
    col = measures[label]
    d = q(f"""select country, african_union_region as region, {col} as value, internet_users / 1e6 as internet_users_m
              from country_infrastructure where african_union_region in (select unnest(?::varchar[])) and {col} is not null
              order by value desc limit 30""", [regions])
    right.altair_chart(alt.Chart(d).mark_bar(cornerRadiusEnd=3).encode(
        x=alt.X("value:Q", title=label), y=alt.Y("country:N", sort="-x", title=None, axis=alt.Axis(labelOverlap=False)),
        color=alt.Color("region:N", scale=REGION_SCALE, title="Region"),
        tooltip=["country", "region", alt.Tooltip("value:Q", title=label, format=",.1f"),
                 alt.Tooltip("internet_users_m:Q", title="Internet users, millions", format=",.1f")],
    ).properties(height=max(300, 22 * len(d)), title=f"Top {len(d)} countries"), use_container_width=True)
    none = q("""select count(*) filter (where facilities = 0) as no_fac, count(*) filter (where exchanges = 0) as no_ix
                from country_infrastructure""")
    left.caption(f"{none.no_fac[0]} of 55 countries have no data centre listed in PeeringDB and {none.no_ix[0]} have no "
                 "internet exchange listed. PeeringDB counts what operators choose to list, so it undercounts.")
    st.dataframe(q("""select country, african_union_region as region, facilities, exchanges, exchange_networks,
                             round(exchange_capacity_gbps, 1) as exchange_capacity_gbps, cloud_regions, atlas_anchors,
                             round(internet_users / 1e6, 2) as internet_users_m, internet_year
                      from country_infrastructure order by facilities desc, exchanges desc"""),
                 hide_index=True, use_container_width=True)

with tabs[1]:
    d = q("""select continent, case provider when 'aws' then 'AWS' when 'azure' then 'Azure' when 'gcp' then 'Google Cloud'
                    else 'Oracle' end as provider, count(*) as regions
             from cloud_regions where not restricted group by all""")
    st.altair_chart(alt.Chart(d).mark_bar().encode(
        x=alt.X("sum(regions):Q", title="Public cloud regions"), y=alt.Y("continent:N", sort="-x", title=None),
        color=alt.Color("provider:N", scale=alt.Scale(range=["#f59e0b", "#2a6fdb", "#2e8b57", "#c8553d"]), title="Provider"),
        tooltip=["continent", "provider", "regions"],
    ).properties(height=300), use_container_width=True)
    st.write("The African regions:")
    st.dataframe(q("""select provider, region, city, country from cloud_regions where continent = 'Africa'
                      order by country, city"""), hide_index=True, use_container_width=True)
    st.caption("Government, sovereign and China regions are left out. AWS also runs a Local Zone in Lagos, an "
               "extension of its Cape Town region, and has announced Local Zones in Nairobi and Johannesburg.")

with tabs[2]:
    metrics = {"Sending 1 GB to the internet": "egress_gb", "Storing 1 GB for a month": "storage_gb_month",
               "A 4 vCPU, 16 GB Linux server for a month (Azure)": "vm_4vcpu_16gb_month"}
    label = st.radio("Price", list(metrics), horizontal=True)
    d = q("""select case provider when 'aws' then 'AWS' else 'Azure' end || ' ' || label as region, continent, usd,
                    vs_cheapest_europe from cloud_prices where metric = ?""", [metrics[label]])
    st.altair_chart(alt.Chart(d).mark_bar(cornerRadiusEnd=3).encode(
        x=alt.X("usd:Q", title="US dollars, list price"), y=alt.Y("region:N", sort="x", title=None, axis=alt.Axis(labelLimit=220)),
        color=alt.Color("continent:N", scale=CONT_SCALE, legend=alt.Legend(title="Region")),
        tooltip=["region", alt.Tooltip("usd:Q", format="$.4f"),
                 alt.Tooltip("vs_cheapest_europe:Q", title="Times the cheapest European region", format=".2f")],
    ).properties(height=max(260, 26 * len(d))), use_container_width=True)
    st.caption("AWS: S3 Standard storage first tier and data transfer out to the internet first paid tier. Azure: Hot "
               "LRS blob storage first tier, standard data transfer out first paid tier, D4s v5 Linux pay as you go for "
               "730 hours. AWS server prices are not shown because its EC2 price files run to hundreds of megabytes per region.")

with tabs[3]:
    names = q("select iso2, country from country_infrastructure")
    name = dict(zip(names.iso2, names.country))
    sources = q("select distinct source_country from latency_country").source_country.tolist()
    src = st.selectbox("From", sorted(sources, key=lambda c: name.get(c, c)), format_func=lambda c: name.get(c, c),
                       index=sorted(sources, key=lambda c: name.get(c, c)).index("KE") if "KE" in sources else 0)
    d = q("""select target, target_country, target_in_africa, best_rtt_ms, anchor_pairs from latency_country
             where source_country = ? order by best_rtt_ms""", [src])
    d["place"] = [name.get(t, t) for t in d.target]
    d["where"] = d.target_in_africa.map({True: "In Africa", False: "Outside Africa"})
    st.altair_chart(alt.Chart(d).mark_bar(cornerRadiusEnd=3).encode(
        x=alt.X("best_rtt_ms:Q", title="Round-trip time, ms (median of the fastest anchor pair)"),
        y=alt.Y("place:N", sort="x", title=None, axis=alt.Axis(labelOverlap=False, labelLimit=220)),
        color=alt.Color("where:N", scale=alt.Scale(domain=["In Africa", "Outside Africa"], range=[AFRICA, EUROPE]), title=None),
        tooltip=["place", alt.Tooltip("best_rtt_ms:Q", title="Round trip, ms", format=".0f"), "anchor_pairs"],
    ).properties(height=max(300, 18 * len(d))), use_container_width=True)
    st.caption("RIPE Atlas anchoring mesh pings, 12:00 to 13:00 UTC on 10 to 16 December 2026. For each pair of anchors "
               "the median of the fastest of three pings, then the fastest anchor pair for each place.")

with tabs[4]:
    d = q("select * from african_routing where via_ms is not null")
    d["from"] = d.source_country.map(lambda c: name.get(c, c))
    d["to"] = d.target_country.map(lambda c: name.get(c, c))
    pairs = q("""select least(source_country, target_country) as a, greatest(source_country, target_country) as b,
                        min(direct_ms) >= 0.9 * min(via_ms) as via_hub
                 from african_routing where via_ms is not null group by all""")
    st.metric("Pairs of African countries whose direct path is about as slow as a detour through a hub outside Africa",
              f"{int(pairs.via_hub.sum())} of {len(pairs)} ({pairs.via_hub.mean() * 100:.0f}%)")
    st.altair_chart(alt.Chart(d).mark_rect().encode(
        x=alt.X("to:N", title="To"), y=alt.Y("from:N", title="From"),
        color=alt.Color("direct_ms:Q", title="Direct round trip, ms", scale=alt.Scale(scheme="oranges")),
        tooltip=["from", "to", alt.Tooltip("direct_ms:Q", format=".0f"), "best_hub",
                 alt.Tooltip("via_ms:Q", title="Via that hub, ms", format=".0f"), "likely_via_hub"],
    ).properties(height=520), use_container_width=True)
    st.caption("Via a hub is the round trip from each country to the same hub city outside Africa, added together. "
               "When the direct path is at least 90% of that, the traffic is most likely carried through the hub.")

with tabs[5]:
    st.dataframe(q("select * from checks"), hide_index=True, use_container_width=True)

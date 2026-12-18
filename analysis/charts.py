"""Charts for the article and README, drawn from the marts in warehouse.duckdb into docs/charts/.

    python -I analysis/charts.py
"""
from pathlib import Path

import duckdb
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np

matplotlib.use("Agg")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "charts"
INK, MUTED, GRID = "#1f2328", "#6b7280", "#e5e7eb"
AFRICA, OTHER, EUROPE = "#c8553d", "#9ca3af", "#2a6fdb"
REGION = {"North": "#2a6fdb", "West": "#e0a100", "Central": "#7a5195", "East": "#2e8b57", "Southern": "#c8553d"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150, "savefig.bbox": "tight",
})
con = duckdb.connect(str(ROOT / "warehouse.duckdb"), read_only=True)


def q(sql):
    return con.sql(sql).df()


def title(fig, text, sub, y=0.995):
    fig.text(0.01, y, text, fontsize=14, fontweight="bold", color=INK, va="top")
    fig.text(0.01, y - 0.055, sub, fontsize=10, color=MUTED, va="top")


def source(fig, text, y=-0.01):
    fig.text(0.01, y, text, fontsize=8, color=MUTED, va="top")


def africa_share():
    d = q("select * from marts.mart_africa_share")
    order = ["population", "internet users", "listed data centres", "internet exchange capacity", "public cloud regions"]
    d = d.set_index("measure").loc[order].reset_index()
    fig, ax = plt.subplots(figsize=(9, 3.8))
    y = np.arange(len(d))[::-1]
    colors = [OTHER, OTHER, AFRICA, AFRICA, AFRICA]
    ax.barh(y, d.africa_share * 100, color=colors, height=0.6)
    for yi, v in zip(y, d.africa_share * 100):
        ax.text(v + 0.3, yi, f"{v:.1f}%", va="center", fontsize=10, color=INK)
    ax.set_yticks(y)
    ax.set_yticklabels([m.capitalize() for m in d.measure])
    ax.set_xlim(0, 22)
    ax.set_xlabel("Africa's share of the world total, %")
    ax.grid(axis="y", visible=False)
    title(fig, "Africa has a tenth of the world's internet users but about 3% of the infrastructure",
          "Africa's share of each world total. Grey: people. Red: where data can be hosted and exchanged.", y=1.06)
    fig.subplots_adjust(top=0.86)
    source(fig, "Sources: World Bank (population, internet users, latest year since 2020), PeeringDB (facilities and exchanges listed "
                "December 2026), AWS, Google Cloud, Oracle and Azure region lists.", y=-0.03)
    fig.savefig(OUT / "africa_share.png")
    plt.close(fig)


def cloud_regions():
    d = q("""select continent, provider, count(*) as n from staging.stg_cloud__regions where not restricted group by all""")
    conts = d.groupby("continent").n.sum().sort_values().index.tolist()
    providers = [("aws", "AWS", "#f59e0b"), ("azure", "Azure", "#2a6fdb"), ("gcp", "Google Cloud", "#2e8b57"), ("oci", "Oracle", "#c8553d")]
    fig, ax = plt.subplots(figsize=(9, 4))
    left = np.zeros(len(conts))
    for key, label, color in providers:
        vals = np.array([d[(d.continent == c) & (d.provider == key)].n.sum() for c in conts])
        ax.barh(conts, vals, left=left, color=color, label=label, height=0.62, edgecolor="white", linewidth=1)
        left += vals
    for i, v in enumerate(left):
        ax.text(v + 0.8, i, f"{int(v)}", va="center", fontsize=10, color=INK)
    ax.set_xlabel("Public cloud regions")
    ax.grid(axis="y", visible=False)
    ax.legend(frameon=False, loc="lower right", ncol=4, fontsize=9)
    title(fig, "Four cloud providers run 206 public regions, and 6 of them are in Africa",
          "Five are in South Africa (Johannesburg and Cape Town) and one, Oracle's, is in Casablanca.", y=1.06)
    fig.subplots_adjust(top=0.86)
    source(fig, "Sources: AWS ip-ranges.json, Google cloud.json, Oracle public_ip_ranges.json, Azure Retail Prices API regions, "
                "December 2026. Government and China regions excluded.", y=-0.03)
    fig.savefig(OUT / "cloud_regions.png")
    plt.close(fig)


def country_map():
    d = q("""select country, african_union_region as region, facilities, exchanges, exchange_capacity_gbps, internet_users
             from marts.mart_country_infrastructure where internet_users is not null order by facilities desc""")
    fig, ax = plt.subplots(figsize=(9.5, 6))
    for region, color in REGION.items():
        s = d[d.region == region]
        ax.scatter(s.internet_users / 1e6, s.facilities, s=30 + s.exchange_capacity_gbps.clip(upper=20000) / 60,
                   color=color, alpha=0.75, edgecolor="white", lw=0.6, label=f"{region} Africa")
    nudge = {"Mozambique": (-8, 6, "right"), "Cameroon": (-4, 8, "right"), "Kenya": (8, -10, "left")}
    for _, r in d[(d.facilities >= 6) | (d.internet_users > 3e7)].iterrows():
        dx, dy, ha = nudge.get(r.country, (5, 3, "left"))
        ax.annotate(r.country, (r.internet_users / 1e6, r.facilities), xytext=(dx, dy), textcoords="offset points",
                    fontsize=8, color=INK, ha=ha)
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_xlabel("Internet users, millions (log scale)")
    ax.set_ylabel("Data centres listed in PeeringDB")
    leg = ax.legend(frameon=False, fontsize=8, loc="upper left")
    for h in leg.legend_handles:
        h.set_sizes([40])
    zero = (d.facilities == 0).sum()
    top4 = d.head(4)
    share = top4.facilities.sum() / q("select sum(facilities) as n from marts.mart_country_infrastructure").n[0] * 100
    title(fig, f"{', '.join(top4.country[:3])} and {top4.country.iloc[3]} hold {share:.0f}% of Africa's listed data centres",
          f"Each dot is a country, sized by internet exchange capacity. {zero} countries with internet users have none listed.")
    fig.subplots_adjust(top=0.87)
    source(fig, "Sources: PeeringDB, World Bank. Facility counts are what operators list in PeeringDB and undercount the total.")
    fig.savefig(OUT / "country_facilities.png")
    plt.close(fig)


def prices():
    d = q("select * from marts.mart_cloud_prices")
    metrics = [("egress_gb", "Sending 1 GB to the internet", "${:.3f}"), ("storage_gb_month", "Storing 1 GB for a month", "${:.4f}"),
               ("vm_4vcpu_16gb_month", "A 4 vCPU, 16 GB server for a month (Azure)", "${:.0f}")]
    fig, axes = plt.subplots(1, 3, figsize=(13, 5.2))
    for ax, (metric, label, fmt) in zip(axes, metrics):
        s = d[d.metric == metric].copy()
        s["name"] = s.provider.str.upper().str.replace("AZURE", "Azure") + " " + s.label
        s = s.sort_values("usd")
        colors = [AFRICA if c == "Africa" else EUROPE if c == "Europe" else OTHER for c in s.continent]
        ax.barh(s.name, s.usd, color=colors, height=0.7)
        for i, v in enumerate(s.usd):
            ax.text(v * 1.01, i, fmt.format(v), va="center", fontsize=7.5, color=INK)
        ax.set_title(label, fontsize=10, loc="left", color=INK)
        ax.tick_params(axis="y", labelsize=8)
        ax.grid(axis="y", visible=False)
        ax.set_xlim(0, s.usd.max() * 1.25)
    title(fig, "Hosting in Africa's cloud regions costs more than in Europe, most of all to send data out",
          "List prices in US dollars, December 2026. Red: African regions. Blue: European regions.", y=1.03)
    fig.subplots_adjust(top=0.86, wspace=0.55)
    source(fig, "Sources: AWS Price List (Amazon S3 Standard first tier, data transfer out first paid tier), Azure Retail Prices API "
                "(Hot LRS blob, standard data transfer out, D4s v5 Linux pay as you go x 730 hours).", y=-0.02)
    fig.savefig(OUT / "cloud_prices.png")
    plt.close(fig)


def growth():
    d = q("""select continent, listed_year, cumulative from marts.mart_listing_growth
             where kind = 'facilities' and continent in ('Africa', 'Middle East', 'South America') and listed_year <= 2026""")
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for cont, color in (("Africa", AFRICA), ("South America", EUROPE), ("Middle East", OTHER)):
        s = d[d.continent == cont]
        ax.plot(s.listed_year, s.cumulative, color=color, lw=2.2)
        ax.text(s.listed_year.iloc[-1] + 0.2, s.cumulative.iloc[-1], cont, va="center", fontsize=9, color=INK)
    ax.set_xlim(None, 2028.5)
    ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(2))
    ax.set_ylabel("Facilities listed (cumulative)")
    af = d[d.continent == "Africa"].set_index("listed_year").cumulative
    sa = d[d.continent == "South America"].set_index("listed_year").cumulative
    title(fig, f"Africa's listed data centres doubled from {int(af[2020])} to {int(af[2026])} since 2020, about a third of South America's",
          "Facilities in PeeringDB today, counted by the year an operator first listed them.")
    fig.subplots_adjust(top=0.86)
    source(fig, "Source: PeeringDB. The year a site was listed, not built. Sites that closed have been removed.")
    fig.savefig(OUT / "listing_growth.png")
    plt.close(fig)


NAMES = None


def name(code):
    global NAMES
    if NAMES is None:
        NAMES = dict(con.sql("select iso2, country from marts.mart_country_infrastructure").fetchall())
    return NAMES.get(code, code)


def latency_from_kenya():
    d = q("""select target, target_in_africa, best_rtt_ms from marts.mart_latency_country
             where source_country = 'KE' order by best_rtt_ms""")
    d["place"] = [name(t) if a else t for t, a in zip(d.target, d.target_in_africa)]
    fig, ax = plt.subplots(figsize=(9, 7.5))
    y = np.arange(len(d))[::-1]
    ax.barh(y, d.best_rtt_ms, color=[AFRICA if a else EUROPE for a in d.target_in_africa], height=0.7)
    for yi, v in zip(y, d.best_rtt_ms):
        ax.text(v + 2, yi, f"{v:.0f}", va="center", fontsize=8, color=INK)
    ax.set_yticks(y)
    ax.set_yticklabels(d.place, fontsize=9)
    ax.set_xlabel("Round-trip time from Kenya, milliseconds")
    ax.grid(axis="y", visible=False)
    paris = d[d.target == "Paris"].best_rtt_ms.iloc[0]
    slower = d[d.target_in_africa & (d.best_rtt_ms > paris)]
    title(fig, f"From Kenya, Paris answers faster than {len(slower)} of the {int(d.target_in_africa.sum())} African countries measured",
          "Red: anchors in other African countries. Blue: hub cities outside Africa.", y=1.03)
    fig.subplots_adjust(top=0.92)
    source(fig, "Source: RIPE Atlas anchoring mesh pings, 12:00 to 13:00 UTC, 10 to 16 December 2026. "
                "Median of the fastest of three pings, fastest anchor pair per place.", y=0.0)
    fig.savefig(OUT / "latency_from_kenya.png")
    plt.close(fig)


def routing():
    d = q("""select least(source_country, target_country) as a, greatest(source_country, target_country) as b,
                    min(direct_ms) as direct_ms, min(via_ms) as via_ms
             from marts.mart_african_routing where via_ms is not null group by all""")
    d["via_hub"] = d.direct_ms >= 0.9 * d.via_ms
    fig, ax = plt.subplots(figsize=(8, 7))
    for flag, color, label in ((False, OTHER, "Direct path clearly faster"), (True, AFRICA, "Direct path about as slow as the detour")):
        s = d[d.via_hub == flag]
        ax.scatter(s.via_ms, s.direct_ms, s=28, color=color, alpha=0.8, edgecolor="white", lw=0.5, label=f"{label} ({len(s)})")
    top = max(d.via_ms.max(), d.direct_ms.max()) * 1.05
    ax.plot([0, top], [0, top], color=MUTED, lw=1, ls="--")
    ax.text(top * 0.97, top * 0.93, "direct = detour", ha="right", fontsize=8, color=MUTED, rotation=45)
    ax.set_xlim(0, top)
    ax.set_ylim(0, top)
    ax.set_xlabel("Fastest detour through one hub outside Africa, ms")
    ax.set_ylabel("Direct round trip between the two countries, ms")
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    share = d.via_hub.mean() * 100
    title(fig, f"{d.via_hub.sum()} of {len(d)} pairs of African countries ({share:.0f}%) talk about as slowly as via Europe or beyond",
          "Each dot is a pair of countries. The detour adds the two countries' round trips to the same hub city.", y=1.03)
    fig.subplots_adjust(top=0.9)
    source(fig, "Source: RIPE Atlas anchoring mesh pings, 10 to 16 December 2026. Hubs: London, Frankfurt, Amsterdam, Paris, "
                "Marseille, Lisbon, Dublin, Dubai, Fujairah, Mumbai, Ashburn, New York, Singapore.", y=0.0)
    fig.savefig(OUT / "routing.png")
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in (africa_share, cloud_regions, country_map, prices, growth, latency_from_kenya, routing):
        f()
        print("drew", f.__name__)


if __name__ == "__main__":
    main()

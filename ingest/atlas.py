"""Ping round-trip times between RIPE Atlas anchors: from every live anchor in Africa to every live anchor in Africa
and to anchors in the hub cities where African traffic is often carried or hosted.

RIPE Atlas anchors ping each other every four minutes in the "anchoring mesh". This script reads the IPv4 mesh ping
results for one hour (12:00 to 13:00 UTC) on each of seven days, filtered to African source anchors, and keeps only
the fields the analysis needs. Results are public under the RIPE Atlas terms (Art. 4, research use).

    python -I ingest/atlas.py 2026-12-10 7
"""
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "atlas"
API = "https://atlas.ripe.net/api/v2"
AFRICA = set("DZ AO BJ BW BF BI CV CM CF TD KM CG CD CI DJ EG GQ ER SZ ET GA GM GH GN GW KE LS LR LY MG MW ML MR MU "
             "MA MZ NA NE NG RW ST SN SC SL SO ZA SS SD TZ TG TN UG ZM ZW RE YT".split())
# Hub cities outside Africa: where the big cloud regions and the main internet exchanges that carry African traffic are.
HUBS = {("GB", "London"), ("DE", "Frankfurt"), ("NL", "Amsterdam"), ("FR", "Paris"), ("FR", "Marseille"),
        ("PT", "Lisbon"), ("IE", "Dublin"), ("AE", "Dubai"), ("AE", "Fujairah"), ("IN", "Mumbai"),
        ("US", "Ashburn"), ("US", "New York"), ("SG", "Singapore")}
PER_HUB = 3

session = requests.Session()
session.headers["User-Agent"] = "research-pipeline (africa-data-infrastructure)"


def pages(url):
    while url:
        for attempt in range(5):
            r = session.get(url, timeout=180)
            if r.status_code == 200:
                break
            time.sleep(10 * (attempt + 1))
        r.raise_for_status()
        d = r.json()
        yield from d["results"]
        url = d["next"]


def main(first_day, days):
    OUT.mkdir(parents=True, exist_ok=True)
    anchors = list(pages(f"{API}/anchors/?page_size=500"))
    keep = ["id", "probe", "fqdn", "city", "country", "as_v4", "date_live", "is_disabled", "date_decommissioned"]
    a = pd.DataFrame(anchors)[keep]
    a["longitude"] = [x["geometry"]["coordinates"][0] for x in anchors]
    a["latitude"] = [x["geometry"]["coordinates"][1] for x in anchors]
    a.to_parquet(OUT / "anchors.parquet")
    live = a[a.is_disabled.eq(False) & a.date_decommissioned.isna()]

    meas = pd.DataFrame(pages(f"{API}/measurements/?description__startswith=Anchoring%20Mesh%20Measurement:%20Ping%20IPv4"
                              f"&status=2&page_size=500&fields=id,target,description"))
    meas["fqdn"] = meas.description.str.extract(r"for anchor (\S+)$")[0]
    meas = meas.merge(live, on="fqdn")[["id_x", "fqdn", "city", "country", "probe"]].rename(columns={"id_x": "msm_id"})
    meas.to_parquet(OUT / "mesh_ping_measurements.parquet")

    african = meas[meas.country.isin(AFRICA)]
    hubs = (meas[[(c, city) in HUBS for c, city in zip(meas.country, meas.city)]]
            .sort_values("msm_id").groupby(["country", "city"]).head(PER_HUB))
    targets = pd.concat([african, hubs])
    sources = ",".join(str(p) for p in live[live.country.isin(AFRICA)].probe)
    print(f"{len(targets)} targets ({len(african)} African, {len(hubs)} hub), "
          f"{live.country.isin(AFRICA).sum()} African source anchors")

    start = datetime.fromisoformat(first_day).replace(hour=12, tzinfo=timezone.utc)
    for d in range(days):
        t0 = int((start + timedelta(days=d)).timestamp())
        path = OUT / f"ping_{(start + timedelta(days=d)).date()}.parquet"
        if path.exists():
            continue
        rows = []
        for msm in targets.msm_id:
            url = f"{API}/measurements/{msm}/results/?start={t0}&stop={t0 + 3600}&probe_ids={sources}&format=json"
            for attempt in range(5):
                r = session.get(url, timeout=180)
                if r.status_code in (200, 400):
                    break
                time.sleep(10 * (attempt + 1))
            if r.status_code == 400:  # the measurement started after this window (a new anchor)
                print("skip", msm, r.json()["error"]["errors"][0]["detail"])
                continue
            r.raise_for_status()
            for x in r.json():
                rows.append({"msm_id": msm, "prb_id": x["prb_id"], "timestamp": x["timestamp"], "sent": x.get("sent"),
                             "rcvd": x.get("rcvd"), "min_ms": x.get("min"), "avg_ms": x.get("avg")})
        pd.DataFrame(rows).to_parquet(path)
        print(path.name, len(rows))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))

"""Public cloud regions, prices and country indicators.

Regions come from each provider's published machine-readable list: AWS ip-ranges.json, Google cloud.json, Oracle
public_ip_ranges.json and the regions in Azure's Retail Prices API. Prices come from the AWS Price List bulk files for
Amazon S3 and data transfer (one small file per region) and from the Azure Retail Prices API. Country population and
internet use come from the World Bank API.

    python -I ingest/cloud.py
"""
import json
from pathlib import Path

import requests

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
# Regions compared on price: Africa's regions and the ones most often used to serve African users.
AWS_REGIONS = ["af-south-1", "eu-west-1", "eu-central-1", "eu-south-1", "me-central-1", "me-south-1", "ap-south-1", "us-east-1"]
AZURE_REGIONS = ["southafricanorth", "southafricawest", "westeurope", "northeurope", "germanywestcentral", "francecentral",
                 "uaenorth", "qatarcentral", "centralindia", "eastus"]
WB_INDICATORS = ["SP.POP.TOTL", "IT.NET.USER.ZS", "NY.GDP.PCAP.CD", "EG.ELC.ACCS.ZS"]

session = requests.Session()
session.headers["User-Agent"] = "research-pipeline (africa-data-infrastructure)"


def save(folder, name, data):
    (RAW / folder).mkdir(parents=True, exist_ok=True)
    (RAW / folder / name).write_text(json.dumps(data))


def get(url, **kw):
    r = session.get(url, timeout=300, **kw)
    r.raise_for_status()
    return r.json()


def azure(filter_):
    items, url = [], "https://prices.azure.com/api/retail/prices"
    params = {"$filter": filter_}
    while url:
        d = get(url, params=params)
        items += d["Items"]
        url, params = d.get("NextPageLink"), None
    return items


def main():
    save("cloud", "aws_ip_ranges.json", get("https://ip-ranges.amazonaws.com/ip-ranges.json"))
    save("cloud", "gcp_cloud.json", get("https://www.gstatic.com/ipranges/cloud.json"))
    save("cloud", "oci_public_ip_ranges.json", get("https://docs.oracle.com/en-us/iaas/tools/public_ip_ranges.json"))

    for region in AWS_REGIONS:
        for service in ("AmazonS3", "AWSDataTransfer"):
            save("pricing", f"aws_{service}_{region}.json",
                 get(f"https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/{service}/current/{region}/index.json"))
    print("aws prices", len(AWS_REGIONS), "regions")

    vm = azure("serviceName eq 'Virtual Machines' and armSkuName eq 'Standard_D4s_v5' and priceType eq 'Consumption'")
    save("pricing", "azure_vm_d4s_v5.json", vm)
    regions = " or ".join(f"armRegionName eq '{r}'" for r in AZURE_REGIONS)
    storage = azure(f"serviceName eq 'Storage' and skuName eq 'Hot LRS' and productName eq 'General Block Blob v2' and ({regions})")
    save("pricing", "azure_blob_hot_lrs.json", storage)
    egress = azure(f"serviceName eq 'Bandwidth' and priceType eq 'Consumption' and ({regions})")
    save("pricing", "azure_bandwidth.json", egress)
    print("azure", len(vm), "vm rows", len(storage), "storage rows", len(egress), "bandwidth rows")

    for ind in WB_INDICATORS:
        d = get(f"https://api.worldbank.org/v2/country/all/indicator/{ind}?format=json&date=2015:2025&per_page=20000")
        save("worldbank", f"{ind}.json", d[1])
        print(ind, len(d[1]))
    countries = get("https://api.worldbank.org/v2/country?format=json&per_page=400")
    save("worldbank", "countries.json", countries[1])


if __name__ == "__main__":
    main()

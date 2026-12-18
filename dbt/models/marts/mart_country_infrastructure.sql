-- One row per African country: listed data centres, exchanges and exchange capacity, cloud regions and RIPE Atlas
-- anchors, against population and internet users from the World Bank.
with c as (select * from {{ ref('african_countries') }}),
fac as (select country, count(*) as facilities, sum(networks) as facility_network_listings
        from {{ ref('stg_peeringdb__facilities') }} group by 1),
ix as (select country, count(*) as exchanges from {{ ref('stg_peeringdb__exchanges') }} group by 1),
ports as (
    select x.country, count(*) as exchange_ports, count(distinct p.net_id) as exchange_networks,
           sum(p.speed_mbps) / 1e3 as exchange_capacity_gbps
    from {{ ref('stg_peeringdb__exchange_ports') }} p join {{ ref('stg_peeringdb__exchanges') }} x using (ix_id)
    group by 1
),
cloud as (select country, count(*) as cloud_regions from {{ ref('stg_cloud__regions') }} where not restricted group by 1),
anchors as (select country, count(*) as atlas_anchors from {{ ref('stg_atlas__anchors') }} group by 1),
wb as (
    select iso3,
           max(value) filter (where indicator = 'SP.POP.TOTL') as population,
           max(value) filter (where indicator = 'IT.NET.USER.ZS') as internet_pct,
           max(year) filter (where indicator = 'IT.NET.USER.ZS') as internet_year,
           max(value) filter (where indicator = 'NY.GDP.PCAP.CD') as gdp_per_capita,
           max(value) filter (where indicator = 'EG.ELC.ACCS.ZS') as electricity_access_pct
    from {{ ref('stg_worldbank__indicators') }} group by 1
)
select c.iso2, c.iso3, c.country, c.african_union_region,
       coalesce(fac.facilities, 0) as facilities, coalesce(ix.exchanges, 0) as exchanges,
       coalesce(ports.exchange_networks, 0) as exchange_networks, coalesce(ports.exchange_capacity_gbps, 0) as exchange_capacity_gbps,
       coalesce(cloud.cloud_regions, 0) as cloud_regions, coalesce(anchors.atlas_anchors, 0) as atlas_anchors,
       wb.population, wb.internet_pct, wb.internet_year, wb.population * wb.internet_pct / 100 as internet_users,
       wb.gdp_per_capita, wb.electricity_access_pct,
       coalesce(fac.facilities, 0) / nullif(wb.population * wb.internet_pct / 100, 0) * 1e7 as facilities_per_10m_users
from c
left join fac on fac.country = c.iso2 left join ix on ix.country = c.iso2 left join ports on ports.country = c.iso2
left join cloud on cloud.country = c.iso2 left join anchors on anchors.country = c.iso2
left join wb on wb.iso3 = c.iso3

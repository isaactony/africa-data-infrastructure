-- Where the world's listed data centres, exchanges, exchange capacity and public cloud regions are, by continent,
-- with Africa's share of the world's internet users for comparison.
-- PeeringDB lists Australia separately, so it is folded into Asia Pacific to match the cloud providers' grouping.
-- Africa means the 55 African Union countries in the seed (PeeringDB files Egypt under the Middle East). REUNIX in
-- Reunion, a French department, goes to Other.
with af as (select iso2 from {{ ref('african_countries') }}),
fac as (select case when country in (select iso2 from af) then 'Africa' when region_continent = 'Africa' then 'Other' else replace(region_continent, 'Australia', 'Asia Pacific') end as continent,
               count(*) as facilities from {{ ref('stg_peeringdb__facilities') }} group by 1),
ix as (select case when country in (select iso2 from af) then 'Africa' when region_continent = 'Africa' then 'Other' else replace(region_continent, 'Australia', 'Asia Pacific') end as continent,
              count(*) as exchanges from {{ ref('stg_peeringdb__exchanges') }} group by 1),
cap as (
    select case when x.country in (select iso2 from af) then 'Africa' when x.region_continent = 'Africa' then 'Other' else replace(x.region_continent, 'Australia', 'Asia Pacific') end as continent, sum(p.speed_mbps) / 1e3 as exchange_capacity_gbps
    from {{ ref('stg_peeringdb__exchange_ports') }} p join {{ ref('stg_peeringdb__exchanges') }} x using (ix_id)
    group by 1
),
cloud as (
    select case continent when 'Asia-Pacific' then 'Asia Pacific' else continent end as continent, count(*) as cloud_regions
    from {{ ref('stg_cloud__regions') }} where not restricted group by 1
)
select continent, coalesce(facilities, 0) as facilities, coalesce(exchanges, 0) as exchanges,
       coalesce(exchange_capacity_gbps, 0) as exchange_capacity_gbps, coalesce(cloud_regions, 0) as cloud_regions,
       facilities / sum(facilities) over () as share_facilities,
       exchange_capacity_gbps / sum(exchange_capacity_gbps) over () as share_exchange_capacity,
       cloud_regions / sum(cloud_regions) over () as share_cloud_regions
from fac full join ix using (continent) full join cap using (continent) full join cloud using (continent)
where continent is not null

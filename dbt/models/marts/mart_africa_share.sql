-- Africa's share of the world's people and internet users (World Bank, latest year since 2020) next to its share of
-- listed data centres, exchange capacity and public cloud regions.
with wb as (
    select iso3, max(value) filter (where indicator = 'SP.POP.TOTL') as population,
           max(value) filter (where indicator = 'SP.POP.TOTL') * max(value) filter (where indicator = 'IT.NET.USER.ZS') / 100 as internet_users
    from {{ ref('stg_worldbank__indicators') }} group by 1
),
world as (select population, internet_users from wb where iso3 = 'WLD'),
africa as (select sum(population) as population, sum(internet_users) as internet_users
           from wb where iso3 in (select iso3 from {{ ref('african_countries') }})),
infra as (select * from {{ ref('mart_continent_summary') }} where continent = 'Africa')
select 'population' as measure, africa.population / world.population as africa_share from africa, world
union all select 'internet users', africa.internet_users / world.internet_users from africa, world
union all select 'listed data centres', share_facilities from infra
union all select 'internet exchange capacity', share_exchange_capacity from infra
union all select 'public cloud regions', share_cloud_regions from infra

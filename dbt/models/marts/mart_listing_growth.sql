-- Facilities and exchanges still listed today, by the year they were first added to PeeringDB. This is when an
-- operator listed a site, not when it was built, so it shows how fast Africa's listed infrastructure has grown.
with f as (select case when country in (select iso2 from {{ ref('african_countries') }}) then 'Africa' when region_continent = 'Africa' then 'Other' else region_continent end as continent, listed_year, count(*) as n from {{ ref('stg_peeringdb__facilities') }} group by all),
x as (select case when country in (select iso2 from {{ ref('african_countries') }}) then 'Africa' when region_continent = 'Africa' then 'Other' else region_continent end as continent, listed_year, count(*) as n from {{ ref('stg_peeringdb__exchanges') }} group by all)
select 'facilities' as kind, continent, listed_year, n, sum(n) over (partition by continent order by listed_year) as cumulative from f
union all
select 'exchanges', continent, listed_year, n, sum(n) over (partition by continent order by listed_year) from x

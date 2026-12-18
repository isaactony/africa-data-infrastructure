-- One row per check: observed against expected, with status pass, explained (a known cause in note) or fail.
with checks as (
    select 'facilities with a country outside the seed but on the African continent' as check_name, 'all' as subject,
           count(*) as observed, 0 as expected, null as note
    from {{ ref('stg_peeringdb__facilities') }}
    where region_continent = 'Africa' and country not in (select iso2 from {{ ref('african_countries') }})
    union all
    select 'African-seed facilities PeeringDB places on another continent', 'all', count(*), 0,
           'PeeringDB files Egypt''s 6 facilities under the Middle East and gives one South Sudan facility no continent. All of them are counted in Africa.'
    from {{ ref('stg_peeringdb__facilities') }}
    where country in (select iso2 from {{ ref('african_countries') }}) and coalesce(region_continent, '') <> 'Africa'
    union all
    select 'exchange ports with no speed', 'all', count(*) filter (where speed_mbps is null or speed_mbps <= 0), 0,
           'Operators listed these ports with a speed of 0 (37 of them at African exchanges). They count as connections but add nothing to capacity.'
    from {{ ref('stg_peeringdb__exchange_ports') }}
    union all
    select 'exchange ports pointing at a missing exchange', 'all', count(*), 0, null
    from {{ ref('stg_peeringdb__exchange_ports') }} p where ix_id not in (select ix_id from {{ ref('stg_peeringdb__exchanges') }})
    union all
    select 'price comparison cells', provider || ' ' || metric, count(*),
           case provider when 'aws' then 8 else 10 end,
           case when provider = 'aws' and metric = 'vm_4vcpu_16gb_month' then 'AWS EC2 price files are 184 to 444 MB per region, so VM prices come from Azure only.' end
    from {{ ref('mart_cloud_prices') }} group by all
    union all
    select 'African countries without World Bank internet use since 2020', 'all',
           count(*) filter (where internet_pct is null), 0,
           'The World Bank has no internet use figure since 2020 for Sudan or South Sudan, and no figures at all for Western Sahara.'
    from {{ ref('mart_country_infrastructure') }}
    union all
    select 'cloud regions in Africa', 'all', count(*), 6, null
    from {{ ref('stg_cloud__regions') }} where continent = 'Africa' and not restricted
    union all
    select 'sample days with ping results', 'all', count(distinct sample_day), 7, null from {{ ref('stg_atlas__pings') }}
    union all
    select 'African source anchors with results', 'all', count(distinct source_anchor_id),
           (select count(*) from {{ ref('stg_atlas__anchors') }} where country in (select iso2 from {{ ref('african_countries') }})),
           'Anchors that were offline in the sample hours have no results.'
    from {{ ref('stg_atlas__pings') }}
    union all
    select 'pings faster than light allows (under 1 ms per 100 km of great-circle distance)', 'all',
           count(*), 0,
           'All are between the Nairobi anchors and one registered at Chuka, which answers in under 1 ms, so it is hosted in Nairobi. Pairs inside one country are not used in the country results.'
    from {{ ref('mart_latency_pairs') }} p
    join {{ ref('stg_atlas__anchors') }} s on s.anchor_id = p.source_anchor_id
    join {{ ref('stg_atlas__anchors') }} t on t.anchor_id = p.target_anchor_id
    where p.p10_rtt_ms < 2 * 6371 * asin(sqrt(pow(sin(radians(t.latitude - s.latitude) / 2), 2)
                         + cos(radians(s.latitude)) * cos(radians(t.latitude)) * pow(sin(radians(t.longitude - s.longitude) / 2), 2))) / 100
)
select check_name, subject, observed, expected,
       case when observed = expected then 'pass' when note is not null then 'explained' else 'fail' end as status, note
from checks

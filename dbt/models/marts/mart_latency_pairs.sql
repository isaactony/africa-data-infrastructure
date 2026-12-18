-- Round-trip time from each African source anchor to each target anchor: the median over seven days of the fastest
-- of three pings, and the share of pings answered. Pairs inside the same country are kept but flagged.
with pings as (select * from {{ ref('stg_atlas__pings') }}),
pair as (
    select source_anchor_id, source_country, source_city, target_anchor_id, target_country, target_city,
           count(*) as results, sum(sent) as sent, sum(rcvd) as rcvd,
           median(min_ms) as median_rtt_ms, quantile_cont(min_ms, 0.1) as p10_rtt_ms,
           count(distinct sample_day) as days
    from pings group by all
)
select pair.*, rcvd / nullif(sent, 0) as answered, source_country = target_country as same_country,
       ta.country in (select iso2 from {{ ref('african_countries') }}) as target_in_africa
from pair
join {{ ref('stg_atlas__anchors') }} ta on ta.anchor_id = pair.target_anchor_id

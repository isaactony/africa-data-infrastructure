-- For each pair of African countries, compare the direct round-trip time with the fastest path through a hub outside
-- Africa (source to hub plus target to hub). When the direct path is nearly as slow as going through the hub, the
-- traffic is most likely being carried through it.
with c as (select * from {{ ref('mart_latency_country') }}),
direct as (select source_country, target_country, best_rtt_ms as direct_ms from c where target_in_africa),
hub as (select source_country, target as hub, best_rtt_ms as hub_ms from c where not target_in_africa),
via as (
    select d.source_country, d.target_country, a.hub, a.hub_ms + b.hub_ms as via_ms
    from direct d join hub a on a.source_country = d.source_country
    join hub b on b.source_country = d.target_country and b.hub = a.hub
),
best_via as (select * from via qualify row_number() over (partition by source_country, target_country order by via_ms) = 1)
select d.source_country, d.target_country, d.direct_ms, v.hub as best_hub, v.via_ms,
       d.direct_ms / v.via_ms as direct_over_via,
       d.direct_ms >= {{ var('via_hub_ratio') }} * v.via_ms as likely_via_hub
from direct d left join best_via v using (source_country, target_country)

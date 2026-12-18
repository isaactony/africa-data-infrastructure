-- Best round-trip time from each African country to each target place: the fastest anchor pair's median. Targets in
-- Africa are grouped by country, targets outside Africa by hub city.
with p as (select * from {{ ref('mart_latency_pairs') }} where median_rtt_ms is not null and answered >= 0.5 and not same_country)
select source_country,
       case when target_in_africa then target_country else target_city end as target,
       target_country, target_in_africa,
       min(median_rtt_ms) as best_rtt_ms, median(median_rtt_ms) as median_rtt_ms, count(*) as anchor_pairs
from p group by all

-- One row per ping result (three packets) from an African source anchor to a target anchor.
-- min_ms is the fastest of the three replies, the usual estimate of path latency without queueing.
select p.sample_day::date as sample_day, to_timestamp(p.timestamp) as measured_at,
       s.anchor_id as source_anchor_id, s.country as source_country, s.city as source_city,
       t.anchor_id as target_anchor_id, t.country as target_country, t.city as target_city,
       p.sent, p.rcvd, case when p.min_ms > 0 then p.min_ms end as min_ms
from {{ source('raw', 'atlas_pings') }} p
join {{ source('raw', 'atlas_mesh_measurements') }} m on m.msm_id = p.msm_id
join {{ ref('stg_atlas__anchors') }} t on t.probe_id = m.probe
join {{ ref('stg_atlas__anchors') }} s on s.probe_id = p.prb_id
where s.anchor_id <> t.anchor_id

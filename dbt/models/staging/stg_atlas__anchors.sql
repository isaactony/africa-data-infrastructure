select id as anchor_id, probe as probe_id, fqdn, city, upper(country) as country, as_v4 as asn, latitude, longitude,
       date_live::timestamp as live_since
from {{ source('raw', 'atlas_anchors') }}
where not is_disabled and date_decommissioned is null

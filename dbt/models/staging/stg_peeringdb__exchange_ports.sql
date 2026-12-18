-- One row per network connection to an exchange. Speed is the port capacity in Mbps.
select id as port_id, ix_id, net_id, asn, speed as speed_mbps, operational, created::timestamp as listed_at
from {{ source('raw', 'peeringdb_netixlan') }}
where status = 'ok'

select id as ix_id, org_id, name as exchange, city, upper(country) as country, region_continent,
       coalesce(net_count, 0) as networks, coalesce(fac_count, 0) as facilities,
       created::timestamp as listed_at, year(created::timestamp) as listed_year
from {{ source('raw', 'peeringdb_ix') }}
where status = 'ok'

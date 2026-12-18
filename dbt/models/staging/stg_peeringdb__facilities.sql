select id as facility_id, org_id, city, upper(country) as country, region_continent, latitude, longitude,
       coalesce(net_count, 0) as networks, coalesce(ix_count, 0) as exchanges, coalesce(carrier_count, 0) as carriers,
       created::timestamp as listed_at, year(created::timestamp) as listed_year
from {{ source('raw', 'peeringdb_fac') }}
where status = 'ok'

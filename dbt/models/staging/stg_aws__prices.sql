select service, region, usagetype, volume_type, transfer_type, from_location, to_location,
       try_cast(begin_range as double) as begin_gb, try_cast(nullif(end_range, 'Inf') as double) as end_gb,
       unit, usd, description, effective_date::date as effective_date, publication_date::timestamp as published_at
from {{ source('raw', 'aws_prices') }}

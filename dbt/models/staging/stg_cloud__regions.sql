select provider, region, continent, nullif(country, '') as country, nullif(city, '') as city, restricted
from {{ ref('cloud_regions') }}

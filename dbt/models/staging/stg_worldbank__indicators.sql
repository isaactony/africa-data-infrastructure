-- Latest non-null value from 2020 onwards for each country and indicator.
select iso3, indicator, year, value
from {{ source('raw', 'worldbank_indicators') }}
where value is not null and year >= 2020
qualify row_number() over (partition by iso3, indicator order by year desc) = 1

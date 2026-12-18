select file, armRegionName as region, location, serviceName as service, productName as product, skuName as sku,
       armSkuName as arm_sku, meterName as meter, unitOfMeasure as unit, tierMinimumUnits as tier_min,
       retailPrice as usd, effectiveStartDate::timestamp as effective_from
from {{ source('raw', 'azure_prices') }}
where currencyCode = 'USD'

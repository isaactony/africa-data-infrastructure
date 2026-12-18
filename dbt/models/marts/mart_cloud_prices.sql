-- List prices for the same thing in each region: object storage per GB-month (first tier), data sent out to the
-- internet per GB (first paid tier) and a 4 vCPU, 16 GB general-purpose Linux VM per month (730 hours).
with aws_storage as (
    select 'aws' as provider, region, 'storage_gb_month' as metric, usd
    from {{ ref('stg_aws__prices') }}
    where service = 'AmazonS3' and volume_type = 'Standard' and usagetype like '%TimedStorage-ByteHrs'
      and usagetype not like '%-%-%TimedStorage%' and begin_gb = 0
),
aws_egress as (
    select 'aws', region, 'egress_gb', usd
    from {{ ref('stg_aws__prices') }}
    where service = 'AWSDataTransfer' and transfer_type = 'AWS Outbound' and to_location = 'External'
      and usagetype like '%DataTransfer-Out-Bytes' and usagetype not like 'Global%' and begin_gb = 0
),
azure_vm as (
    select 'azure', region, 'vm_4vcpu_16gb_month', usd * 730
    from {{ ref('stg_azure__prices') }}
    where file = 'azure_vm_d4s_v5' and sku = 'Standard_D4s_v5' and product not like '%Windows%'
),
azure_storage as (
    select 'azure', region, 'storage_gb_month', usd
    from {{ ref('stg_azure__prices') }}
    where file = 'azure_blob_hot_lrs' and meter = 'Hot LRS Data Stored' and tier_min = 0
),
azure_egress as (
    select 'azure', region, 'egress_gb', usd
    from {{ ref('stg_azure__prices') }}
    where file = 'azure_bandwidth' and product = 'Rtn Preference: MGN' and meter = 'Standard Data Transfer Out' and usd > 0
    qualify tier_min = min(tier_min) over (partition by region)
),
prices as (
    select * from aws_storage union all select * from aws_egress union all select * from azure_vm
    union all select * from azure_storage union all select * from azure_egress
)
select p.provider, p.region, r.label, r.continent, p.metric, p.usd,
       p.usd / min(p.usd) filter (where r.continent = 'Europe') over (partition by p.provider, p.metric) as vs_cheapest_europe
from prices p join {{ ref('price_regions') }} r using (provider, region)

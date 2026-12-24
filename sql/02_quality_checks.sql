-- Each check counts bad rows. Every count must be zero.
create or replace view quality_checks as
select 'row count is not 64,000' as check_name, abs(count(*) - 64000) as bad_rows from customers
union all select 'unknown arm',                  count(*) from customers where arm is null
union all select 'missing value',                count(*) from customers
    where recency_months is null or past_spend is null or channel is null or area_type is null
       or visited is null or converted is null or spend is null
union all select 'flag is not 0 or 1',           count(*) from customers
    where visited not in (0, 1) or converted not in (0, 1)
union all select 'bought without visiting',      count(*) from customers where converted = 1 and visited = 0
union all select 'spend without a purchase',     count(*) from customers where spend > 0 and converted = 0
union all select 'purchase without spend',       count(*) from customers where converted = 1 and spend <= 0
union all select 'no past category',             count(*) from customers where past_category = 'Neither';

-- Smallest table that still lets Power BI recompute every metric and interval
-- under any combination of slicers. spend_squared is there for the variance.
create or replace view powerbi_mart as
select
    arm, past_spend_order, past_spend_band, past_category, customer_type, channel,
    count(*)                     as customers,
    sum(visited)                 as visitors,
    sum(converted)               as buyers,
    round(sum(spend), 2)         as revenue,
    round(sum(spend * spend), 4) as spend_squared
from customers
group by all;

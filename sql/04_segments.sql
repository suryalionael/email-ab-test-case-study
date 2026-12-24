-- Long format: one row per customer and pre-treatment dimension.
create or replace view customer_segments as
unpivot (
    select arm, visited, converted, spend,
           past_spend_order || '. ' || past_spend_band as "Past spend",
           past_category  as "Past category",
           customer_type  as "Customer type",
           channel        as "Channel",
           area_type      as "Area type",
           recency_band   as "Recency"
    from customers
) on "Past spend", "Past category", "Customer type", "Channel", "Area type", "Recency"
into name dimension value segment;

create or replace view metrics_by_segment as
select
    dimension,
    segment,
    arm,
    count(*)                                                                  as customers,
    sum(converted)                                                            as buyers,
    sum(converted) / count(*)                                                 as conversion_rate,
    sum(spend) / count(*)                                                     as revenue_per_customer,
    count(*) / sum(count(*)) over (partition by dimension, arm)               as share_of_arm
from customer_segments
group by dimension, segment, arm;

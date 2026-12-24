-- Metric definitions live here and nowhere else.
create or replace view metrics_by_arm as
select
    arm,
    count(*)                                  as customers,
    sum(visited)                              as visitors,
    sum(converted)                            as buyers,
    sum(spend)                                as revenue,
    -- primary
    sum(converted) / count(*)                 as conversion_rate,
    -- guardrail
    sum(spend) / count(*)                     as revenue_per_customer,
    -- counter-metrics
    sum(converted) / nullif(sum(visited), 0)  as conversion_per_visitor,
    sum(spend) / nullif(sum(converted), 0)    as average_order_value,
    -- diagnostic
    sum(visited) / count(*)                   as visit_rate
from customers
group by arm;

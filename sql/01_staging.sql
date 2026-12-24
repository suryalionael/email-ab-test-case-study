-- One row per customer, with readable names and pre-treatment segments.
-- The source has no customer id, so row order supplies a surrogate key.
create or replace table customers as
select
    row_number() over ()                                   as customer_id,
    case segment
        when 'No E-Mail'     then 'Control'
        when 'Mens E-Mail'   then 'Mens email'
        when 'Womens E-Mail' then 'Womens email'
    end                                                    as arm,
    recency                                                as recency_months,
    case
        when recency <= 3 then '01-03 months'
        when recency <= 6 then '04-06 months'
        when recency <= 9 then '07-09 months'
        else '10-12 months'
    end                                                    as recency_band,
    history                                                as past_spend,
    regexp_replace(history_segment, '^\d\) ', '')          as past_spend_band,
    cast(left(history_segment, 1) as integer)              as past_spend_order,
    case
        when mens = 1 and womens = 1 then 'Both'
        when mens = 1                then 'Mens only'
        when womens = 1              then 'Womens only'
        else 'Neither'
    end                                                    as past_category,
    case newbie when 1 then 'New' else 'Existing' end      as customer_type,
    channel,
    replace(zip_code, 'Surburban', 'Suburban')             as area_type,
    visit                                                  as visited,
    conversion                                             as converted,
    spend
from read_csv('data/raw/hillstrom.csv', header = true);

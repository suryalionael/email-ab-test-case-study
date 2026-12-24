# Email A/B Test: Which Campaign Should We Send?

A retailer can send recent customers a Men's email, a Women's email, or
nothing. This case study takes a real randomised experiment on 64,000
customers from business question to decision.

**Decision: send the Men's email to everyone and keep a 10% holdout.**
[Read the one-page memo](docs/MEMO.pdf).

![Effects with 95% intervals](outputs/figures/fig1_headline_effects.png)

## Results

| | No email | Men's email | Women's email |
|---|---:|---:|---:|
| Customers | 21,306 | 21,307 | 21,387 |
| **Primary:** conversion rate | 0.57% | **1.25%** | 0.88% |
| **Guardrail:** revenue per customer | $0.65 | **$1.42** | $1.08 |
| **Counter:** conversion per visitor | 5.4% | 6.9% | 5.8% |
| **Counter:** average order value | $114 | $114 | $122 |

1. **Both emails work, and Men's works better.** Men's beats Women's by 0.37
   points (95% interval 0.17 to 0.57, Holm-corrected p = 0.0003).
2. **It is worth about $7,700 per 10,000 customers emailed** ($4,851 to
   $10,545), before margin and send cost.
3. **There is no Simpson's paradox.** Men's beats no email in all 22 segments,
   and weighting by segment does not change the lift.
4. **The obvious personalisation idea is not proven.** Women's emails look as
   good as Men's among past Women's buyers, but that pattern has p = 0.019 before
   correcting for 18 segment tests and 0.31 after. A proper test needs about
   44,000 customers per email.

## Why check for Simpson's paradox if there isn't one?

Randomisation is what prevented it. If the retailer had sent the
Women's email mostly to lapsed customers, the same conversion rates would have
made a winning email look like a loser:

![Simpson's paradox scenario](outputs/figures/fig3_simpson_scenario.png)

[All segment effects](outputs/figures/fig2_segment_effects.png) are in the
figures folder.

## How it works

| Step | File |
|---|---|
| Plan: metrics, tests and decision rule | [docs/ANALYSIS_PLAN.md](docs/ANALYSIS_PLAN.md) |
| Clean data and 8 quality checks | [sql/01_staging.sql](sql/01_staging.sql), [sql/02_quality_checks.sql](sql/02_quality_checks.sql) |
| Metric definitions in DuckDB SQL | [sql/03_metrics.sql](sql/03_metrics.sql), [sql/04_segments.sql](sql/04_segments.sql) |
| Power, tests, intervals, segment checks | [scripts/abtest.py](scripts/abtest.py), [scripts/02_analyse.py](scripts/02_analyse.py) |
| Memo and figures | [scripts/03_write_up.py](scripts/03_write_up.py) |
| Power BI page | [powerbi/EmailExperiment.pbip](powerbi/EmailExperiment.pbip) |

Every number in the memo is generated from `outputs/results.json`. Tests check
the statistics against statsmodels and a simulation, and check that the
data inside the Power BI model gives the same answers as the Python analysis.

## Run it

```bash
make setup all test
```

To open the report, use Power BI Desktop on Windows: open
`powerbi/EmailExperiment.pbip`, then select **Refresh**. The data is stored in
the model, so there are no file paths to change. The intervals are DAX
measures, so they recalculate when you filter.

## Limits

- Unsubscribes, spam complaints, margin and send cost were not recorded. A
  real launch needs unsubscribe rate as a guardrail.
- Two weeks cannot show whether purchases were created or pulled forward.
- One send, from 2008. The method carries over; the effect size may not.
- The plan was written before I queried outcomes, but this is a well-known public
  dataset, so it is not a blind preregistration.

## Data

Kevin Hillstrom, [MineThatData E-Mail Analytics and Data Mining
Challenge](https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html),
2008. Downloaded from the source and checked by SHA-256. The raw file is not
stored in this repository.

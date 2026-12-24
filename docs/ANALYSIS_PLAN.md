# Analysis plan

Written after looking at the column list, pre-treatment columns and arm sizes, and before
querying visits, conversions or spend. This is a public 2008 dataset with
published analyses, so the plan limits my own choices. It is not a blind
preregistration.

## Business question

An online retailer can send customers who bought in the last 12 months a Men's
merchandise email, a Women's merchandise email, or nothing. **Which of the
three should it send, and should everyone get the same one?**

## Experiment

- Unit: customer. 64,000 customers, randomised about one third to each arm.
- Outcome window: two weeks after the send.
- Arms: `No E-Mail` (control), `Mens E-Mail`, `Womens E-Mail`.

## Metrics

| Role | Metric | Definition | What it protects against |
|---|---|---|---|
| Primary | Conversion rate | Customers who bought / customers assigned | |
| Guardrail | Revenue per customer | Total spend / customers assigned | More orders, but less money |
| Counter | Conversion per visitor | Buyers / customers who visited | Email that buys curious clicks, not purchases |
| Counter | Average order value | Total spend / buyers | More orders, but smaller baskets |
| Diagnostic | Visit rate | Visitors / customers assigned | Explains how the email works |

Conversion is primary because spend is mostly zeros with a long tail, so
it needs far more customers to detect the same relative change.

The two counter-metrics divide by something the email itself changes. They
compare different kinds of people across arms, so they are read as warnings,
not as causal effects.

Not measurable here: unsubscribes, spam complaints, margin, returns and send
cost. An actual email launch would need unsubscribe rate as a guardrail.

## Validity checks, before reading any result

1. Sample ratio mismatch: chi-square against equal thirds. Stop if p < 0.001.
2. Balance: every pre-treatment column, largest standardised difference < 0.05.
3. Logic: every buyer visited, and spend is positive only for buyers.

## Power

Planning baseline of 1% conversion, 80% power, two-sided alpha of 0.05/3 for
three comparisons. Report the minimum detectable effect at the actual sample
size, and at 0.5% and 2% baselines. Do not compute power from the observed
effect: that only restates the p-value.

## Tests

- Three comparisons: Men's vs control, Women's vs control, Men's vs Women's.
- Conversion: two-proportion z-test, Newcombe 95% interval, Holm correction
  over the three comparisons.
- Revenue per customer: Welch t-test, plus a bootstrap interval because
  spend is so skewed. Guardrail passes if the lower 95% bound is above -$0.10.

## Segments and Simpson's paradox

Segments, all measured before the send: past spend band, past category (Men's
only, Women's only, both), new customer, channel, area type, recency.

- Simpson's check: compare the pooled effect with the effect inside each
  segment and with the segment-weighted effect. Flag it if the sign flips.
- Does the effect differ by segment? One likelihood-ratio interaction test
  per comparison and segment, Holm-corrected across all 18.
- Target a segment only if its interaction test survives correction.

## Decision rule

1. An email is a candidate if its conversion lift over control is significant
   after Holm and it passes the revenue guardrail.
2. If both are candidates, choose the better one only if Men's vs Women's is
   itself significant after Holm. Otherwise say it is a tie.
3. Send different emails to different segments only under the rule above.

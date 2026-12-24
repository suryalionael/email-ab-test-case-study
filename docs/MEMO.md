# Send the Men's email to everyone, and keep a 10% holdout

Decision memo. Randomised test of 64,000 customers who bought in the last 12 months, measured for two weeks after the send.

## Recommendation

Send the Men's email to all recent customers. It raised two-week conversion from 0.57% to 1.25%. The Women's email also beat no email, but the Men's email beat it by 0.37 points (95% interval 0.17 to 0.57).

|  | No email | Men's email | Women's email |
|---|---:|---:|---:|
| Conversion rate (primary) | 0.57% | 1.25% | 0.88% |
| Revenue per customer (guardrail) | $0.65 | $1.42 | $1.08 |
| Conversion per visitor (counter) | 5.4% | 6.9% | 5.8% |
| Average order value (counter) | $114 | $114 | $122 |

![Effects with 95% intervals](../outputs/figures/fig1_headline_effects.png)

## What it is worth

For every 10,000 customers emailed: about 68 more orders (50 to 86) and $7,698 more revenue ($4,851 to $10,545). The send pays for itself if one email costs less than $0.77 times gross margin.

## Why I trust it

Arm sizes match a one-third split (p = 0.90) and customers were alike before the send. The result survives correction for three comparisons, the revenue guardrail passes, and average order value held steady. Simpson's paradox is ruled out: the Men's email beat no email in all 22 customer segments, and weighting by segment gives the same lift.

## What not to do yet

Do not send Women's emails to past Women's buyers. The two emails look tied in that group (+0.06 points for Men's, interval -0.23 to +0.35), but the evidence that past category matters does not survive correction (p = 0.019, corrected 0.31). Detecting a 0.2-point difference needs about 44,000 customers per email. This test had about 9,600.

## What this test cannot tell us

Unsubscribes, spam complaints, margin and send cost were not recorded. Two weeks is too short to see whether the email created purchases or pulled them forward. The data is from one send in 2008.

## Next steps

1. Agree the highest unsubscribe rate we will accept.
2. Send the Men's email, holding back a random 10%. Stop if unsubscribes pass that limit.
3. Compare 90-day revenue against the holdout.
4. Test Men's against Women's among past Women's buyers at the size above.

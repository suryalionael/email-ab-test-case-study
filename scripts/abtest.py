"""Statistical functions for the email experiment."""
import numpy as np
from scipy import optimize, stats


def two_proportion_z(x1, n1, x2, n2):
    """Two-sided pooled z-test for p1 - p2. Returns (z, p-value)."""
    pooled = (x1 + x2) / (n1 + n2)
    se = np.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    z = (x1 / n1 - x2 / n2) / se
    return z, 2 * stats.norm.sf(abs(z))


def wilson(x, n, confidence=0.95):
    z = stats.norm.ppf(0.5 + confidence / 2)
    p = x / n
    centre = (p + z**2 / (2 * n)) / (1 + z**2 / n)
    half = z / (1 + z**2 / n) * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))
    return centre - half, centre + half


def newcombe(x1, n1, x2, n2, confidence=0.95):
    """Interval for p1 - p2. Holds up better than Wald when events are rare."""
    p1, p2 = x1 / n1, x2 / n2
    l1, u1 = wilson(x1, n1, confidence)
    l2, u2 = wilson(x2, n2, confidence)
    diff = p1 - p2
    return (diff - np.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2),
            diff + np.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2))


def holm(p_values):
    """Holm-adjusted p-values, in the original order."""
    p = np.asarray(p_values, dtype=float)
    order = np.argsort(p)
    stepped = p[order] * (len(p) - np.arange(len(p)))
    adjusted = np.empty_like(p)
    adjusted[order] = np.minimum(np.maximum.accumulate(stepped), 1)
    return adjusted


def welch(a, b, confidence=0.95):
    """Difference in means with Welch interval. Returns (diff, low, high, p)."""
    result = stats.ttest_ind(a, b, equal_var=False)
    interval = result.confidence_interval(confidence)
    return a.mean() - b.mean(), interval.low, interval.high, result.pvalue


def bootstrap_means(values, draws, rng):
    """Bootstrap distribution of a mean that is mostly zeros.

    The number of non-zero values in a resample is binomial, so only those need
    drawing. Same distribution as resampling every row, far less work.
    """
    nonzero = values[values != 0]
    counts = rng.binomial(len(values), len(nonzero) / len(values), size=draws)
    return np.array([rng.choice(nonzero, size=k).sum() for k in counts]) / len(values)


def power_two_proportions(p1, p2, n, alpha):
    """Power with n customers in each arm."""
    pooled = (p1 + p2) / 2
    se0 = np.sqrt(2 * pooled * (1 - pooled) / n)
    se1 = np.sqrt(p1 * (1 - p1) / n + p2 * (1 - p2) / n)
    critical = stats.norm.ppf(1 - alpha / 2) * se0
    return (stats.norm.sf((critical - (p2 - p1)) / se1)
            + stats.norm.cdf((-critical - (p2 - p1)) / se1))


def minimum_detectable_lift(baseline, n, alpha, power=0.8):
    """Smallest absolute increase over baseline that reaches the target power."""
    return optimize.brentq(
        lambda d: power_two_proportions(baseline, baseline + d, n, alpha) - power,
        1e-6, 0.5 - baseline)


def customers_needed(baseline, lift, alpha, power=0.8):
    """Customers per arm needed to detect an absolute lift."""
    return int(np.ceil(optimize.brentq(
        lambda n: power_two_proportions(baseline, baseline + lift, n, alpha) - power,
        50, 1e8)))


def interaction_test(x1, n1, x2, n2):
    """Does the odds ratio differ by segment? Likelihood-ratio test.

    Inputs are arrays with one entry per segment. The null is a logistic model
    with a segment effect and one shared treatment effect. For a given shared
    effect, each segment's intercept is solved directly. Returns (LR, df, p).
    """
    x1, n1, x2, n2 = (np.asarray(v, dtype=float) for v in (x1, n1, x2, n2))

    def log_lik(x, n, p):
        return stats.binom.logpmf(x, n, p).sum()

    def null_fit(effect):
        total = 0.0
        for a, m, b, k in zip(x1, n1, x2, n2):
            root = optimize.brentq(
                lambda c: m / (1 + np.exp(-c - effect)) + k / (1 + np.exp(-c)) - a - b,
                -30, 30)
            total += log_lik(a, m, 1 / (1 + np.exp(-root - effect)))
            total += log_lik(b, k, 1 / (1 + np.exp(-root)))
        return total

    best = optimize.minimize_scalar(lambda e: -null_fit(e), bounds=(-5, 5), method="bounded")
    full = log_lik(x1, n1, x1 / n1) + log_lik(x2, n2, x2 / n2)
    lr = max(2 * (full + best.fun), 0.0)
    df = len(x1) - 1
    return lr, df, stats.chi2.sf(lr, df)


def simpson_check(x1, n1, x2, n2):
    """Compare the pooled effect with the effects inside each segment."""
    x1, n1, x2, n2 = (np.asarray(v, dtype=float) for v in (x1, n1, x2, n2))
    within = x1 / n1 - x2 / n2
    weights = (n1 + n2) / (n1 + n2).sum()
    pooled = x1.sum() / n1.sum() - x2.sum() / n2.sum()
    adjusted = float((weights * within).sum())
    return {
        "pooled": pooled,
        "adjusted": adjusted,
        "segments": len(within),
        "opposite_sign": int((np.sign(within) == -np.sign(pooled)).sum()),
        "reversal": bool(np.sign(adjusted) != np.sign(pooled)),
    }

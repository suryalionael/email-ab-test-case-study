import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import confint_proportions_2indep, proportions_ztest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import abtest as ab  # noqa: E402


def test_z_test_matches_statsmodels():
    z, p = ab.two_proportion_z(120, 5000, 90, 5100)
    z_ref, p_ref = proportions_ztest([120, 90], [5000, 5100])
    assert (z, p) == pytest.approx((z_ref, p_ref))


def test_newcombe_matches_statsmodels():
    ref = confint_proportions_2indep(56, 70, 48, 80, method="newcomb", compare="diff")
    assert ab.newcombe(56, 70, 48, 80) == pytest.approx(ref)


def test_holm_matches_statsmodels():
    p = [0.04, 0.001, 0.03, 0.2]
    assert ab.holm(p) == pytest.approx(multipletests(p, method="holm")[1])


def test_power_matches_simulation():
    rng = np.random.default_rng(1)
    n, reps = 4000, 20000
    a, b = rng.binomial(n, 0.05, reps), rng.binomial(n, 0.065, reps)
    _, p = ab.two_proportion_z(b, n, a, n)
    assert ab.power_two_proportions(0.05, 0.065, n, 0.05) == pytest.approx((p < 0.05).mean(), abs=0.012)


def test_mde_and_sample_size_are_inverses():
    lift = ab.minimum_detectable_lift(0.01, 21000, 0.05 / 3)
    assert ab.customers_needed(0.01, lift, 0.05 / 3) == pytest.approx(21000, abs=2)


def test_bootstrap_spread_matches_standard_error():
    rng = np.random.default_rng(2)
    values = np.where(rng.random(5000) < 0.02, rng.exponential(100, 5000), 0.0)
    draws = ab.bootstrap_means(values, 5000, rng)
    assert draws.mean() == pytest.approx(values.mean(), rel=0.02)
    assert draws.std() == pytest.approx(stats.sem(values), rel=0.05)


def test_interaction_matches_logistic_regression():
    x1, n1 = [30, 45, 12], [1000, 1200, 500]
    x2, n2 = [20, 20, 14], [1100, 1150, 480]
    lr, df, _ = ab.interaction_test(x1, n1, x2, n2)
    data = pd.DataFrame({"x": x1 + x2, "n": n1 + n2, "treated": [1] * 3 + [0] * 3, "seg": [0, 1, 2] * 2})
    design = pd.get_dummies(data["seg"], dtype=float).assign(treated=data["treated"])
    design.columns = design.columns.astype(str)
    fit = sm.GLM(np.c_[data.x, data.n - data.x], design, family=sm.families.Binomial()).fit()
    assert lr == pytest.approx(fit.deviance, abs=1e-4)
    assert df == 2


def test_interaction_accepts_a_segment_with_no_events_in_one_arm():
    _, _, p = ab.interaction_test([0, 10], [100, 1000], [3, 9], [100, 1000])
    assert 0 < p < 1


def test_simpson_check_catches_the_kidney_stone_reversal():
    # Charig et al. 1986: treatment A wins in both groups and loses overall.
    result = ab.simpson_check([81, 192], [87, 263], [234, 55], [270, 80])
    assert result["pooled"] < 0 < result["adjusted"]
    assert result["reversal"] and result["opposite_sign"] == 2

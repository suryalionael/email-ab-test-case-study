"""Run the SQL, test the experiment, and save every number the write-ups use."""
import csv
import json
import sys
from pathlib import Path

import duckdb
import numpy as np
from scipy import stats

import abtest as ab

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "outputs" / "tables"
ALPHA = 0.05
COMPARISONS = [("Mens email", "Control"), ("Womens email", "Control"), ("Mens email", "Womens email")]
REVENUE_MARGIN = -0.10
BOOTSTRAP_DRAWS = 10_000


def save(name, rows):
    with open(TABLES / f"{name}.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def query(con, sql):
    cursor = con.execute(sql)
    columns = [c[0] for c in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def build_database():
    con = duckdb.connect()
    con.execute("set threads = 1")  # fixed row and summing order, so reruns match exactly
    con.execute(f"set file_search_path = '{ROOT}'")
    for path in sorted((ROOT / "sql").glob("*.sql")):
        con.execute(path.read_text())
    failed = [r for r in query(con, "from quality_checks") if r["bad_rows"]]
    if failed:
        sys.exit(f"Data quality checks failed: {failed}")
    return con


def check_validity(con, arms):
    """Sample ratio mismatch, then balance on every pre-treatment column."""
    srm_p = stats.chisquare([arms[a]["customers"] for a in arms]).pvalue

    columns = {"recency_months": "recency_months", "past_spend": "past_spend"}
    for col in ("past_category", "customer_type", "channel", "area_type", "past_spend_band"):
        for (level,) in con.execute(f"select distinct {col} from customers order by 1").fetchall():
            columns[f"{col}: {level}"] = f"({col} = '{level}')::int"

    balance = []
    for label, expression in columns.items():
        summary = {r["arm"]: r for r in query(con, f"""
            select arm, avg({expression}) as mean, var_samp({expression}) as variance
            from customers group by arm""")}
        for a, b in COMPARISONS:
            smd = ((summary[a]["mean"] - summary[b]["mean"])
                   / np.sqrt((summary[a]["variance"] + summary[b]["variance"]) / 2))
            balance.append({"column": label, "comparison": f"{a} vs {b}", "std_difference": round(smd, 4)})
    save("balance", balance)
    return srm_p, max(abs(r["std_difference"]) for r in balance)


def plan_power(n):
    alpha = ALPHA / len(COMPARISONS)
    rows = []
    for baseline in (0.005, 0.01, 0.02):
        mde = ab.minimum_detectable_lift(baseline, n, alpha)
        rows.append({
            "baseline": baseline,
            "customers_per_arm": n,
            "min_detectable_lift": round(mde, 6),
            "min_detectable_relative": round(mde / baseline, 4),
            "needed_for_10pct_relative_lift": ab.customers_needed(baseline, baseline * 0.1, alpha),
        })
    save("power", rows)
    return rows


def compare_arms(con, arms):
    spend = {a: np.array([r[0] for r in con.execute(
        "select spend from customers where arm = ? order by customer_id", [a]).fetchall()]) for a in arms}
    rng = np.random.default_rng(20080320)
    boot = {a: ab.bootstrap_means(spend[a], BOOTSTRAP_DRAWS, rng) for a in arms}

    rows = []
    for a, b in COMPARISONS:
        x1, n1, x2, n2 = arms[a]["buyers"], arms[a]["customers"], arms[b]["buyers"], arms[b]["customers"]
        _, p = ab.two_proportion_z(x1, n1, x2, n2)
        low, high = ab.newcombe(x1, n1, x2, n2)
        rev, rev_low, rev_high, rev_p = ab.welch(spend[a], spend[b])
        boot_low, boot_high = np.percentile(boot[a] - boot[b], [2.5, 97.5])
        rows.append({
            "treatment": a, "baseline": b,
            "conversion_lift": x1 / n1 - x2 / n2, "lift_low": low, "lift_high": high,
            "relative_lift": (x1 / n1) / (x2 / n2) - 1, "p_value": p,
            "revenue_lift": rev, "revenue_low": rev_low, "revenue_high": rev_high, "revenue_p": rev_p,
            "revenue_boot_low": boot_low, "revenue_boot_high": boot_high,
            "guardrail_pass": bool(min(rev_low, boot_low) > REVENUE_MARGIN),
        })
    for row, p in zip(rows, ab.holm([r["p_value"] for r in rows])):
        row["p_holm"] = p
    save("comparisons", rows)
    return rows


def check_segments(con):
    data = {}
    for r in query(con, "from metrics_by_segment order by dimension, segment, arm"):
        data.setdefault(r["dimension"], {}).setdefault(r["arm"], []).append(r)

    effects, tests = [], []
    for dimension, by_arm in data.items():
        for a, b in COMPARISONS:
            x1, n1 = ([r[k] for r in by_arm[a]] for k in ("buyers", "customers"))
            x2, n2 = ([r[k] for r in by_arm[b]] for k in ("buyers", "customers"))
            lr, df, p = ab.interaction_test(x1, n1, x2, n2)
            tests.append({"dimension": dimension, "treatment": a, "baseline": b,
                          **ab.simpson_check(x1, n1, x2, n2),
                          "interaction_lr": lr, "df": df, "p_value": p})
            for i, r in enumerate(by_arm[a]):
                low, high = ab.newcombe(x1[i], n1[i], x2[i], n2[i])
                effects.append({"dimension": dimension, "segment": r["segment"], "treatment": a, "baseline": b,
                                "customers": n1[i] + n2[i], "buyers": x1[i] + x2[i],
                                "lift": x1[i] / n1[i] - x2[i] / n2[i], "low": low, "high": high})
    for row, p in zip(tests, ab.holm([t["p_value"] for t in tests])):
        row["p_holm"] = p
    save("segment_effects", effects)
    save("segment_tests", tests)
    return effects, tests


def simpson_scenario(con):
    """What if the retailer had targeted lapsed customers instead of randomising?

    Conversion rates are the real ones from this experiment. Only the mix of
    customers in each arm is hypothetical.
    """
    rates = {(r["segment"], r["arm"]): r["conversion_rate"] for r in query(con, """
        select segment, arm, conversion_rate from metrics_by_segment
        where dimension = 'Recency' and segment in ('01-03 months', '10-12 months')
        order by segment, arm""")}
    mix = {"Womens email": {"01-03 months": 0.1, "10-12 months": 0.9},
           "Control": {"01-03 months": 0.9, "10-12 months": 0.1}}
    rows = [{"segment": s, "arm": a, "hypothetical_share": mix[a][s], "observed_conversion": rates[s, a]}
            for a in mix for s in mix[a]]
    save("simpson_scenario", rows)
    pooled = {a: sum(mix[a][s] * rates[s, a] for s in mix[a]) for a in mix}
    return {"pooled": pooled, "rates": {f"{s} | {a}": v for (s, a), v in rates.items()}}


def follow_up_test(con):
    """Size a two-arm test, Men's vs Women's, among past Women's-only buyers."""
    (current, baseline), = con.execute("""
        select count(*) // 2, avg(converted) filter (arm = 'Womens email') from customers
        where past_category = 'Womens only' and arm <> 'Control'""").fetchall()
    return {"baseline": baseline, "lift": 0.002, "customers_per_arm": ab.customers_needed(baseline, 0.002, ALPHA),
            "current_per_arm": current}


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    con = build_database()
    metrics = query(con, "from metrics_by_arm order by arm")
    save("metrics_by_arm", metrics)
    save("quality_checks", query(con, "from quality_checks"))
    save("powerbi_mart", query(con, "from powerbi_mart order by all"))
    arms = {r["arm"]: r for r in metrics}

    srm_p, worst_balance = check_validity(con, arms)
    power = plan_power(min(r["customers"] for r in metrics))
    comparisons = compare_arms(con, arms)
    effects, tests = check_segments(con)
    results = {"srm_p": srm_p, "worst_balance": worst_balance, "arms": arms, "power": power,
               "comparisons": comparisons, "segment_effects": effects, "segment_tests": tests,
               "simpson_scenario": simpson_scenario(con), "follow_up": follow_up_test(con)}
    (ROOT / "outputs" / "results.json").write_text(json.dumps(results, indent=1))

    print(f"SRM p = {srm_p:.3f}, worst balance = {worst_balance:.3f}")
    for c in comparisons:
        print(f"{c['treatment']} vs {c['baseline']}: {c['conversion_lift']:+.3%} "
              f"[{c['lift_low']:+.3%}, {c['lift_high']:+.3%}] Holm p = {c['p_holm']:.2g} | "
              f"revenue {c['revenue_lift']:+.2f} [{c['revenue_low']:+.2f}, {c['revenue_high']:+.2f}] "
              f"boot [{c['revenue_boot_low']:+.2f}, {c['revenue_boot_high']:+.2f}] p={c['revenue_p']:.2g}")


if __name__ == "__main__":
    main()

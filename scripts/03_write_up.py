"""Draw the figures and write the one-page memo from outputs/results.json."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
FIGURES = ROOT / "outputs" / "figures"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
COLORS = {"Control": "#8c8c8c", "Mens email": "#257de0", "Womens email": "#f47230"}
NAMES = {"Control": "No email", "Mens email": "Men's email", "Womens email": "Women's email"}
SHORT = {"Mens email": "Men's", "Womens email": "Women's", "Control": "no email"}

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": INK,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
                     "axes.edgecolor": GRID, "axes.titleweight": "bold", "axes.titlelocation": "left",
                     "axes.titlesize": 10, "savefig.dpi": 200, "svg.fonttype": "none"})


def points(value, digits=2):
    return f"{value * 100:+.{digits}f}"


def interval_axis(ax, rows, low, value, high, labels, row_colors, unit):
    ax.axvline(0, color=MUTED, lw=1)
    for y, (row, color) in enumerate(zip(rows, row_colors)):
        ax.plot([row[low], row[high]], [y, y], color=color, lw=2, solid_capstyle="round")
        ax.plot(row[value], y, "o", color=color, ms=8, mec="white", mew=1.5)
    ax.set_yticks(range(len(rows)), labels)
    ax.set_ylim(len(rows) - 0.4, -0.6)
    ax.tick_params(length=0)
    ax.grid(axis="x", color=GRID, lw=0.7)
    ax.set_axisbelow(True)
    ax.xaxis.set_major_formatter(FuncFormatter(unit))


def draw_headline(results):
    """Effects on the primary metric and the revenue guardrail, side by side."""
    rows = results["comparisons"]
    labels = [f"{SHORT[r['treatment']]} vs {SHORT[r['baseline']]}" for r in rows]
    row_colors = [COLORS["Mens email"], COLORS["Womens email"], INK]
    fig, (left, right) = plt.subplots(1, 2, figsize=(8, 2.3), sharey=True)
    interval_axis(left, rows, "lift_low", "conversion_lift", "lift_high", labels, row_colors,
                  lambda v, _: f"{v * 100:+.1f}" if v else "0")
    left.set_title("Conversion lift, percentage points")
    interval_axis(right, rows, "revenue_low", "revenue_lift", "revenue_high", labels, row_colors,
                  lambda v, _: f"${v:.2f}" if v else "0")
    right.set_title("Extra revenue per customer")
    for y, r in enumerate(rows):
        left.annotate(points(r["conversion_lift"]), (r["conversion_lift"], y), (0, 7),
                      textcoords="offset points", ha="center", fontsize=8)
        right.annotate(f"${r['revenue_lift']:.2f}", (r["revenue_lift"], y), (0, 7),
                       textcoords="offset points", ha="center", fontsize=8)
    fig.tight_layout(w_pad=2.5)
    fig.savefig(FIGURES / "fig1_headline_effects.png")
    plt.close(fig)


def draw_segments(results):
    effects = [e for e in results["segment_effects"] if e["baseline"] == "Control"]
    segments = list(dict.fromkeys((e["dimension"], e["segment"]) for e in effects))
    pooled = {c["treatment"]: c["conversion_lift"] for c in results["comparisons"] if c["baseline"] == "Control"}
    fig, axes = plt.subplots(1, 2, figsize=(8.5, 7), sharey=True, sharex=True)
    for ax, arm in zip(axes, ("Mens email", "Womens email")):
        rows = [next(e for e in effects if (e["dimension"], e["segment"], e["treatment"]) == (*s, arm))
                for s in segments]
        interval_axis(ax, rows, "low", "lift", "high", [f"{d}: {s.split('. ')[-1]}".replace("$", r"\$") for d, s in segments],
                      [COLORS[arm]] * len(rows), lambda v, _: f"{v * 100:+.0f}" if v else "0")
        ax.axvline(pooled[arm], color=COLORS[arm], lw=1, ls=(0, (4, 3)))
        ax.set_title(f"{NAMES[arm]} vs no email")
        ax.set_xlabel("Conversion lift, percentage points (95% interval)\nDashed line: all customers")
        for y in range(1, len(segments)):
            if segments[y][0] != segments[y - 1][0]:
                ax.axhline(y - 0.5, color=GRID, lw=1)
    fig.tight_layout()
    fig.savefig(FIGURES / "fig2_segment_effects.png")
    plt.close(fig)


def draw_simpson(results):
    scenario = results["simpson_scenario"]
    rates, pooled = scenario["rates"], scenario["pooled"]
    groups = [("Recent buyers\n(1-3 months)", "01-03 months"), ("Lapsed buyers\n(10-12 months)", "10-12 months")]
    fig, ax = plt.subplots(figsize=(7, 3.3))
    labels = [g[0] for g in groups] + ["Combined, if the email had\ngone mostly to lapsed buyers"]
    for offset, arm in ((-0.17, "Control"), (0.17, "Womens email")):
        values = [rates[f"{key} | {arm}"] for _, key in groups] + [pooled[arm]]
        bars = ax.bar([x + offset for x in (0, 1, 2.3)], values, width=0.3, color=COLORS[arm], label=NAMES[arm])
        ax.bar_label(bars, [f"{v:.2%}" for v in values], padding=2, fontsize=8, color=INK)
    ax.axvline(1.65, color=GRID, lw=1)
    ax.set_xticks([0, 1, 2.3], labels, color=INK)
    ax.set_yticks([])
    ax.tick_params(length=0)
    ax.set_ylim(0, 0.0138)
    ax.set_title("How targeting could have hidden a winning email", pad=16)
    ax.legend(frameon=False, ncols=2, loc="upper left", bbox_to_anchor=(-0.01, 1.06))
    ax.text(0, -0.27, "Conversion rates are observed. The 90/10 customer mix in the right-hand pair is hypothetical.",
            transform=ax.transAxes, fontsize=8, color=MUTED)
    fig.savefig(FIGURES / "fig3_simpson_scenario.png", bbox_inches="tight")
    plt.close(fig)


def memo_content(results):
    arms = results["arms"]
    mens, womens, head = results["comparisons"]
    tests = {(t["dimension"], t["treatment"], t["baseline"]): t for t in results["segment_tests"]}
    category = tests["Past category", "Mens email", "Womens email"]
    effect = next(e for e in results["segment_effects"]
                  if e["segment"] == "Womens only" and e["baseline"] == "Womens email")
    follow = results["follow_up"]
    mens_segments = [e for e in results["segment_effects"]
                     if e["treatment"] == "Mens email" and e["baseline"] == "Control"]
    assert all(e["lift"] > 0 for e in mens_segments), "memo says the Men's email wins in every segment"
    table = [["", "No email", "Men's email", "Women's email"]]
    order = ("Control", "Mens email", "Womens email")
    for label, key, fmt in (("Conversion rate (primary)", "conversion_rate", "{:.2%}"),
                            ("Revenue per customer (guardrail)", "revenue_per_customer", "${:.2f}"),
                            ("Conversion per visitor (counter)", "conversion_per_visitor", "{:.1%}"),
                            ("Average order value (counter)", "average_order_value", "${:.0f}")):
        table.append([label] + [fmt.format(arms[a][key]) for a in order])
    return {
        "title": "Send the Men's email to everyone, and keep a 10% holdout",
        "subtitle": ("Decision memo. Randomised test of 64,000 customers who bought in the last 12 months, "
                     "measured for two weeks after the send."),
        "sections": [
            ("Recommendation",
             f"Send the Men's email to all recent customers. It raised two-week conversion from "
             f"{arms['Control']['conversion_rate']:.2%} to {arms['Mens email']['conversion_rate']:.2%}. "
             f"The Women's email also beat no email, but the Men's email beat it by "
             f"{head['conversion_lift'] * 100:.2f} points "
             f"(95% interval {head['lift_low'] * 100:.2f} to {head['lift_high'] * 100:.2f})."),
            ("What it is worth",
             f"For every 10,000 customers emailed: about {mens['conversion_lift'] * 1e4:.0f} more orders "
             f"({mens['lift_low'] * 1e4:.0f} to {mens['lift_high'] * 1e4:.0f}) and "
             f"${mens['revenue_lift'] * 1e4:,.0f} more revenue "
             f"(${mens['revenue_low'] * 1e4:,.0f} to ${mens['revenue_high'] * 1e4:,.0f}). "
             f"The send pays for itself if one email costs less than ${mens['revenue_lift']:.2f} times gross margin."),
            ("Why I trust it",
             f"Arm sizes match a one-third split (p = {results['srm_p']:.2f}) and customers were alike before the "
             f"send. The result survives correction for three comparisons, the revenue guardrail passes, and "
             f"average order value held steady. Simpson's paradox is ruled out: the Men's email beat no email in all "
             f"{len(mens_segments)} customer segments, and weighting by segment gives the same lift."),
            ("What not to do yet",
             f"Do not send Women's emails to past Women's buyers. The two emails look tied in that group "
             f"({points(effect['lift'])} points for Men's, interval {points(effect['low'])} to "
             f"{points(effect['high'])}), but the evidence that past category matters does not survive correction "
             f"(p = {category['p_value']:.3f}, corrected {category['p_holm']:.2f}). Detecting a "
             f"{follow['lift'] * 100:.1f}-point difference needs about {round(follow['customers_per_arm'], -3):,} customers per "
             f"email. This test had about {round(follow['current_per_arm'], -2):,}."),
            ("What this test cannot tell us",
             "Unsubscribes, spam complaints, margin and send cost were not recorded. Two weeks is too short to see "
             "whether the email created purchases or pulled them forward. The data is from one send in 2008."),
            ("Next steps",
             "1. Agree the highest unsubscribe rate we will accept.\n"
             "2. Send the Men's email, holding back a random 10%. Stop if unsubscribes pass that limit.\n"
             "3. Compare 90-day revenue against the holdout.\n"
             "4. Test Men's against Women's among past Women's buyers at the size above."),
        ],
        "table": table,
    }


def write_markdown(memo):
    lines = [f"# {memo['title']}", "", memo["subtitle"], ""]
    for i, (heading, body) in enumerate(memo["sections"]):
        lines += [f"## {heading}", "", body, ""]
        if i == 0:
            head, *rows = memo["table"]
            lines += ["| " + " | ".join(head) + " |", "|---|---:|---:|---:|"]
            lines += ["| " + " | ".join(r) + " |" for r in rows]
            lines += ["", "![Effects with 95% intervals](../outputs/figures/fig1_headline_effects.png)", ""]
    (ROOT / "docs" / "MEMO.md").write_text("\n".join(lines))


def write_pdf(memo):
    title = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=INK)
    small = ParagraphStyle("s", fontName="Helvetica", fontSize=9, leading=12, textColor=MUTED, spaceAfter=5)
    heading = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=10.5, leading=13, spaceBefore=6, textColor=INK)
    body = ParagraphStyle("b", fontName="Helvetica", fontSize=9.4, leading=12.4, textColor=INK)
    table = Table(memo["table"], colWidths=[2.61 * inch, 1.37 * inch, 1.37 * inch, 1.37 * inch], rowHeights=15)
    table.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Helvetica", 9), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9),
        ("FONT", (2, 1), (2, -1), "Helvetica-Bold", 9), ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.HexColor(MUTED)),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, colors.HexColor(GRID)), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story = [Paragraph(memo["title"], title), Paragraph(memo["subtitle"], small)]
    for i, (name, text) in enumerate(memo["sections"]):
        story += [Paragraph(name, heading), Paragraph(text.replace("\n", "<br/>"), body)]
        if i == 0:
            story += [Spacer(1, 6), table, Spacer(1, 6),
                      Image(str(FIGURES / "fig1_headline_effects.png"), width=6.72 * inch, height=6.72 * 2.3 / 8 * inch)]
    SimpleDocTemplate(str(ROOT / "docs" / "MEMO.pdf"), pagesize=letter, title=memo["title"], author="",
                      leftMargin=0.8 * inch, rightMargin=0.8 * inch, topMargin=0.6 * inch,
                      bottomMargin=0.5 * inch, invariant=1).build(story)


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    results = json.loads((ROOT / "outputs" / "results.json").read_text())
    draw_headline(results)
    draw_segments(results)
    draw_simpson(results)
    memo = memo_content(results)
    write_markdown(memo)
    write_pdf(memo)


if __name__ == "__main__":
    main()
